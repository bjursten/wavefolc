#!/usr/bin/env python3
"""Use the phase in csimon records, not only the amplitudes.

    phase.py demo          simulated records
    phase.py FILE          raw csimon records from one client, as in docs/csimon.md

Three things have to be put right first: the rows are not evenly spaced in frequency, each 20 MHz block has its own sign,
and single antennas jump in time from record to record."""
import sys
import numpy as np

SPACING = 312.5e3                                                   # Hz between two tones
BLOCK = [-24, -20, -16, -12, -8, -4, 1, 4, 8, 12, 16, 20, 24]      # a 20 MHz block above the middle of the channel
SIGN = np.array([1, -1, -1, -1, 1, -1, -1, -1])                    # of each 20 MHz block, from the lowest frequency


def tones(blocks):
    """The tone of each row, from the middle of the channel. blocks: 1, 4 or 8, for 20, 80 or 160 MHz."""
    if blocks == 1:
        return np.array([-26, -24, -20, -16, -12, -8, -4, 4, 8, 12, 16, 20, 24, 26])
    half = blocks // 2
    up = [6] if blocks == 4 else []
    for b in range(half):
        middle = 32 + 64 * b
        up += ([middle - 26] if b else []) + [middle + t for t in BLOCK]
        if b < half - 1:
            up += [middle + 26] * (2 if b % 2 == 0 else 1)          # one tone is there twice
    return np.array([-t for t in reversed(up)] + up)


def read(path, times=False):
    """-> tones, channel[record, tone, antenna], and with times the seconds of each record: from the first one, or with times='chip' by the
    clock that all clients of one radio share. Only the most common bandwidth."""
    raw = np.fromfile(path, np.uint8)
    raw = raw[:len(raw) // 2048 * 2048].reshape(-1, 2048)
    width = np.bincount(raw[:, 92]).argmax()
    tone = tones({3: 1, 15: 4, 30: 8}[int(width)])
    raw = raw[raw[:, 92] == width]
    clock = raw[:, 20:24].copy().view('<u4')[:, 0].astype(np.int64)
    clock = np.cumsum(np.r_[clock[0] if times == 'chip' else 0, (np.diff(clock) + 2 ** 31) % 2 ** 32 - 2 ** 31]) / 1e6       # it wraps after 71 minutes
    iq = raw[:, 96:96 + 16 * len(tone)].copy().view('<i2').reshape(-1, len(tone), 4, 2).astype(float)
    h = iq[..., 0] + 1j * iq[..., 1]
    heard = (h != 0).any(1)                                         # an antenna can be silent for a while
    h, heard = h[:, :, heard.mean(0) > .5], heard[:, heard.mean(0) > .5]
    out = straighten(tone, h[heard.all(1)])
    return (*out, clock[heard.all(1)]) if times else out


def straighten(tone, h):
    """Leave out the tone that is there twice, and give all blocks the same sign."""
    once = np.r_[True, np.diff(tone) > 0]
    tone, h = tone[once], h[:, once]
    return tone, h * sign(tone)[None, :, None]


def sign(tone):
    half = (tone[-1] + 31) // 64 * 64                              # 0, 128 or 256 tones on each side of the middle
    return SIGN[(tone + half) // 64] if half else np.ones(len(tone))


def line_up(h, rest, tone):
    """Shift each antenna of one record in time and phase until it fits the record rest."""
    out = np.empty_like(h)
    for a in range(h.shape[1]):
        both, best = h[:, a] * rest[:, a].conj(), 0.0
        for width, step in (600e-9, 1e-9), (1e-9, .02e-9):         # first roughly, then closely
            delays = np.arange(best - width, best + width, step)
            fit = np.exp(2j * np.pi * np.outer(delays, tone * SPACING)) @ both
            best = delays[abs(fit).argmax()]
        out[:, a] = h[:, a] * np.exp(2j * np.pi * best * tone * SPACING) * np.exp(-1j * np.angle(fit[abs(fit).argmax()]))
    return out


def change(h, tone):
    """How much ten records differ, with the phase. Compare with the value at rest."""
    h = h / np.sqrt((abs(h) ** 2).mean((1, 2), keepdims=True))
    rest = h[len(h) // 2]
    h = np.array([line_up(x, rest, tone) for x in h])
    n = 15 if len(tone) >= 56 else 3
    mean = lambda x: np.stack([x[:, i:i + n].mean(1) for i in range(0, len(tone) - n + 1, n // 2)], 1)
    z = mean(h * rest.conj()) / mean(abs(rest[None]) ** 2)
    return float(np.median(z.std(0) / abs(z.mean(0))))


def demo(records=100, seed=1):
    """160 MHz. The first half is still. Then somebody moves, 5 m longer than the direct path."""
    q, tone = np.random.default_rng(seed), tones(8)
    path = lambda m: np.exp(-2j * np.pi * tone * SPACING * m / 3e8)[:, None]
    a, b, c = np.exp(2j * np.pi * q.random((3, 1, 4)))
    h = []
    for k in range(records):
        moving = .2 * np.exp(.9j * k) * path(5) * c if k >= records // 2 else 0
        noise = .02 * (q.normal(size=(len(tone), 4)) + 1j * q.normal(size=(len(tone), 4)))
        jump = np.exp(2j * np.pi * np.outer(tone * SPACING, q.integers(0, 2, 4) * 3.125e-9))
        h.append((path(0) * a + .6 * path(9) * b + moving + noise) * jump * path(q.normal() * 20) * np.exp(2j * np.pi * q.random()))
    return tone, np.array(h) * sign(tone)[None, :, None]


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    tone, h = straighten(*demo()) if sys.argv[1] == 'demo' else read(sys.argv[1])
    for i in range(0, len(h) - 9, 10):
        print('records %5d-%-5d change %.3f' % (i, i + 9, change(h[i:i + 10], tone)))
