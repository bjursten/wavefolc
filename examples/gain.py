#!/usr/bin/env python3
"""Keep the steps of the receiver's own gain apart from movement. Needs numpy.

    gain.py demo          simulated: nobody moves, and then somebody does
    gain.py FILE          raw csimon records from one client, as in docs/csimon.md

The receiver of a Wi-Fi chip turns its gain up and down many times a second, and every step colours the antennas and the frequencies a little
differently. That looks like weak movement. Two bytes in the header of a record, 68 and 69, seem to tell which step was used. What each step does is
learned from the seconds that have passed, and taken away. Weak links gain the most. Strong movement is seen just as well without this."""
import sys

import numpy as np

MEMORY = .9835          # what is left of a second after the next one: about a minute back
CAREFUL = 8             # records before a step is trusted half


def read(path):
    """-> {(client, rows): (seconds, value [record, 12 groups of tones x 4 antennas], step)}"""
    raw = np.fromfile(path, np.uint8)
    raw, out = raw[:len(raw) // 2048 * 2048].reshape(-1, 2048), {}
    rows = np.select([raw[:, 92] == 3, raw[:, 92] == 15, raw[:, 92] == 30], [14, 60, 120], 0)
    names = np.array([r.tobytes().hex() for r in raw[:, 4:10]])
    for name in np.unique(names):
        for n in (14, 60, 120):
            r = raw[(names == name) & (rows == n)]
            if len(r):
                clock = np.diff(r[:, 20:24].copy().view('<u4')[:, 0].astype(np.int64))
                t = np.cumsum(np.r_[0, (clock + 2 ** 31) % 2 ** 32 - 2 ** 31]) / 1e6            # it wraps after 71 minutes
                iq = r[:, 96:96 + 16 * n].copy().view('<i2').reshape(-1, n, 4, 2).astype(float)
                out[name, n] = t, values(np.hypot(iq[..., 0], iq[..., 1])), r[:, 69].astype(int) * 256 + r[:, 68]
    return out


def values(amp):
    """amplitudes [record, tone, antenna] -> [record, 48], without the strength of the record"""
    n = amp.shape[1]
    groups = [amp[:, i:i + 3] for i in range(12)] if n < 20 else [amp[:, g] for g in np.array_split(np.arange(n), 12)]
    x = np.concatenate([g.mean(1) for g in groups], 1)
    return x / np.maximum(x.mean(1, keepdims=True), 1e-9)


def motion(x):
    return float(np.median(x.std(0) / np.maximum(x.mean(0), 1e-6)))


class Gain:
    """One link. Call it with one second at a time, in order. -> the second without the colour of the steps"""
    def __init__(self):
        self.sum, self.count, self.scale = {}, {}, None

    def __call__(self, x, step):
        colour = np.array([self.sum[k] / (self.count[k] + CAREFUL) if k in self.sum else np.zeros(x.shape[1]) for k in step.tolist()])
        y = x - colour
        rest = y - y.mean(0)
        size = abs(rest).mean(0)
        self.scale = size if self.scale is None else .95 * self.scale + .05 * size
        rest = np.clip(rest, -5 * self.scale, 5 * self.scale)           # somebody who walks by must not be learned as a step
        for k in self.sum:
            self.sum[k] *= MEMORY
            self.count[k] *= MEMORY
        for k, d in zip(step.tolist(), colour + rest):
            self.sum[k] = self.sum.get(k, 0) + d
            self.count[k] = self.count.get(k, 0) + 1
        return y


def seconds(t, x, step, least=10):
    """-> for every second: time, motion as it came, motion without the steps"""
    gain, out = Gain(), []
    for s in np.arange(np.floor(t[0]), t[-1]):
        k = (t >= s) & (t < s + 1)
        if k.sum() >= least:
            out.append((s, motion(x[k]), motion(gain(x[k], step[k]))))
    return np.array(out)


def demo(quiet=90, moving=30, rate=45, seed=4):
    q = np.random.default_rng(seed)
    n = (quiet + moving) * rate
    t, step = np.sort(q.uniform(0, quiet + moving, n)), q.choice([60, 63, 66, 69, 72], n, p=[.1, .2, .4, .2, .1])
    colour, still = q.normal(0, .02, (100, 14, 4)), 1 + q.random((14, 4))
    walk = np.where(t > quiet, .02, 0)[:, None, None] * np.sin(2 * np.pi * 2.3 * t[:, None, None] + q.uniform(0, 6, (14, 4)))
    return t, values(1000 * still * (1 + colour[step] + walk + .004 * q.normal(size=(n, 14, 4)))), step, quiet


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    if sys.argv[1] == 'demo':
        *data, quiet = demo()
        v = seconds(*data)
        print('SIMULATED')
        for name, k in ('nobody moves', (v[:, 0] > 30) & (v[:, 0] < quiet - 1)), ('somebody moves', v[:, 0] > quiet):
            print('%-15s motion %.4f as it came, %.4f without the steps' % (name, *np.median(v[k, 1:], 0)))
    else:
        for (name, n), (t, x, step) in read(sys.argv[1]).items():
            v = seconds(t, x, step)
            if len(v) > 60:
                low = np.percentile(v[30:, 1:], 20, 0)
                print('client ...%s, %d rows, %d seconds, %d steps: resting level %.4f as it came, %.4f without the steps (%+.0f %%)'
                      % (name[-4:], n, len(v), len(np.unique(step)), *low, 100 * (low[1] / low[0] - 1)))
