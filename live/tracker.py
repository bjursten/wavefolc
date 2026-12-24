"""Several people at once, second by second.

A state says who is where: one number per person, the index of the room, plus the number of rooms if that person is still.
Every second each person may stop, start, stay or walk as far as a person can walk. Only the most likely states are kept.
If the motion jumps between two rooms faster than anybody can walk, a state with two people fits better.

Two people in one room count as one. The strongest mover often hides the others. That is in the measurement, not in this file.
"""
import collections
import heapq
import itertools
import math

MOST = 5                    # people
STATES, SMALLEST = 120, 1e-6
MOVES, STOPS, STARTS = 0.07, 0.2, 0.2       # per second: goes to another room, stops, starts again
REACH = 5.0                 # metres somebody may get between two rooms in one second, beyond that soon impossible.
#                             Longer than a step, because the middle of a room is not where the person was
COMES, LEAVES = 1 / 200, 1 / 900            # one more is moving, a mover is gone
PASSING, SITTING = 180, 3600                # seconds: how long somebody still is remembered, and in a room where people sit down
AGAIN, WITHIN = 10, 60      # one more person: the best guess this many of so many seconds, with nobody shown there
SILENT, WRONG, UNSEEN, ONE_MORE = 0.3, 0.03, 0.1, 0.03  # motion sensors: moves although it is off, went on by itself,
#                                                         somebody walked there unseen, it was one more person


class People:
    def __init__(self, names, nobody, distance, weight, seats=()):
        """names: the classes of the room model. distance[a][b]: metres to walk. weight: how much to trust one second.
        seats: rooms where people sit down"""
        self.nobody = names.index(nobody)
        self.ix = [i for i in range(len(names)) if i != self.nobody]
        self.rooms = [names[i] for i in self.ix]
        self.weight = weight
        n = self.n = len(self.rooms)
        self.gone = [LEAVES] * n + [1 / (SITTING if r in seats else PASSING) for r in self.rooms]
        self.can = []
        for a in range(n):
            w = [0.0 if a == b else math.exp(-max(0.0, distance[self.rooms[a]][self.rooms[b]] - REACH)) for b in range(n)]
            w = [x * MOVES / max(1.0, sum(w)) for x in w]
            w[a] = 1 - STOPS - sum(w)
            self.can.append(list(enumerate(w)) + [(a + n, STOPS)])
        self.can += [[(a + n, 1 - STARTS), (a, STARTS)] for a in range(n)]
        self.can = [sorted(c, key=lambda x: -x[1]) for c in self.can]
        self.p = {(k,): 0.5 / n for k in range(2 * n)}
        self.heard = {}         # room -> the seconds when it was the best guess although nobody was shown there

    def _keep(self, p):
        if len(p) > STATES:
            p = dict(heapq.nlargest(STATES, p.items(), key=lambda x: x[1]))
        total = sum(p.values())
        self.p = {s: x / total for s, x in p.items()}

    def step(self, scores):
        """scores: one second from Rooms.scores"""
        n, top = self.n, max(scores)
        room = [math.exp((scores[i] - top) * self.weight) for i in self.ix]
        quiet = math.exp((scores[self.nobody] - top) * self.weight)
        moved = collections.defaultdict(float)
        for state, x in self.p.items():
            parts = [((), x)]
            for person in state:
                parts = [(q + (to,), y * w) for q, y in parts for to, w in self.can[person] if y * w > SMALLEST]
            for q, y in parts:
                moved[tuple(sorted(q))] += y

        def fits(state):        # several people move: the second looks like one of their rooms
            m = [room[k] for k in state if k < n]
            return sum(m) / len(m) if m else quiet

        out = collections.defaultdict(float)
        for state, y in moved.items():
            stays = 1.0
            if len(state) > 1:
                for i, k in enumerate(state):
                    gone = self.gone[k]
                    rest = state[:i] + state[i + 1:]
                    out[rest] += y * gone * fits(rest)
                    stays -= gone
            if len(state) < MOST:
                stays -= COMES
                if y > 1e-4:
                    for k in range(n):
                        more = tuple(sorted(state + (k,)))
                        out[more] += y * COMES / n * fits(more)
            out[state] += y * stays * fits(state)
        self._keep(out)

    def sensor(self, room, news):
        """One second from an ordinary motion sensor. news: 'on' the second it goes on, 'off' while it is off, and 'empty' while it
        is off and nobody can be there. While it stays on it says nothing, because most sensors stay on for a while."""
        k, out = self.rooms.index(room), collections.defaultdict(float)
        for state, x in self.p.items():
            if news != 'on':
                out[state] += x * SILENT ** (state.count(k) + (state.count(k + self.n) if news == 'empty' else 0))
                continue
            more = ONE_MORE if len(state) < MOST else 0.0
            out[state] += x * (1 - UNSEEN - more) * (1 if k in state else WRONG)
            for i in range(len(state)):
                out[tuple(sorted(state[:i] + state[i + 1:] + (k,)))] += x * UNSEEN / len(state)
            if more:
                out[tuple(sorted(state + (k,)))] += x * more
        self._keep(out)

    def listen(self, scores, shown, now):
        """The strongest mover hides the others, but not all the time. A room that is the best guess again and again,
        although nobody is shown there, has one more person."""
        best = max(range(len(scores)), key=lambda i: scores[i])
        for r in shown:
            self.heard.pop(r, None)
        if best == self.nobody or self.rooms[self.ix.index(best)] in shown:
            return
        k = self.ix.index(best)
        times = self.heard[self.rooms[k]] = [t for t in self.heard.get(self.rooms[k], ()) if now - t < WITHIN] + [now]
        if len(times) >= AGAIN:
            out = collections.defaultdict(float)
            for state, x in self.p.items():
                more = len(state) < MOST and k not in state and k + self.n not in state
                out[tuple(sorted(state + (k,))) if more else state] += x
            self._keep(out)

    def answer(self):
        """-> ({rooms: probability}, {room: probability that somebody moves there})"""
        where, moving = collections.defaultdict(float), dict.fromkeys(self.rooms, 0.0)
        for state, x in self.p.items():
            where[tuple(sorted({self.rooms[k % self.n] for k in state}))] += x
            for k in {k for k in state if k < self.n}:
                moving[self.rooms[k]] += x
        return dict(where), moving


class Figures:
    """Steady figures from the answer. A figure stays where somebody was last seen, because somebody still can not be measured."""
    SURE, UNSURE = 0.7, 0.4     # when there is one more, and when there is one less
    KEEP = 0.5                  # a figure moves only when another room is twice as likely

    def __init__(self, distance, seats=()):
        self.distance, self.seats = distance, seats
        self.list, self.next, self.count = [], 1, 1

    def step(self, where, moving, now, empty=()):
        """now: seconds. empty: rooms where a sensor says that nobody is there. -> [{'id', 'room', 'moving'}]"""
        self.list = [f for f in self.list if now - f['seen'] < (10 if f['room'] in empty else SITTING if f['room'] in self.seats else PASSING)]
        for f in self.list:
            f['moving'] = False
        at_least = [sum(p for rooms, p in where.items() if len(rooms) >= n) for n in range(MOST + 2)]
        while at_least[self.count + 1] > self.SURE:
            self.count += 1
        while self.count > 1 and at_least[self.count] <= self.UNSURE:
            self.count -= 1
        if max(moving.values()) > 0.4:
            fits = {rooms: p for rooms, p in where.items() if len(rooms) == self.count} or where
            best = max(fits, key=fits.get)
            now_shown = {f['room'] for f in self.list}
            same = max((r for r in fits if set(r) <= now_shown), key=fits.get, default=None)
            self._move(same if same and fits[same] >= self.KEEP * fits[best] else best, moving, now)
        return [{k: f[k] for k in ('id', 'room', 'moving')} for f in self.list]

    def _move(self, rooms, moving, now):
        """The shortest total walk decides who went where. Farther than anybody can walk: it is somebody else."""
        slots = self.list + [None] * max(0, len(rooms) - len(self.list))
        who = min(itertools.permutations(slots, len(rooms)), key=lambda w: sum(self.distance[f['room']][r] if f else 50 for f, r in zip(w, rooms)))
        for f, r in zip(who, rooms):
            if f and self.distance[f['room']][r] > 7 + 2 * (now - f['seen']):
                self.list.remove(f)
                f = None
            if not f:
                f = {'id': self.next, 'room': r, 'seen': now}
                self.next += 1
                self.list.append(f)
            f['room'], f['moving'] = r, len(rooms) == 1 or moving[r] > 0.4
            if f['moving']:
                f['seen'] = now
        latest = {}
        for f in sorted(self.list, key=lambda f: f['seen']):        # two in one room can not be told apart
            latest[f['room']] = f
        self.list = [f for f in self.list if latest[f['room']] is f][-MOST:]
