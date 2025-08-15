import torch
import torch.nn
import torch.nn.functional as F
from widis_lstm_tools.nn import LSTMLayer
import numpy as np
import random

class RUDDER(torch.nn.Module):
    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.lstm = LSTMLayer(
            in_features=32+16, out_features=32, inputformat='NLC',
            # cell input: initialize weights to forward inputs with xavier, disable connections to recurrent inputs
            w_ci=(torch.nn.init.xavier_normal_, False),
            # input gate: disable connections to forward inputs, initialize weights to recurrent inputs with xavier
            w_ig=(False, torch.nn.init.xavier_normal_),
            # output gate: disable all connection (=no forget gate) and disable bias
            w_og=False, b_og=False,
            # forget gate: disable all connection (=no forget gate) and disable bias
            w_fg=False, b_fg=False,
            # LSTM output activation is set to identity function
            a_out=lambda x: x
        )
        self.fc = torch.nn.Linear(32, 1)
    
    def forward(self, observations, actions):
        # Process input sequence by LSTM
        lstm_out, *_ = self.lstm(torch.cat([observations, actions], dim=-1),
                                  return_all_seq_pos=True  # return predictions for all sequence positions
                                  )
        net_out = self.fc(lstm_out)
        return net_out
    
    def train(self, memory, batch_size):
        states, actions, rewards = memory.sample(batch_size)
        states = torch.tensor(np.array(states))
        delta_states = torch.cat([states[:, 0:1, :], states[:, 1:, :] - states[:, :-1, :]], dim=1)
        actions = torch.tensor(np.array(actions))
        rewards = torch.tensor(np.array(rewards))
        scores = torch.sum(rewards, 1, True) / 1000
        prediction = self.forward(delta_states, torch.cat([actions, torch.zeros(batch_size, 1, 16)], 1))
        loss_over_time = F.mse_loss(prediction.squeeze(), scores.repeat(1, (120+5)*60+1), reduction='none')
        final_loss = loss_over_time[range(batch_size), -1]
        return loss_over_time.mean() * 0.5 + final_loss.mean()
    
    def redistribute_reward(self, states, actions):
        states = torch.tensor(np.array([states]))
        delta_states = torch.cat([states[:, 0:1, :], states[:, 1:, :] - states[:, :-1, :]], dim=1)
        actions = torch.tensor(np.array([actions]))
        prediction = self.forward(delta_states, torch.cat([actions, torch.zeros(1, 1, 16)], 1))
        pd = torch.cat([torch.zeros(1, 1, 1), prediction], dim=1)
        redistribute_reward = pd[:, 1:, 0] - pd[:, :-1, 0]
        return redistribute_reward * 1000

class DQN(torch.nn.Module):
    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.fc1 = torch.nn.Linear(32, 24)
        self.fc2 = torch.nn.Linear(24, 24)
        self.fc3 = torch.nn.Linear(24, 24)
        self.fc4 = torch.nn.Linear(24, 16)
        torch.nn.init.kaiming_uniform_(self.fc1.weight, mode='fan_in', nonlinearity='relu')
        torch.nn.init.kaiming_uniform_(self.fc2.weight, mode='fan_in', nonlinearity='relu')
        torch.nn.init.kaiming_uniform_(self.fc3.weight, mode='fan_in', nonlinearity='relu')
        torch.nn.init.kaiming_uniform_(self.fc4.weight, mode='fan_in', nonlinearity='relu')
    
    def forward(self, x):
        x = F.leaky_relu(self.fc1(x.float()), 0.1)
        x = F.leaky_relu(self.fc2(x), 0.1)
        x = F.leaky_relu(self.fc3(x), 0.1)
        x = self.fc4(x)
        return x
    
    def get_action(self, obs, epsilon):
        if np.random.uniform() > epsilon:
            obs_v = torch.tensor(obs).float().unsqueeze(0)
            q_values = self.forward(obs_v).squeeze()
        else:
            q_values = np.random.random(16)
        name_action = []
        onehot_action = []
        for i in range(0, 8):
            if q_values[i] >= q_values[i+1]:
                name_action.append('green')
                onehot_action.append(1)
                onehot_action.append(0)
            else:
                name_action.append('red')
                onehot_action.append(0)
                onehot_action.append(1)
        return name_action, onehot_action
    
    def train(self, memory, batch_size, target_q, gamma):
        states, actions, rewards, new_states, done = memory.sample(batch_size)
        turn = random.randint(0, 3)
        states = torch.tensor(np.array(states))
        actions = torch.tensor(np.array(actions))
        rewards = torch.tensor(np.array(rewards))
        new_states = torch.tensor(np.array(new_states))
        done_mask = torch.tensor(1-np.array(done))
        for _ in range(turn):
            states = states[:, [2, 3, 6, 7, 0, 1, 4, 5, 10, 11, 14, 15, 8, 9, 12, 13, 19, 22, 23, 25, 17, 18, 26, 27, 16, 24, 20, 21, 29, 30, 31, 28]]
            actions = actions[:, [4, 5, 6, 7, 12, 13, 14, 15, 0, 1, 2, 3, 8, 9, 10, 11]]
            new_states = new_states[:, [2, 3, 6, 7, 0, 1, 4, 5, 10, 11, 14, 15, 8, 9, 12, 13, 19, 22, 23, 25, 17, 18, 26, 27, 16, 24, 20, 21, 29, 30, 31, 28]]
        q_values = self.forward(states) * actions
        with torch.no_grad():
            target_q_values = target_q(new_states)
            target_action = np.zeros_like(target_q_values.numpy())
            tmp = np.arange(target_action.shape[1])
            target_action[:, tmp%2==0] = target_q_values[:, tmp%2==0] >= target_q_values[:, tmp%2==1]
            target_action[:, tmp%2==1] = target_q_values[:, tmp%2==0] < target_q_values[:, tmp%2==1]
            final_target_q = target_q_values * torch.tensor(target_action)
            td_target = rewards.unsqueeze(1).repeat(1, target_action.shape[1])*torch.tensor(target_action) + gamma * final_target_q * done_mask.unsqueeze(1).repeat(1, target_action.shape[1])
        loss = F.smooth_l1_loss(q_values, td_target.detach())
        return loss
