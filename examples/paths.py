#!/usr/bin/env python3
"""Sixteen paths instead of four, how fast the detour over a person changes, and two routers that check each other. Needs numpy.

    paths.py demo          simulated: somebody walks about between two routers that measure each other
    paths.py FILE          one direction: raw csimon records of 80 MHz from a sender with four antennas, at least 30 per second
    paths.py FILE FILE     both directions, recorded at the same time and started within ten seconds of each other

An ordinary reply leaves the four antennas of the sender 50 ns apart (the cyclic shifts of 802.11), so every echo is there four times. At 80 MHz
the copies can be told apart. Each receive antenna then hears each send antenna by itself: 16 paths instead of 4.

A path is the same in both directions. Two routers that measure each other have their own receivers, noise and clocks, so what they agree on
happened in the room. That gives a measure of the error without cameras, sensors or anybody who tells what was right.

What it cannot do so far: say how far away somebody is, or in which direction. See REPORT.md."""
import sys
import numpy as np
from direction import LEAST, steady
from phase import SPACING, read, sign, straighten, tones

LIGHT, CARRIER = 3e8, 5.2e9
WALK = np.r_[np.arange(-20., -1.9), np.arange(2., 20.1)]        # Hz: echoes from somebody who walks, shorter and longer
QUIET = np.array([-22, -21.5, -21, 21, 21.5, 22])               # Hz: only noise
SHIFT, LATE = 50e-9, np.array([-2, 10.5, 23, 35.5]) * 1e-9      # s: between the send antennas, and the delays that are tried for each of them
GRID = np.arange(-200, 201) * 1e-9


def splitter(tone):
    """-> [4 send antennas x 4 delays, tone]. The first copy comes from the last antenna, because the shifts are negative."""
    late = np.concatenate([LATE + (3 - s) * SHIFT for s in range(4)])
    a = np.exp(-2j * np.pi * np.outer(tone * SPACING, late))
    return np.linalg.solve(a.conj().T @ a + .02 * len(tone) * np.eye(16), a.conj().T)


def fit(v, rest, tone):
    """The time and phase of each antenna that lay v on rest -> factor [tone, antenna], how alike they are then"""
    turn = np.exp(2j * np.pi * np.outer(GRID, tone * SPACING))
    c = turn @ (v * rest.conj())
    i = abs(c).argmax(0)
    best = c[i, range(v.shape[1])]
    return turn[i].T * np.exp(-1j * np.angle(best)), abs(best) / np.sqrt((abs(v) ** 2).sum(0) * (abs(rest) ** 2).sum(0))


def still_echo(seconds, tone):
    """What the link looks like when everything that moves has been averaged out, with the strongest path of each antenna at zero"""
    v = [s / np.sqrt((abs(s) ** 2).mean(0)) for s in seconds]
    rest = v[np.argmax([np.mean([fit(a, b, tone)[1].mean() for a in v]) for b in v])]
    for _ in range(3):
        u = np.array([fit(a, rest, tone)[0] * a for a in v])
        rest = np.median(u.real, 0) + 1j * np.median(u.imag, 0)
    f = tone * SPACING
    four = np.linalg.qr(np.exp(-2j * np.pi * np.outer(f, np.arange(4) * SHIFT)))[0]
    turn = np.exp(2j * np.pi * np.outer(GRID, f))
    power = (abs(np.einsum('kc,gk,ka->gca', four.conj(), turn, rest)) ** 2).sum(1)
    return rest * turn[power.argmax(0)].T


def measure(t, h, tone, step=1., start=None):
    """t: seconds. h: [record, tone, antenna], straightened. -> time, speed (m/s, plus: the detour gets shorter), strength, power [second, receive antenna,
    send antenna]. The speed is a lower limit: it can come out at half when the echo looks like the still one, and a detour
    that changes by more than 1.15 m/s falls outside 20 Hz"""
    at, ready = np.arange(np.ceil(t[0]) if start is None else start, t[-1] - .99, step), {}
    for s in at:
        i, j = np.searchsorted(t, (s, s + 1))
        if j - i >= LEAST:
            ready[s] = t[i:j] - s, *steady(h[i:j], tone)
    at = np.array(list(ready))
    rest = still_echo([ready[s][2] for s in at[np.unique(np.linspace(0, len(at) - 1, 40).astype(int))]], tone)
    split, speed, strength, power = splitter(tone), [], [], []
    for s in at:
        x, y, v = ready[s]
        d = ((y - v) * np.hanning(len(x) + 2)[1:-1, None, None]).reshape(len(x), -1)
        d = d - np.outer(d @ v.ravel().conj(), v.ravel()) / (abs(v) ** 2).sum()
        d = np.einsum('ck,nka->nca', split, d.reshape(y.shape) * fit(v, rest, tone)[0])
        walk, quiet = ((abs(np.einsum('fn,nca->fca', np.exp(-2j * np.pi * np.outer(f, x)), d)) ** 2) / len(x) ** 2 for f in (WALK, QUIET))
        each = np.maximum(walk.sum((1, 2)) - quiet.sum((1, 2)).mean(), 0)
        speed.append(each @ WALK / (each.sum() + 1e-12) * LIGHT / CARRIER)
        strength.append(each.mean())
        power.append((walk.mean(0) - quiet.mean(0)).reshape(4, 4, -1).sum(1).T)
    return at, np.array(speed), np.array(strength), np.array(power)


def clocks(a, b, most=10., step=.5):
    """Seconds to add to the clock of b. Only from when there is movement, which says nothing about which way it goes"""
    x, y = (np.interp(np.arange(m[0][0], m[0][-1], step), m[0], np.argsort(np.argsort(m[2]))) for m in (a, b))
    first, n, best = b[0][0] - a[0][0], int(most / step), []
    for d in range(-n, n + 1):
        i = np.arange(len(y)) + int(round(first / step)) + d
        ok = (i >= 0) & (i < len(x))
        best.append(np.corrcoef(x[i[ok]], y[ok])[0, 1] if ok.sum() > 20 else -1)
    k = int(np.argmax(best))
    if 0 < k < 2 * n:                                            # between two steps
        l, m, r = best[k - 1:k + 2]
        return (k - n + (l - r) / (2 * (l - 2 * m + r) - 1e-12)) * step
    return (k - n) * step


def both(a, b):
    """Only the seconds that both have, in the same order"""
    i, j = np.intersect1d(np.round(a[0], 3), np.round(b[0], 3), return_indices=True)[1:]
    return [x[i] for x in a], [x[j] for x in b]


def agree(a, b, d=0, clear=70):
    """Seconds when something clearly moves -> share with the same sign, how many, and the difference in m/s (median). d: shift b as a control"""
    u, v, p, q = a[1], np.roll(b[1], d), a[2], np.roll(b[2], d)
    m = (p > np.percentile(p, clear)) & (q > np.percentile(q, clear))
    sure = m & (abs(u) > .1) & (abs(v) > .1)
    return (np.sign(u[sure]) == np.sign(v[sure])).mean() if sure.any() else np.nan, int(sure.sum()), np.median(abs(u - v)[m]) if m.any() else np.nan


def same_path(a, b, d=0, clear=70):
    """Does path i to j one way change like j to i the other way? Rank correlation over the seconds -> the same path, the other paths"""
    p, q = a[3], np.roll(b[3], d, 0).transpose(0, 2, 1)
    u, v = a[2], np.roll(b[2], d)
    m = (u > np.percentile(u, clear)) & (v > np.percentile(v, clear))

    def rank(x):
        x = np.log(np.maximum(x[m].reshape(-1, 16) / np.maximum(x[m].sum((1, 2)), 1e-12)[:, None], 1e-3))
        x = np.argsort(np.argsort(x - x.mean(1, keepdims=True), 0), 0).astype(float)
        return (x - x.mean(0)) / np.maximum(x.std(0), 1e-9) / np.sqrt(len(x))
    c, same = rank(p).T @ rank(q), np.eye(16, dtype=bool)
    return c[same].mean(), c[~same].mean()


def guard(a, b, window=10, false=1 / 720):
    """Something moves when both ways have agreed on the speed for the last seconds -> True or False for every step. Nothing has to be learned: the
    limit is what the same calculation gives when one of them is shifted in time. Use steps of half a second, and ten minutes or more"""
    def together(x, y):
        f = lambda z: np.convolve(z, np.ones(window))[:len(z)] / window
        return (f(x * y) - f(x) * f(y)) / np.sqrt(np.maximum((f(x * x) - f(x) ** 2) * (f(y * y) - f(y) ** 2), 1e-12))
    by_luck = [together(a[1], np.roll(b[1], d))[window:] for d in range(100, len(a[1]) - 100, 50)]
    return together(a[1], b[1]) > np.quantile(np.concatenate(by_luck), 1 - false)


def report(a, b):
    n = len(a[0])
    far = [d for d in range(30, n - 29, 15)]
    right, count, off = agree(a, b)
    print('both ways agree on shorter or longer in %.0f %% of %d clear seconds, and differ by %.3f m/s (median)' % (100 * right, count, off))
    same, other = same_path(a, b)
    print('16 paths: the same path %.2f, other paths %.2f' % (same, other))
    if far:
        print('shifted in time: agree in %.0f %%, the same path %.2f at most' % (100 * np.nanmean([agree(a, b, d)[0] for d in far]), max(same_path(a, b, d)[0] for d in far)))


def demo(seconds=300, rate=45, seed=2):
    """Two routers 7 m apart, thirty things that stand still and one person who walks from place to place. -> both directions, and the true speed"""
    q, tone = np.random.default_rng(seed), tones(4)
    f = tone * SPACING
    place = lambda n: q.uniform((0, 1.5), (9, 7), (n, 2))         # nobody walks close to the routers
    ends = [np.array([1., 0.]) + q.uniform(-.1, .1, (4, 2)), np.array([8., 0.]) + q.uniform(-.1, .1, (4, 2))]
    things, size = place(30), .5 * np.exp(2j * np.pi * q.random(30))
    facing = q.uniform(0, 2 * np.pi, (2, 4))                     # each antenna hears better in one direction
    where, way, x = [], *place(2)
    for _ in range(seconds * 100):                               # 0.5 m/s, a hundred steps a second
        d = way - x
        if np.hypot(*d) < .1:
            way = place(1)[0]
        x = x + .005 * d / max(np.hypot(*d), .1)
        where.append(x)
    where = np.array(where)

    def leg(end, p):
        """-> distance and gain between each antenna and p"""
        d = p - ends[end]
        return np.hypot(*d.T), 1 + .7 * np.cos(np.arctan2(d[:, 1], d[:, 0]) - facing[end])

    def echo(tx, rx, p, a):
        (d, g), (e, k) = leg(tx, p), leg(rx, p)
        return np.einsum('ks,s,kr,r->kr', np.exp(-2j * np.pi * np.outer(CARRIER + f, d / LIGHT) + 2j * np.pi * np.outer(f, np.arange(4) * SHIFT)), g,
                         np.exp(-2j * np.pi * np.outer(CARRIER + f, e / LIGHT)), k) * a / (d.mean() * e.mean())
    out = []
    for tx, rx in (0, 1), (1, 0):
        still = sum(echo(tx, rx, p, a) for p, a in zip(things, size))
        t, h = np.sort(q.uniform(0, seconds, seconds * rate)), []
        for s in t:
            x = still + echo(tx, rx, where[min(int(s * 100), len(where) - 1)], .25)
            x = x + .01 * (q.normal(size=x.shape) + 1j * q.normal(size=x.shape))
            own = np.outer(f, q.integers(-1, 2, 4) * 6.25e-9 + q.normal() * 5e-8)                # what the receiver does by itself
            h.append(x * np.exp(2j * np.pi * (own + q.random())))
        out.append((t, straighten(tone, np.array(h) * sign(tone)[None, :, None])))
    far = np.array([leg(0, p)[0].mean() + leg(1, p)[0].mean() for p in where])
    return out, lambda s: np.array([far[int(round(x * 100))] - far[min(int(round(x * 100)) + 100, len(far) - 1)] for x in s])


if __name__ == '__main__':
    if len(sys.argv) not in (2, 3):
        sys.exit(__doc__)
    true = None
    if sys.argv[1] == 'demo':
        print('SIMULATED: shows that the calculation works, says nothing about a real building')
        data, true = demo()
    else:
        data = [(t, (tone, h)) for tone, h, t in (read(f, times=True) for f in sys.argv[1:])]
    if any(not 64 < tone[-1] < 128 or h.shape[2] < 4 for _, (tone, h) in data):
        sys.exit('this needs records of 80 MHz, and four receive antennas')
    a = measure(data[0][0], data[0][1][1], data[0][1][0])
    if len(data) == 1:
        for s, v, p in zip(*a[:3]):
            print('%5d s  %5.2f m/s  strength %.5f' % (s, v, p))
    else:
        (t, (tone, h)), late = data[1], 0. if true else clocks(a, measure(data[1][0], data[1][1][1], data[1][1][0]))
        a, b = both(a, measure(t + late, h, tone, start=a[0][0]))
        for s, u, v, p in zip(a[0][:15], a[1], b[1], a[2]):
            print('%5d s  %5.2f and %5.2f m/s  strength %.5f%s' % (s, u, v, p, '  true %5.2f' % true([s])[0] if true else ''))
        report(a, b)
        if true:
            w = true(a[0])
            m = (abs(w) > .1) & (a[2] > np.percentile(a[2], 70))
            print('the true direction in %.0f %% of the clear seconds, and the speed is %.0f %% of the true one (median)'
                  % (100 * (np.sign(a[1][m]) == np.sign(w[m])).mean(), 100 * np.median(a[1][m] / w[m])))
