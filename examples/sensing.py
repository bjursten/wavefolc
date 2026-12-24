#!/usr/bin/env python3
"""Motion and rooms from Wi-Fi channel measurements. The method is described in docs/method.md. Needs numpy.

  sensing.py demo              a simulated house, to see the steps work
  sensing.py motion <file>     motion per second and client, from records read from csimon
  sensing.py links <file>      does each link measure the room, or only its own noise and jumps?

Only read_csimon() knows about the Broadcom chip. Everything else takes amplitudes as an array
[record, frequency, antenna], about ten records per second, from any hardware.
"""
import sys

import numpy as np

RECORDS = 10        # records in one value, about one second
WINDOW = 5          # seconds behind one answer
SHRINK = 0.5        # 0 = trust the measured covariance, 1 = ignore it
DIM = 60            # directions kept before the covariance is estimated
NOISE = 0.1         # coherence below this over five seconds: the link shows nothing but its own noise
JUMP, SHAPE = 0.06, 0.02        # an antenna level has jumped this much, while the shape over the frequencies changed less than this


def read_csimon(source):
    """source: a file name, or the bytes themselves. -> {(client, frequencies): amplitudes [record, frequency, antenna]}"""
    raw, out = np.frombuffer(source, np.uint8) if isinstance(source, bytes) else np.fromfile(source, np.uint8), {}
    for r in raw[:len(raw) // 2048 * 2048].reshape(-1, 2048):
        rows = {30: 120, 15: 60, 3: 14}.get(int(r[92]))     # 160, 80 and 20 MHz. The rest of the record is old memory
        if rows:
            iq = r[96:96 + 16 * rows].copy().view('<i2').reshape(rows, 4, 2).astype(float)
            out.setdefault((r[4:10].tobytes().hex(), rows), []).append(np.hypot(iq[..., 0], iq[..., 1]))
    return {k: np.array(v) for k, v in out.items()}


def average(amp):
    """Average neighbouring frequencies. -> [record, value]"""
    n = amp.shape[1]
    k = 15 if n >= 60 else 3
    return np.concatenate([amp[:, i:i + k].mean(axis=1) for i in range(0, n - k + 1, k // 2)], axis=1)


def variation(amp):
    """How much each value varies over the records, relative to its mean, when the strength of each record is removed."""
    a = average(amp)
    a = a / np.maximum(a.mean(axis=1, keepdims=True), 1e-9)
    m = a.mean(axis=0)
    return np.where(m > 0, a.std(axis=0) / np.maximum(m, 1e-9), np.nan)


def motion(amp):
    """One number for a link and a second."""
    return float(np.nanmedian(variation(amp)))


class Steady:
    """Removes jumps in the antenna levels from one link. On some links one receive antenna changes its level in a single step, again and
    again, with nobody there. For variation() that looks like somebody who moves. A person changes the shape over the frequencies, but
    a jump only changes the levels of the antennas against each other. Call it with one second at a time, in order."""
    MEMORY, LEAST = 200, 50     # records behind the resting shape, and how many are needed before anything is removed

    def __init__(self):
        self.past, self.jumps = None, 0.0       # jumps: the share of the last records that were corrected

    def __call__(self, amp):
        a = average(amp).reshape(len(amp), -1, amp.shape[2])        # [record, value, antenna]
        if self.past is None or self.past.shape[1:] != a.shape[1:]:
            self.past = a[:0]
        out, self.jumps = amp, 0.0
        if len(self.past) >= self.LEAST and len(a):
            ratio = a / np.maximum(np.median(self.past, axis=0), 1e-9)
            level = np.maximum(np.median(ratio, axis=1, keepdims=True), 1e-3)
            jumped = np.abs(level / level.mean(axis=2, keepdims=True) - 1).max(axis=(1, 2)) > JUMP
            jumped &= np.median(np.abs(ratio / level - 1), axis=(1, 2)) < SHAPE
            out, self.jumps = np.where(jumped[:, None, None], amp / level, amp), float(jumped.mean())
        self.past = np.concatenate([self.past, a])[-self.MEMORY:]       # as they came, or the resting shape would follow the jumps
        return out


def coherence(amp):
    """How much of the variation is still there in the next record: near 0 for noise, towards 1 for a slow change.
    Use five seconds or more. The records must be in order and evenly spaced, about ten per second."""
    a = average(amp)
    a = a / np.maximum(a.mean(axis=1, keepdims=True), 1e-9)
    d = a - a.mean(axis=0)
    return float((d[1:] * d[:-1]).sum() / max((d ** 2).sum(), 1e-12)) + 1 / len(d)     # 1/n: the mean was estimated too


def fingerprint(links):
    """One second of all links, always in the same order -> one row for Rooms."""
    return np.log(1000 * np.nan_to_num(np.concatenate([variation(a) for a in links])) + 3)


class Rooms:
    """Shrunk linear discriminant. "Nobody moving" is a class like the others."""

    def __init__(self, X, y):
        self.names = sorted(set(y))
        y = np.asarray(y)
        self.mean = X.mean(axis=0)
        inside = np.concatenate([X[y == r] - X[y == r].mean(axis=0) for r in self.names])
        self.scale = 1 / np.maximum(inside.std(axis=0), 0.05)
        Z = self._z(X)
        self.mid = Z.mean(axis=0)
        V = np.linalg.svd(Z - self.mid, full_matrices=False)[2][:DIM].T
        P = (Z - self.mid) @ V
        M = np.array([P[y == r].mean(axis=0) for r in self.names])
        R = np.concatenate([P[y == r] - m for r, m in zip(self.names, M)])
        C = R.T @ R / max(1, len(R) - len(M))
        C = (1 - SHRINK) * C + SHRINK * np.trace(C) / len(C) * np.eye(len(C))
        A = np.linalg.solve(C, M.T).T
        self.w, self.b = A @ V.T, -0.5 * (A * M).sum(axis=1)

    def _z(self, X):
        return np.clip((X - self.mean) * self.scale, -6, 6)

    def scores(self, X):
        """-> [second, class], higher is more likely"""
        return (self._z(X) - self.mid) @ self.w.T + self.b


def test(recordings):
    """recordings: [(round, room, X)]. Learn from all rounds but one, test on that one.
    -> right windows (mean over rooms), right recordings, recordings"""
    hit, whole = {}, []
    for out in sorted({r for r, _, _ in recordings}):
        train = [(room, X) for r, room, X in recordings if r != out]
        model = Rooms(np.concatenate([X for _, X in train]), [room for room, X in train for _ in X])
        for r, room, X in recordings:
            if r == out:
                s = model.scores(X)
                w = np.array([s[i:i + WINDOW].mean(axis=0) for i in range(len(s) - WINDOW + 1)])
                hit.setdefault(room, []).extend(np.array(model.names)[w.argmax(axis=1)] == room)
                whole.append(model.names[s.mean(axis=0).argmax()] == room)
    return float(np.mean([np.mean(v) for v in hit.values()])), int(sum(whole)), len(whole)


def shuffled(recordings, times=20, seed=1):
    """The same test with the room names shuffled within each round: what the method gives when there is nothing to learn."""
    rng, out = np.random.default_rng(seed), []
    for _ in range(times):
        mixed = []
        for r in sorted({r for r, _, _ in recordings}):
            part = [x for x in recordings if x[0] == r]
            mixed += [(r, part[i][1], x[2]) for i, x in zip(rng.permutation(len(part)), part)]
        out.append(test(mixed)[0])
    return out


class Tracker:
    """One person, second by second. Only somebody who moves can change room, and somebody still looks like "nobody moving"."""
    MOVES, STOPS, STARTS = 0.25, 0.1, 0.005     # per second

    def __init__(self, names, nobody, weight=0.1):
        self.q, self.weight = names.index(nobody), weight
        self.ix = [i for i in range(len(names)) if i != self.q]
        self.names = [names[i] for i in self.ix]
        n = len(self.ix)
        self.moving, self.still = np.full(n, 0.5 / n), np.full(n, 0.5 / n)

    def step(self, scores):
        """scores: one row from Rooms.scores -> (room, probability, moving)"""
        like = np.exp((scores - scores.max()) * self.weight)
        m, s, n = self.moving, self.still, len(self.ix)
        moving = (m * (1 - self.MOVES - self.STOPS) + (m.sum() - m) * self.MOVES / max(1, n - 1) + s * self.STARTS) * like[self.ix]
        still = (s * (1 - self.STARTS) + m * self.STOPS) * like[self.q]
        z = moving.sum() + still.sum()
        self.moving, self.still = moving / z, still / z
        p = self.moving + self.still
        return self.names[int(p.argmax())], float(p.max()), bool(self.moving.sum() > 0.5)


def demo():
    print('SIMULATED house: shows that the steps work, says nothing about a real home')
    rng = np.random.default_rng(3)
    rooms, links = ['hall', 'kitchen', 'living room', 'office', 'nobody'], 6
    pattern = {r: 0.0 if r == 'nobody' else 0.12 * rng.random((links, 14, 4)) ** 2 for r in rooms}
    static = 1 + rng.random((links, 14, 4))

    def second(room):
        v = np.sqrt(0.02 ** 2 + (pattern[room] * rng.uniform(0.5, 1.5)) ** 2)
        amp = static * (1 + v * rng.normal(size=(RECORDS, links, 14, 4)))
        return [np.abs(amp[:, k]) * 100 for k in range(links)]

    rec = [(r, room, np.array([fingerprint(second(room)) for _ in range(25)])) for r in (1, 2) for room in rooms]
    hit, whole, n = test(rec)
    print('unseen round: %.0f %% of the windows, %d of %d recordings. Chance %.0f %%, shuffled names %.0f %%'
          % (100 * hit, whole, n, 100 / len(rooms), 100 * np.mean(shuffled(rec))))
    model = Rooms(np.concatenate([X for _, _, X in rec]), [room for _, room, X in rec for _ in X])
    track = Tracker(model.names, 'nobody')
    for t, room in enumerate(['hall'] * 6 + ['kitchen'] * 6 + ['nobody'] * 6 + ['office'] * 6):
        links_now = second(room)
        where, p, moves = track.step(model.scores(fingerprint(links_now)[None])[0])
        print('%3d s  truth %-12s shown %-12s %3.0f %%  %s' % (t, room, where, 100 * p, 'moving' if moves else 'still'))


def main():
    if sys.argv[1:] == ['demo']:
        demo()
    elif len(sys.argv) == 3 and sys.argv[1] == 'motion':
        for (client, rows), amp in read_csimon(sys.argv[2]).items():
            print('client ...%s, %d frequencies, %d records' % (client[-4:], rows, len(amp)))
            steady = Steady()
            for i in range(0, len(amp) - RECORDS + 1, RECORDS):
                v = motion(steady(amp[i:i + RECORDS]))
                print('%5d  %.3f  %s' % (i // RECORDS, v, '#' * min(60, int(v * 200))))
    elif len(sys.argv) == 3 and sys.argv[1] == 'links':
        for (client, rows), amp in read_csimon(sys.argv[2]).items():
            steady, jumps = Steady(), []
            for i in range(0, len(amp) - RECORDS + 1, RECORDS):
                steady(amp[i:i + RECORDS])
                jumps.append(steady.jumps > 0)
            w = [amp[i:i + 5 * RECORDS] for i in range(0, len(amp) - 5 * RECORDS + 1, 5 * RECORDS)]
            if w:
                c = [coherence(a) for a in w]
                m = [np.median([motion(a[i:i + RECORDS]) for i in range(0, len(a), RECORDS)]) for a in w]
                print('client ...%s, %d frequencies, %d windows of 5 s: motion %.3f to %.3f, coherence %.2f to %.2f, only noise in %.0f %%, antenna jumps in %.0f %% of the seconds'
                      % (client[-4:], rows, len(w), min(m), max(m), min(c), max(c), 100 * np.mean(np.array(c) < NOISE), 100 * np.mean(jumps)))
    else:
        sys.exit(__doc__)


if __name__ == '__main__':
    main()
