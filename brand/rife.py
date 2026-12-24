"""RIFE 4.26, the frame between two frames (network and weights: github.com/hzwer/Practical-RIFE, MIT). For suit_up.py.

  net = load('flownet.pkl');  flow, mask, middle = net(a, b)      # a, b: 1 x 3 x H x W in 0..1, sides multiples of 64
"""
import torch
import torch.nn as nn
import torch.nn.functional as F


def zoom(x, k):
    return F.interpolate(x.float(), scale_factor=k, mode='bilinear', align_corners=False)


def warp(x, fl):
    n, _, h, w = x.shape
    gx = torch.linspace(-1, 1, w).view(1, 1, 1, w).expand(n, 1, h, w)
    gy = torch.linspace(-1, 1, h).view(1, 1, h, 1).expand(n, 1, h, w)
    g = torch.cat([gx + fl[:, :1] * 2 / (w - 1), gy + fl[:, 1:2] * 2 / (h - 1)], 1)
    return F.grid_sample(x.float(), g.permute(0, 2, 3, 1), mode='bilinear', padding_mode='border', align_corners=True)


class Head(nn.Module):
    def __init__(self):
        super().__init__()
        self.cnn0 = nn.Conv2d(3, 16, 3, 2, 1)
        self.cnn1 = nn.Conv2d(16, 16, 3, 1, 1)
        self.cnn2 = nn.Conv2d(16, 16, 3, 1, 1)
        self.cnn3 = nn.ConvTranspose2d(16, 4, 4, 2, 1)

    def forward(self, x):
        for c in (self.cnn0, self.cnn1, self.cnn2):
            x = F.leaky_relu(c(x), 0.2)
        return self.cnn3(x).float()


class Res(nn.Module):
    def __init__(self, c):
        super().__init__()
        self.conv = nn.Conv2d(c, c, 3, 1, 1)
        self.beta = nn.Parameter(torch.ones(1, c, 1, 1))

    def forward(self, x):
        return F.leaky_relu(self.conv(x) * self.beta + x, 0.2)


class Block(nn.Module):
    def __init__(self, i, c):
        super().__init__()
        self.conv0 = nn.Sequential(nn.Sequential(nn.Conv2d(i, c // 2, 3, 2, 1), nn.LeakyReLU(0.2)),
                                   nn.Sequential(nn.Conv2d(c // 2, c, 3, 2, 1), nn.LeakyReLU(0.2)))
        self.convblock = nn.Sequential(*[Res(c) for _ in range(8)])
        self.lastconv = nn.Sequential(nn.ConvTranspose2d(c, 52, 4, 2, 1), nn.PixelShuffle(2))

    def forward(self, x, flow, k):
        x = zoom(x, 1 / k)
        if flow is not None:
            x = torch.cat((x, zoom(flow, 1 / k) / k), 1)
        y = zoom(self.lastconv(self.convblock(self.conv0(x))), k)
        return y[:, :4] * k, y[:, 4:5], y[:, 5:]


class IFNet(nn.Module):
    def __init__(self):
        super().__init__()
        self.encode = Head()
        for n, (i, c) in enumerate(((15, 192), (28, 128), (28, 96), (28, 64), (28, 32))):
            setattr(self, f'block{n}', Block(i, c))

    def forward(self, a, b, t=0.5):
        ts, fa, fb, flow = torch.full_like(a[:, :1], t), self.encode(a), self.encode(b), None
        for n, k in enumerate((16, 8, 4, 2, 1)):
            block = getattr(self, f'block{n}')
            if flow is None:
                flow, mask, feat = block(torch.cat((a, b, fa, fb, ts), 1), None, k)
            else:
                x = torch.cat((wa, wb, warp(fa, flow[:, :2]), warp(fb, flow[:, 2:4]), ts, mask, feat), 1)
                d, mask, feat = block(x, flow, k)
                flow = flow + d
            wa, wb = warp(a, flow[:, :2]), warp(b, flow[:, 2:4])
        m = torch.sigmoid(mask)
        return flow, m, wa * m + wb * (1 - m)


def load(path):
    sd = {k.replace('module.', ''): v for k, v in torch.load(path, map_location='cpu', weights_only=True).items()}
    net = IFNet()
    r = net.load_state_dict(sd, strict=False)
    assert not r.missing_keys, r.missing_keys
    return net.eval()
