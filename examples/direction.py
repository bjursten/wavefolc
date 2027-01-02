#!/usr/bin/env python3
"""Is somebody on the way towards a link or away from it? From the phase in csimon records.

    direction.py demo      simulated records: first somebody walks towards the link, then away from it
    direction.py FILE      raw csimon records from one client, as in docs/csimon.md, at least 30 per second

An echo from a person always takes a detour between the device and the router. When the detour gets shorter the echo turns one way
against everything that stands still, and when it gets longer it turns the other way. The answer is between -1 (longer) and 1 (shorter).
It says nothing about where the person is or which way that is in the building: for that, the places of the router and the devices are needed."""
import sys
import numpy as np
from phase import SPACING, read, straighten, tones, sign

SLOW, FAST, NOISE = 2.0, 20.0, 22.0         # Hz: an echo from somebody who walks, and where there is only noise
LEAST = 25                                  # records in one second


def steady(h, tone, rounds=4):
    """Take away what the receiver does by itself: a start time for each antenna and one phase for each record. -> channel, its still part"""
    h = h / np.maximum(abs(h).mean(1, keepdims=True), 1e-9)
    w, rest = 2 * np.pi * tone * SPACING * 1e-9, h[len(h) // 2]                 # radians per ns
    near = np.flatnonzero(np.diff(tone) == 4)
    for _ in range(rounds):
        z = h * rest.conj()
        late = np.angle((z[:, near + 1] * z[:, near].conj()).sum(1)) / (2 * np.pi * 4 * SPACING * 1e-9)
        for _ in range(3):
            e = z * np.exp(-1j * late[:, None] * w[None, :, None])
            e = e * np.exp(-1j * np.angle(e.sum((1, 2))))[:, None, None]
            late = late + (e.imag * w[None, :, None]).sum(1) / np.maximum((abs(e) * w[None, :, None] ** 2).sum(1), 1e-9)
        e = np.exp(-1j * late[:, None] * w[None, :, None])
        out = h * e * np.exp(-1j * np.angle((z * e).sum((1, 2))))[:, None, None]
        rest = out.mean(0)
    return out, rest


def direction(t, h, tone):
    """t: seconds. h: [record, tone, antenna], about one second. -> (-1 to 1, strength). Compare the strength with the value at rest."""
    if len(t) < LEAST:
        return np.nan, np.nan
    out, rest = steady(h, tone)
    d = ((out - rest) * np.hanning(len(t) + 2)[1:-1, None, None]).reshape(len(t), -1)
    still = rest.ravel()
    d = d - np.outer(d @ still.conj(), still) / (abs(still) ** 2).sum()
    f = np.arange(SLOW, NOISE + .1, .5)
    turn = np.exp(-2j * np.pi * np.outer(f, t - t[0]))
    plus, minus = (abs(turn @ d) ** 2).mean(1) / len(t) ** 2, (abs(turn.conj() @ d) ** 2).mean(1) / len(t) ** 2
    walk = f <= FAST
    noise = (plus[~walk].mean() + minus[~walk].mean()) / 2
    plus, minus = np.maximum(plus[walk] - noise, 0).sum(), np.maximum(minus[walk] - noise, 0).sum()
    return float((plus - minus) / (plus + minus + 1e-12)), float(plus + minus)


def demo(seconds=10, rate=45, seed=2):
    """80 MHz. The detour gets shorter for half of the time and then longer, by one metre a second."""
    q, tone, n = np.random.default_rng(seed), tones(4), seconds * rate
    t = np.sort(q.uniform(0, seconds, n))
    path = lambda m: np.exp(-2j * np.pi * (5.2e9 + tone * SPACING) * m / 3e8)[:, None]
    a, b = np.exp(2j * np.pi * q.random((2, 1, 4)))
    h = []
    for x in t:
        noise = .05 * (q.normal(size=(len(tone), 4)) + 1j * q.normal(size=(len(tone), 4)))
        jump = np.exp(2j * np.pi * np.outer(tone * SPACING, q.integers(-2, 3, 4) * 6.25e-9 + q.normal() * 5e-8))
        h.append((a + .15 * b * path(4 + abs(x - seconds / 2)) + noise) * jump * np.exp(2j * np.pi * q.random()))
    return t, straighten(tone, np.array(h) * sign(tone)[None, :, None])


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    if sys.argv[1] == 'demo':
        t, (tone, h) = demo()
    else:
        tone, h, t = read(sys.argv[1], times=True)
    for s in np.arange(np.ceil(t[0]), t[-1] - .99):
        k = (t >= s) & (t < s + 1)
        d, power = direction(t[k], h[k], tone)
        print('%5d s  %5.2f  strength %.5f  %s' % (s, d, power, 'shorter' if d > .3 else 'longer' if d < -.3 else ''))
