import matplotlib.pyplot as plt
import matplotlib.cm as cm
from matplotlib.patches import Ellipse
from matplotlib import colors

# to_color = cm.viridis
to_color = colors.LinearSegmentedColormap('mycolor', {
    'red': [
        (0.0, 1.0, 1.0),
        (0.5, 1.0, 0.0),
        (1.0, 0.0, 0.0)
    ],
    'blue':[
        (0.0, 0.0, 0.0),
        (0.5, 0.0, 1.0),
        (1.0, 1.0, 1.0)
    ],
    'green':[
        (0.0, 0.0, 0.0),
        (0.5, 0.0, 0.0),
        (1.0, 0.0, 0.0)
    ],
    'alpha':[
        (0.0, 1.0, 1.0),
        (0.5, 0.0, 0.0),
        (1.0, 1.0, 1.0)
    ]
})

def parse1(*cnn):
    tmp = [cnn[0].in_features]
    for fc in cnn:
        tmp.append(fc.out_features)
    hpw = max(tmp) / len(cnn)
    for i in range(cnn[0].in_features):
        e = Ellipse((0, i), min(0.4, 0.4/hpw), min(0.4, 0.4*hpw))
        plt.gca().add_artist(e)
    for ln, fc in enumerate(cnn, start=1):
        w = fc.weight.detach().numpy()
        b = fc.bias.detach().numpy()
        for i in range(fc.out_features):
            for j in range(fc.in_features):
                plt.arrow(ln-1+min(0.4, 0.4/hpw), j, 1-2*min(0.4, 0.4/hpw), i - j, length_includes_head=True, color=to_color(w[i][j]))
            e = Ellipse((ln, i), min(0.4, 0.4/hpw), min(0.4, 0.4*hpw), color=to_color(b[i]))
            plt.gca().add_artist(e)
    plt.show()

if __name__ == '__main__':
    from module import DQN
    import torch
    q = DQN()
    q.load_state_dict(torch.load('DQN.pth'))
    import IPython
    IPython.embed()
