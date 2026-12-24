#!/usr/bin/env python3
"""Wavefolc, the whole method live: measurements -> rooms -> several people -> a 3D view in the browser. Needs numpy.

  run.py demo [people]              invented people in an invented house. Open http://127.0.0.1:8000
  run.py score [people] [minutes]   the same without the view: how often is it right?

With your own router, after you have drawn your home in house.json. Records from csimon come in on standard input:

  ... | run.py record <room> <round>    25 seconds while somebody walks around in the room. "nobody" is a room too
  ... | run.py live                     learn from the recordings and show the view

HOUSE, RECORDINGS, HOST and PORT can be set in the environment. Nobody else can open the view unless you change HOST.
"""
import http.server
import json
import os
import re
import sys
import threading
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, '..', 'examples')]
import sensing
import simulate
import tracker

NOBODY = 'nobody'
RECORDINGS = os.environ.get('RECORDINGS', os.path.join(HERE, 'recordings'))
PAGES = {'/': ('index.html', 'text/html; charset=utf-8'), '/view.js': ('view.js', 'text/javascript; charset=utf-8')}


class Chain:
    """Learns from recordings [(round, room, [second])] and turns seconds into figures. A second is {link: amplitudes}."""

    def __init__(self, recordings, house):
        every = [s for _, _, seconds in recordings for s in seconds]
        self.links = [k for k in sorted(set().union(*every)) if np.mean([k in s for s in every]) >= 0.8]
        if not self.links:
            raise SystemExit('No client was there in at least 80 % of the seconds')
        self.size = {k: next(sensing.average(s[k][:1]).shape[1] for s in every if k in s) for k in self.links}
        rows = [(r, room, np.array([self.row(s) for s in self.clean(seconds)])) for r, room, seconds in recordings]
        self.mean = np.nanmean(np.concatenate([x for _, _, x in rows]), axis=0)
        rows = [(r, room, self.fill(x)) for r, room, x in rows]
        self.model = sensing.Rooms(np.concatenate([x for _, _, x in rows]), [room for _, room, x in rows for _ in x])
        if len({r for r, _, _ in rows}) < 2 or set(self.model.names) - set(house.rooms) != {NOBODY}:
            raise SystemExit('Record at least two rounds, "%s" too, and only rooms that are in house.json' % NOBODY)
        self.tested = sensing.test(rows)
        seats = self.seats = {r for r, v in house.rooms.items() if 'seat' in v}
        self.people = tracker.People(self.model.names, NOBODY, house.distance, self.trust(rows), seats)
        self.figures, self.shown, self.now = tracker.Figures(house.distance, seats), [], 0
        self.steady, self.second = {}, {}       # second: the last one, without antenna jumps

    @staticmethod
    def clean(seconds, steady=None):
        """Seconds in order, without the jumps in the antenna levels."""
        steady = {} if steady is None else steady
        return [{k: steady.setdefault(k, sensing.Steady())(a) for k, a in s.items()} for s in seconds]

    def row(self, second):
        """One second of all links as one row. A link that is silent, or has changed bandwidth, is unknown."""
        parts = []
        for k in self.links:
            a = second.get(k)
            ok = a is not None and len(a) >= 5 and sensing.average(a[:1]).shape[1] == self.size[k]
            parts.append(sensing.fingerprint([a]) if ok else np.full(self.size[k], np.nan))
        return np.concatenate(parts)

    def fill(self, x):
        return np.where(np.isfinite(x), x, self.mean)

    @staticmethod
    def trust(rows):
        """How much one second is worth: what makes the probabilities right in a round the model has not seen."""
        s, y = [], []
        for out in sorted({r for r, _, _ in rows}):
            train = [(room, x) for r, room, x in rows if r != out]
            model = sensing.Rooms(np.concatenate([x for _, x in train]), [room for room, x in train for _ in x])
            for r, room, x in rows:
                if r == out and room in model.names:
                    p = model.scores(x)
                    w = [p[i:i + sensing.WINDOW].mean(axis=0) for i in range(len(p) - sensing.WINDOW + 1)]
                    s += [v - v.max() for v in w]
                    y += [v[model.names.index(room)] - v.max() for v in w]

        def loss(t):        # with a floor, or a single bad window makes it distrust everything
            return -np.mean([np.log(0.98 * np.exp(k / t) / np.exp(v / t).sum() + 0.02 / len(v)) for v, k in zip(s, y)])
        # 1.35: trust each second a little less, because neighbouring seconds are alike
        return 1 / (1.35 * sensing.WINDOW * min((2 ** (k / 2) for k in range(-4, 25)), key=loss))

    def step(self, second, news=()):
        """news: {room: 'on', 'off' or 'empty'} from motion sensors, if there are any. In a room without a seat, off means empty.
        -> [{'id', 'room', 'moving'}]"""
        self.now += 1
        second, = self.clean([second], self.steady)
        self.second = second
        x = self.row(second)
        if np.isfinite(x).mean() >= 0.5:        # half of the links are enough
            scores = self.model.scores(self.fill(x)[None])[0]
            self.people.step(scores)
            self.people.listen(scores, {f['room'] for f in self.shown}, self.now)
        news = {r: 'empty' if what == 'off' and r not in self.seats else what for r, what in dict(news).items() if r in self.people.rooms}
        for room, what in news.items():
            self.people.sensor(room, what)
        self.shown = self.figures.step(*self.people.answer(), self.now, [r for r, what in news.items() if what == 'empty'])
        return self.shown


def stream():
    """Records from csimon on standard input. -> {client: amplitudes}, one second at a time"""
    parts, lock, done = [], threading.Lock(), threading.Event()

    def read():
        while chunk := os.read(0, 65536):       # not sys.stdin: its lock would crash the program when it ends
            with lock:
                parts.append(chunk)
        done.set()

    threading.Thread(target=read, daemon=True).start()
    rest = b''
    while not done.is_set():
        time.sleep(1)
        with lock:
            data = rest + b''.join(parts)
            parts.clear()
        whole = len(data) // 2048 * 2048
        rest, second = data[whole:], {}
        for (client, _), a in sensing.read_csimon(data[:whole]).items():
            if len(a) > len(second.get(client, ())):
                second[client] = a
        yield second


def record(room, number):
    """Saves one recording. The file names hold no addresses, but the files do: keep them to yourself."""
    seconds = [s for _, s in zip(range(25), stream())]
    if not any(seconds):
        raise SystemExit('No records came in')
    os.makedirs(RECORDINGS, exist_ok=True)
    name = os.path.join(RECORDINGS, '%d-%s.npz' % (number, room))
    np.savez_compressed(name, **{'%d %s' % (i, k): a.astype(np.float32) for i, s in enumerate(seconds) for k, a in s.items()})
    print('%s: %d clients, %.0f records per second and client' % (name, len(set().union(*seconds)), np.mean([len(a) for s in seconds for a in s.values()])))


def recorded():
    out = []
    for f in sorted(os.listdir(RECORDINGS)) if os.path.isdir(RECORDINGS) else ():
        if m := re.fullmatch(r'(\d+)-(.+)\.npz', f):
            seconds = {}
            with np.load(os.path.join(RECORDINGS, f)) as z:
                for key in z.files:
                    i, client = key.split(' ')
                    seconds.setdefault(int(i), {})[client] = z[key]
            out.append((int(m[1]), m[2], [seconds[i] for i in sorted(seconds)]))
    if not out:
        raise SystemExit('No recordings in ' + RECORDINGS)
    return out


def invented(plan, people, seed=1):
    """An invented house with a trained chain."""
    world = simulate.World(plan, people, seed)
    lessons = [(r, room, world.lesson(room)) for r in (1, 2, 3) for room in list(world.house.rooms) + [None]]
    return world, Chain([(r, room or NOBODY, s) for r, room, s in lessons], world.house)


def score(plan, people, minutes, seed=1):
    world, chain = invented(plan, people, seed)
    print('SIMULATED house: shows that the chain works, says nothing about a real home')
    print('one person, a round the model has not seen: %.0f %% of the windows' % (100 * chain.tested[0]))
    truth, shown, was = [], [], [{}] * len(world.people)
    for _ in range(60 * minutes):
        second, now, news = world.second()
        for p, q in zip(now, was):
            p['for'] = q.get('for', 0) + 1 if p['moving'] and q.get('room') == p['room'] else 1     # seconds moving in this room
        was = now
        truth.append([p for p in now if p['moving']])
        shown.append(chain.step(second, news))
    truth, shown = truth[30:], shown[30:]

    def count(late):
        """late: compare with where people are that many seconds later. A long time shows what luck gives."""
        found = [(any(f['room'] == p['room'] for f in shown[i]), p['for'] > 5) for i in range(len(shown)) for p in truth[(i + late) % len(truth)]]
        return np.array([100 * np.mean([f for f, _ in found]), 100 * np.mean([f for f, long in found if long])])
    print('somebody moves, and there is a figure in the same room: %.0f %% of the time' % count(0)[0])
    print('  after more than five seconds in the room: %.0f %%' % count(0)[1])
    print('  by luck: %.0f %% and %.0f %%' % tuple(np.mean([count(k) for k in range(len(truth) // 4, 3 * len(truth) // 4, 15)], axis=0)))
    print('figures on average %.1f, people %d of whom %.1f move' % (np.mean([len(s) for s in shown]), len(world.people), np.mean([len(t) for t in truth])))


def busy(second, plan):
    """How much each link varies, for the lines in the view. Only clients that are drawn in house.json."""
    return {k: round(sensing.motion(a), 3) for k, a in second.items() if k in plan.get('devices', ()) and len(a) >= 5}


def serve(state, house):
    """state: a dict that changes every second"""
    plan = json.dumps(house.plan).encode()

    class Page(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            path = self.path.split('?')[0]
            if path in PAGES:
                with open(os.path.join(HERE, 'view', PAGES[path][0]), 'rb') as f:
                    self.answer(f.read(), PAGES[path][1])
            elif path in ('/house', '/state'):
                self.answer(plan if path == '/house' else json.dumps(state).encode(), 'application/json')
            else:
                self.send_error(404)

        def answer(self, body, kind):
            self.send_response(200)
            for k, v in (('Content-Type', kind), ('Content-Length', str(len(body))), ('Cache-Control', 'no-store')):
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_):
            pass

    host, port = os.environ.get('HOST', '127.0.0.1'), int(os.environ.get('PORT', 8000))
    server = http.server.ThreadingHTTPServer((host, port), Page)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    print('open http://%s:%d' % (host, port), flush=True)


def main(what, *args):
    with open(os.environ.get('HOUSE', os.path.join(HERE, 'house.json'))) as f:
        plan = json.load(f)
    if what == 'score':
        score(plan, int(args[0]) if args else 2, max(3, int(args[1])) if args[1:] else 10)
    elif what == 'record' and len(args) == 2:
        if args[0] not in list(plan['rooms']) + [NOBODY]:
            raise SystemExit('Rooms: %s, %s' % (', '.join(plan['rooms']), NOBODY))
        record(args[0], int(args[1]))
    elif what == 'demo':
        world, chain = invented(plan, int(args[0]) if args else 2)
        state, start = {'figures': [], 'truth': [], 'links': {}}, time.monotonic()
        serve(state, world.house)
        for i in range(10 ** 9):
            second, truth, news = world.second()
            state.update(figures=chain.step(second, news), truth=truth, links=busy(chain.second, plan))
            time.sleep(max(0.0, start + i + 1 - time.monotonic()))
    elif what == 'live':
        house = simulate.House(plan)
        chain, state = Chain(recorded(), house), {'figures': [], 'links': {}}
        print('one person, a round the model has not seen: %.0f %% of the windows' % (100 * chain.tested[0]))
        serve(state, house)
        for second in stream():
            state.update(figures=chain.step(second), links=busy(chain.second, plan))
    else:
        sys.exit(__doc__)


if __name__ == '__main__':
    try:
        main(*(sys.argv[1:] or ['']))
    except KeyboardInterrupt:
        pass
