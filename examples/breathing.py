#!/usr/bin/env python3
"""Breathing of somebody who lies still, from Wi-Fi channel measurements. Needs numpy.

    breathing.py demo                       simulated links
    breathing.py EMPTY FILE EMPTY FILE      raw csimon records of two devices. For each of them an hour or more with nobody there, and then the
                                            recording to listen in, at least three minutes
    breathing_test.py ZIP                   test on public recordings with a known rate

In real use it has been sure too seldom to show that somebody is there, and nobody has counted the breaths. See REPORT.md.

A chest moves the signal less than the slow drift of the link itself, so one look is not enough. Five steps:
  1. the receiver's own gain is taken away. Two ways, and the chip decides which one works:
     shape: amplitudes, divided by the mean of their antenna. For receivers whose gain is steady or moves in steps
     phase: the angle between two receive antennas. For receivers whose gain jumps from record to record
  2. the spectrum of three minutes, on a log scale, minus its own smooth slope: breathing is a narrow peak above it
  3. the height is compared with the same link when nobody is there
  4. the rate is followed from minute to minute. It may glide, not jump (hidden Markov model)
  5. it counts only when links to two different devices give the same rate. Electronics can have a rhythm too

It says that somebody breathes near those links, and how fast. It does not say who, or in which room.
Records must be evenly spaced before they are used: see even(). A clock that is wrong by a few percent moves the rate as much.
Not a medical device.
"""
import sys

import numpy as np

FS, LONG, PART = 10, 1800, 600                          # records a second, window (3 min), part of it (1 min)
F = np.fft.rfftfreq(2 * PART, 1 / FS) * 60              # breaths a minute
BAND, SLOPE = (F >= 12) & (F <= 28), (F >= 5) & (F <= 45)
RATES, LOGF, HANN = F[BAND], np.log(np.maximum(F, 1)), np.hanning(PART)[:, None]


def shape(amp):
    """(records, antennas, tones) -> (records, antennas * tones), without the level and the receiver's gain steps"""
    mean = amp.mean(2)
    y, level = amp / mean[:, :, None], np.round(40 * np.log10(mean)).astype(int)        # steps of 0.5 dB
    for a in range(y.shape[1]):
        k = level[:, a] - level[:, a].min()
        n = np.bincount(k).astype(float)
        m = np.stack([np.bincount(k, y[:, a, j]) for j in range(y.shape[2])], 1) / np.maximum(n, 1)[:, None]
        y[:, a] -= ((m - y[:, a].mean(0)) * (n / (n + 10))[:, None])[k]
    return y.reshape(len(y), -1)


def phase(csi):
    """(records, receive antennas, tones), complex -> (records, pairs * tones), the angle between the antennas of each pair"""
    n = csi.shape[1]
    q = np.concatenate([csi[:, i] * csi[:, j].conj() for i in range(n) for j in range(i + 1, n)], 1)
    return np.angle(q * np.exp(-1j * np.angle(q.mean(0))))


def even(t, x):
    """records at the times t (seconds) -> FS records a second"""
    g = np.arange(t[0], t[-1], 1 / FS)
    k = np.clip(np.searchsorted(t, g, 'right') - 1, 0, len(t) - 2)
    w = ((g - t[k]) / np.maximum(t[k + 1] - t[k], 1e-9)).reshape(-1, *[1] * (x.ndim - 1))
    return x[k] * (1 - w) + x[k + 1] * w


def peaks(x, way=shape):
    """one to three minutes of records -> height above the smooth slope, for every rate in RATES"""
    y = way(x)
    mid = np.median(y, 0)
    y = np.clip((y - mid) / (1.48 * np.median(abs(y - mid), 0) + 1e-6), -4, 4)
    p = sum(abs(np.fft.rfft((z - z.mean(0)) * HANN, 2 * PART, axis=0)) ** 2
            for z in (y[i:i + PART] for i in range(0, len(y) - PART + 1, PART // 2)))
    c = y - y.mean(0)
    w = np.maximum((c[1:] * c[:-1]).sum(0) / np.maximum((c * c).sum(0), 1e-9), 0) ** 2  # tones that change smoothly count more
    s = np.log((p / p[F > 60].mean(0)) @ (w / max(w.sum(), 1e-9)) + 1e-9)
    return (s - np.polyval(np.polyfit(LOGF[SLOPE], s[SLOPE], 2), LOGF))[BAND]


def minutes(x, way=shape):
    return np.array([peaks(x[i:i + LONG], way) for i in range(0, len(x) - LONG + 1, 60 * FS)])


class Link:
    """One link. Learn it from at least an hour with nobody there."""
    def __init__(self, empty, way=shape):
        self.way, h = way, minutes(empty, way)
        self.mean, self.spread = h.mean(0), np.maximum(h.std(0), .2)

    def score(self, x):
        return np.clip((minutes(x, self.way) - self.mean) / self.spread, -4, 6)


def follow(score, start=1 / 30, stop=1 / 60, high=2., overlap=2.5):
    """scores (minutes, rates) -> for every minute: probability that somebody breathes, and the rate. Looks back only."""
    n = len(RATES)
    near = np.maximum(1 - abs(np.subtract.outer(np.arange(n), np.arange(n))) / 2, 0)
    go = np.zeros((n + 1, n + 1))
    go[0, 0], go[0, 1:], go[1:, 0], go[1:, 1:] = 1 - start, start / n, stop, (1 - stop) * near / near.sum(1, keepdims=True)
    p, out = np.r_[1., np.zeros(n)], []
    for z in score:
        p = p @ go
        p[1:] *= np.exp((high * z - high * high / 2) / overlap)
        p /= p.sum()
        out.append((1 - p[0], RATES[p[1:].argmax()]))
    return np.array(out)


def breathing(scores, sure=.9, apart=1.):
    """{device: scores} -> for every minute the rate that two devices agree on, or nan"""
    r = [follow(s) for s in scores.values()]
    out = np.full(len(r[0]), np.nan)
    for i in range(len(r)):
        for j in range(i):
            ok = (r[i][:, 0] > sure) & (r[j][:, 0] > sure) & (abs(r[i][:, 1] - r[j][:, 1]) <= apart)
            out[ok] = ((r[i][:, 1] + r[j][:, 1]) / 2)[ok]
    return out


def simulate(rng, hours, chest=0., rate=None, hum=0.):
    """A made-up link: 4 antennas x 12 tones, noise, slow drift, gain steps. chest: size of the breathing, hum: of a fixed rhythm"""
    n = int(hours * 3600 * FS)
    t = np.arange(n) / FS
    drift = np.cumsum(rng.standard_normal((n, 6)), 0) * .0004
    drift -= np.stack([np.convolve(d, np.ones(1201) / 1201, 'same') for d in drift.T], 1)
    x = 1 + .25 * rng.standard_normal(48) + drift @ rng.standard_normal((6, 48)) * .5 + .006 * rng.standard_normal((n, 48))
    if rate is not None:
        x += chest * np.sin(2 * np.pi * np.cumsum(rate / 60) / FS)[:, None] * rng.standard_normal(48)
    x += hum * np.sin(2 * np.pi * .25 * t)[:, None] * rng.standard_normal(48)
    x = np.maximum(x, .1).reshape(n, 4, 12)
    low = np.cumsum(rng.random((n, 4)) < .03, 0) % 2
    return 1000 * x * np.where(low, 10 ** (-2.7 / 20), 1)[:, :, None] * (1 + .02 * low[:, :, None] * np.linspace(-1, 1, 12))


def demo():
    rng = np.random.default_rng(7)
    n = 2 * 3600 * FS
    rate = 15 + 2 * np.sin(np.linspace(0, 5, n))
    print('simulated links, nothing here is measured')
    for name, chest in (('nobody', 0.), ('somebody asleep', .003)):
        s = {}
        for k, (size, hum) in {'a': (chest, 0), 'b': (.8 * chest, 0), 'c': (0, 0), 'd': (0, .004)}.items():
            seed = rng.integers(1 << 30)            # the same link, first empty and then with or without the sleeper
            a = simulate(np.random.default_rng(seed), 1.)
            b = simulate(np.random.default_rng(seed), 2., size, rate if size else None, hum)
            s[k] = Link(a).score(b)
        r = breathing(s)
        true = rate[LONG - 1::60 * FS][:len(r)]
        ok = ~np.isnan(r)
        print('%-16s heard %3.0f %% of the minutes' % (name, 100 * ok.mean())
              + (', rate off by %.1f a minute (median)' % np.median(abs(r - true)[ok]) if ok.any() else ''))


def load(path):
    from phase import read
    tone, h, t = read(path, times=True)
    parts = np.array_split(np.arange(len(tone)), 12)
    return even(t, np.stack([abs(h[:, p]).mean(1) for p in parts], 2))


if __name__ == '__main__':
    if sys.argv[1:] == ['demo']:
        demo()
    elif len(sys.argv) == 5:
        s = {k: Link(load(sys.argv[k])).score(load(sys.argv[k + 1])) for k in (1, 3)}
        n = min(map(len, s.values()))
        for m, r in enumerate(breathing({k: v[:n] for k, v in s.items()})):
            print('%4d min  %s' % (m + LONG // FS // 60, '-' if np.isnan(r) else '%.1f breaths a minute' % r))
    else:
        sys.exit(__doc__)
