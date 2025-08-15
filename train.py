import torch
from module import RUDDER, DQN
from simulate import SupportEnv
import os
import random
import json

class ReplayMemory:
    def __init__(self, capacity, forget_rate):
        self.capacity = capacity
        self.memory = []
        self.forget_rate = forget_rate

    def push(self, experience):
        self.memory.append(experience)
        if len(self.memory) > self.capacity:
            del self.memory[0]

    def sample(self, batch_size):
        if self.forget_rate == 0:
            rtn = random.sample(self.memory, batch_size, )
        else:
            q = 1/(1-self.forget_rate)
            a1 = (q - 1)/(q**len(self.memory) - 1)
            rtn = random.choices(self.memory, [a1*(q**i) for i in range(len(self.memory))], k=batch_size)
        return tuple(zip(*rtn))

    def __len__(self):
        return len(self.memory)

rudder = RUDDER()
q_net = DQN()
dqn_mem = ReplayMemory(7500*3, 0)
rudder_mem = ReplayMemory(2048, 0.01)
gamma = 0.99
i = 0
epsilon = 1.0
epsilon_min = 0.05
epsilon_decay = 0.999
q_opt = torch.optim.Adam(q_net.parameters(), lr=0.01)
rudder_opt = torch.optim.Adam(rudder.parameters(), lr=1e-2, weight_decay=1e-6)
rudder_losses = []
dqn_losses = []
score = []
score_detial = []

if os.path.exists('info.json'):
    with open('info.json') as f:
        globals().update(json.loads(f.read()))
    rudder.load_state_dict(torch.load('RUDDER.pth'))
    q_net.load_state_dict(torch.load('DQN.pth'))
    q_opt.load_state_dict(torch.load('DQN_OPT.pth'))
    rudder_opt.load_state_dict(torch.load('RUDDER_OPT.pth'))

target_q = DQN()
target_q.load_state_dict(q_net.state_dict())

def _save_global_var():
    with open('info.json', 'w') as f:
        f.write(json.dumps({
            'epsilon': epsilon,
            'i': i,
            'rudder_losses': rudder_losses,
            'dqn_losses': dqn_losses,
            'score': score,
            'score_detial': score_detial,
        }))
    torch.save(rudder.state_dict(), 'RUDDER.pth')
    torch.save(q_net.state_dict(), 'DQN.pth')
    torch.save(q_opt.state_dict(), 'DQN_OPT.pth')
    torch.save(rudder_opt.state_dict(), 'RUDDER_OPT.pth')

def safe_save():
    try:
        _save_global_var()
    except KeyboardInterrupt:
        print('Will exit soon after safely save the data.')
        print('!!! Do *NOT* press Ctrl-C anymore !!!')
        _save_global_var()
        exit(0)

env = SupportEnv()

while True:
    state = env.reset()
    done = False
    states = [state]
    actions = []
    rewards = []
    while not done:
        name_action, onehot_action = q_net.get_action(state, epsilon)
        state_next, reward, done, _ = env.step(name_action)
        states.append(state_next)
        actions.append(onehot_action)
        rewards.append(reward)
        state = state_next
    score.append(env.game.score)
    score_detial.append(env.game.score_detail)
    rudder_mem.push((states, actions, rewards))
    if len(rudder_mem) >= 16:
        rudder_opt.zero_grad()
        rudder_loss = rudder.train(rudder_mem, 16)
        rudder_loss.backward()
        rudder_opt.step()
        rudder_loss = rudder_loss.detach().numpy().tolist()
        if rudder_loss <= 1e3:
            redistribute_reward = rudder.redistribute_reward(states, actions).detach().numpy().squeeze()
            for j in range(1, (120+5)*60):
                dqn_mem.push((states[i-1], actions[i], redistribute_reward[i], states[i], i==(120+5)*60))
    else:
        rudder_loss = 0
    if len(dqn_mem) >= 32:
        q_opt.zero_grad()
        dqn_loss = q_net.train(dqn_mem, 32, target_q, gamma)
        dqn_loss.backward()
        q_opt.step()
        dqn_loss = dqn_loss.sum().detach().numpy().tolist()
    else:
        dqn_loss = 0
    dqn_losses.append(dqn_loss)
    rudder_losses.append(rudder_loss)
    with torch.no_grad():
        alarm = torch.cat([q_net.fc1.weight.reshape(q_net.fc1.weight.shape.numel()),
                           q_net.fc2.weight.reshape(q_net.fc2.weight.shape.numel()),
                           q_net.fc3.weight.reshape(q_net.fc3.weight.shape.numel()),
                           q_net.fc4.weight.reshape(q_net.fc4.weight.shape.numel())]).abs().log().mean()
    print(f'Episode:{i:>6}|Score:{env.game.score:>5}|DQN LOSS:{dqn_loss:>.2e}|RUDDER LOSS:{rudder_loss:>.2e}|Epsilon:{epsilon:.3f}'+('|WARNING!' if alarm <= -2 else f'|Alarm:{alarm:.2f}'))
    i += 1
    if dqn_loss != 0:
        epsilon = max(epsilon_min, epsilon * epsilon_decay)
    if i % 20 == 0:
        target_q.load_state_dict(q_net.state_dict())
    if i % 100 == 0:
        torch.save(q_net.state_dict(), f'model/DQN_{i}.pth')
    safe_save()
