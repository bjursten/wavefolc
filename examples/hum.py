#!/usr/bin/env python3
"""The hum of the mains in Wi-Fi channel measurements: how the frequency of the power grid wanders. Needs numpy.

    hum.py demo             simulated records with a made-up wander
    hum.py FILE... [60]     raw csimon records, one file for each client of the same radio, all from the same time. At least ten minutes and about 45
                            records per second. 60 where the mains has 60 Hz

The levels of the receive antennas against each other change a little at the frequency of the mains and at twice that. 45 records a second would be far
too few for 50 and 100 Hz if they were evenly spaced. They are not, and each of them has its time in microseconds, so tones that fast can be told apart.

One link is often too weak, so give it several. Check that other links show the same wander, and that a made-up frequency gives nothing.
The clock of the chip may be a little off. That moves the whole curve, 1 mHz for every 20 millionths, and not its shape."""
import sys

import numpy as np

WIDE, FINE = .0016, .00004      # how far from the nominal frequency to look, and how closely, as a share of it
LONG, STEP = 60, 30             # seconds behind one value, and between two


def levels(h):
    """channel [record, tone, antenna] -> [record, 16]: four groups of tones and four antennas, without the strength of the record"""
    x = np.concatenate([abs(h[:, g]).mean(1) for g in np.array_split(np.arange(h.shape[1]), 4)], 1)
    x = np.log(np.maximum(x, 1e-9) / np.maximum(x.sum(1, keepdims=True), 1e-9))
    x = x - np.stack([np.convolve(c, np.ones(23) / 23, 'same') for c in x.T], 1)        # slow changes, such as people
    return np.clip(x / (1.48 * np.median(abs(x), 0) + 1e-9), -4, 4)


def spectrum(t, x, tone, start, end):
    """-> [time, frequency]: how much stronger each frequency near tone is than the ones around it"""
    f, out = tone * (1 + np.arange(-WIDE, WIDE + FINE / 2, FINE)), []
    for s in np.arange(start, end - LONG, STEP):
        i, j = np.searchsorted(t, (s, s + LONG))
        out.append((abs(np.exp(-2j * np.pi * np.outer(f, t[i:j] - s)) @ x[i:j]) ** 2).sum(1) / max(j - i, 1))
    p = np.array(out) + 1e-9
    p = np.minimum(p / np.median(p, 1, keepdims=True), 4)
    around = np.stack([np.convolve(np.pad(r, 20, 'edge'), np.ones(41) / 41, 'valid') for r in p])
    z = np.log(np.array(out) + 1e-9) - np.log(np.median(np.array(out) + 1e-9, 1, keepdims=True)) - np.log(np.maximum(around, .3))
    z = np.clip(z - np.median(z, 0), 0, 4)                      # a frequency that is always strong is not the mains
    z[:, :3] = z[:, -3:] = 0
    return z


def wander(links, mains=50, tones=(1, 2)):
    """links: [(seconds by the same clock, levels)]. -> times, frequency in Hz. The curve that is strongest over the whole recording, and that does not jump"""
    start, end = max(t[0] for t, _ in links), min(t[-1] for t, _ in links)
    z = sum(spectrum(t, x, mains * k, start, end) for t, x in links for k in tones)
    z = z / z.std()
    n = z.shape[1]
    jump, best, back = .15 * abs(np.subtract.outer(np.arange(n), np.arange(n))), z[0], []
    for row in z[1:]:
        q = best - jump
        back.append(q.argmax(1))
        best = row + q.max(1)
    k = [int(best.argmax())]
    for b in reversed(back):
        k.append(int(b[k[-1]]))
    return LONG / 2 + STEP * np.arange(len(z)), mains * (1 - WIDE + FINE * np.array(k[::-1]))


def demo(minutes=15, rate=45, seed=1):
    q = np.random.default_rng(seed)
    n = minutes * 60 * rate
    t = np.sort(q.uniform(0, minutes * 60, n))
    s = np.arange(minutes * 60 + 1)
    true = 50 + .025 * np.sin(s / 170 + 1) + .012 * np.sin(s / 61)
    turn = 2 * np.pi * np.interp(t, s, np.cumsum(true) - true[0])
    a, b = q.normal(0, .004, (2, 14, 4))
    h = (1 + q.random((14, 4))) * (1 + np.sin(turn)[:, None, None] * a + np.sin(2 * turn + 1)[:, None, None] * b + .03 * q.normal(size=(n, 14, 4)))
    return t, h, lambda x: np.array([true[int(v - LONG / 2):int(v + LONG / 2)].mean() for v in x])


def load(paths):
    from phase import read
    links = []
    for p in paths:
        _, h, t = read(p, times='chip')
        k = np.argsort(t, kind='stable')                        # records can come out of order
        turns = round((links[0][0][0] - t[0]) / 4294.967296) if links else 0
        links.append((t[k] + turns * 4294.967296, levels(h[k])))
    return links


if __name__ == '__main__':
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    true, mains, files = None, 50, sys.argv[1:]
    if files[-1] in ('50', '60'):
        mains = int(files.pop())
    if files == ['demo']:
        print('SIMULATED')
        t, h, true = demo()
        links = [(t, levels(h))]
    else:
        links = load(files)
    at, f = wander(links, mains)
    for s, x in zip(at[::2], f[::2]):
        print('%6.1f min  %+6.1f mHz%s' % (s / 60, 1000 * (x - mains), '   true %+6.1f' % (1000 * (true([s])[0] - mains)) if true else ''))
    one, two = (wander(links, mains, (k,))[1] for k in (1, 2))
    print('%d and %d Hz give the same curve separately: correlation %.2f' % (mains, 2 * mains, np.corrcoef(one, two)[0, 1]))
    if true:
        print('against the true one: correlation %.2f' % np.corrcoef(f, true(at))[0, 1])
