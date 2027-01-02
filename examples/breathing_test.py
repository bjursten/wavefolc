#!/usr/bin/env python3
"""Steps 1 and 2 of breathing.py against a known rate. Needs numpy.

    breathing_test.py BreatheSmartv2.zip

The recordings are public: a breathing manikin between two Wi-Fi routers, 3 to 30 breaths a minute, with 0 to 30 dB
taken away from the transmitter. National Institute of Standards and Technology, https://doi.org/10.18434/mds2-2963
(212 MB, not included here). They belong to: Mosleh et al., IEEE Access 2022, https://doi.org/10.1109/ACCESS.2022.3230003
There is no recording without breathing in them, so this says nothing about false alarms.
"""
import io
import sys
import tarfile
import zipfile

import numpy as np

import breathing as b


def read(z, name):
    """-> true rate, complex records (n, 2 transmit, 3 receive, 56 tones), evenly spaced by the clock of the receiver"""
    t = tarfile.open(fileobj=io.BytesIO(z.read(name)))
    f = {k: t.extractfile(m).read().decode() for m in t.getmembers() for k in ('real', 'imag', 'status', 'config0001.csv')
         if m.isfile() and m.name.endswith((k, '_csi_%s_log.csv' % k))}
    num = {k: np.array([r.split(',') for r in f[k].split()], float) for k in ('real', 'imag', 'status')}
    rate = [float(r.split(',')[1]) for r in f['config0001.csv'].split() if r.startswith('bpm,') and r.count(',') == 1][-1]
    x = num['real'] + 1j * num['imag']
    x = np.stack([np.stack([x[:, 114 * (3 * rx + tx):][:, :56] for rx in range(3)], 1) for tx in range(2)], 1)
    return rate, num['status'][:, 0] - num['status'][0, 0], x


def rates(t, x, long):
    """-> the rate by amplitudes and the rate by phase, for every stretch of long records"""
    a = b.even(t, abs(x).reshape(len(x), 6, 56))
    # the common phase is random from record to record, so the angle is taken first and then spaced evenly
    p = b.even(t, np.concatenate([b.phase(x[:, k]) for k in range(2)], 1))
    return [[b.RATES[b.peaks(v[i:i + long], way).argmax()] for i in range(0, len(v) - long + 1, 600)]
            for v, way in ((a, b.shape), (p, lambda y: y))]


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    z = zipfile.ZipFile(sys.argv[1])
    print('right = within one breath a minute')
    for db in (0, 10, 20, 30):
        ok = []
        for bpm in range(12, 29):
            rate, t, x = read(z, 'Table 5/Att%ddB/BPM%d.tar.gz' % (db, bpm))
            ok.append([abs(r[0] - rate) <= 1 for r in rates(t, x, 600)])
        print('1 minute,  -%2d dB: amplitudes %2d, phase %2d right of %d' % (db, *np.sum(ok, 0), len(ok)))
    for db in (0, 10, 20):
        rate, t, x = read(z, 'Table 4/Att%ddB/BreathingPattern6_1.tar.gz' % db)
        r = rates(t, x, b.LONG)
        print('3 minutes, -%2d dB: amplitudes %2d, phase %2d right of %d' % (db, *[(abs(np.array(v) - rate) <= 1).sum() for v in r], len(r[0])))
