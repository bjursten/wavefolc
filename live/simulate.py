"""Invented people in the invented house, and what the router would measure.

Each link is a steady channel plus one reflection per person. The phase of the reflection follows the length of the path
router - person - device, so the room model gets nothing for free: it has to learn the rooms from the measurements, as in a real home.
The strengths and the noise are guesses. The results say nothing about how well this works in a real house.
"""
import heapq
import math

import numpy as np

SPEED = 0.9                         # m/s
FREQUENCIES = 299792458 / np.linspace(5.49e9, 5.57e9, 14)     # wavelengths over 80 MHz


class House:
    def __init__(self, plan):
        self.plan, self.rooms = plan, plan['rooms']
        self.doors = [(a, b, (x, z)) for a, b, x, z in plan['doors']]
        self.distance = {a: {b: self.length(self.route(self.rooms[a]['stand'], a, self.rooms[b]['stand'], b)) for b in self.rooms} for a in self.rooms}

    @staticmethod
    def length(points):
        return sum(math.dist(a, b) for a, b in zip(points, points[1:]))

    def route(self, p, a, q, b):
        """Shortest way through the doors. -> points"""
        heap, seen = [(0.0, a, [tuple(p)])], {}
        best = (math.inf, [tuple(p), tuple(q)])
        while heap:
            d, room, way = heapq.heappop(heap)
            if room == b and d + math.dist(way[-1], q) < best[0]:
                best = (d + math.dist(way[-1], q), way + [tuple(q)])
            if d >= best[0] or seen.get((room, way[-1]), math.inf) <= d:
                continue
            seen[room, way[-1]] = d
            for x, y, door in self.doors:
                if room in (x, y) and door not in way:
                    heapq.heappush(heap, (d + math.dist(way[-1], door), y if room == x else x, way + [door]))
        return best[1]

    def spot(self, room, rng):
        """Somewhere on the floor, not in the furniture."""
        x0, z0, x1, z1 = self.rooms[room]['box']
        while True:
            x, z = rng.uniform(x0 + 0.5, x1 - 0.5), rng.uniform(z0 + 0.5, z1 - 0.5)
            if not any(abs(x - f['at'][0]) < f['size'][0] / 2 + 0.2 and abs(z - f['at'][1]) < f['size'][2] / 2 + 0.2 for f in self.plan.get('furniture', ())):
                return x, z


class Person:
    """Walks to a room, does something there, sits or stands still for a while, and goes on."""

    def __init__(self, house, room, rng):
        self.house, self.room, self.rng = house, room, rng
        self.at, self.way, self.busy, self.rest = np.array(house.spot(room, rng)), [], int(rng.integers(2, 6)), 0.0

    def step(self, dt):
        """-> moving"""
        if self.rest > 0:
            self.rest -= dt
            return False
        if not self.way:
            self.busy -= 1
            room = self.room
            if self.busy < 0:
                self.busy = int(self.rng.integers(2, 6))
                self.rest = self.rng.uniform(10, 60)
                room = str(self.rng.choice([r for r in self.house.rooms if r != self.room]))
            goal = self.house.rooms[room].get('seat') if self.busy == 0 else None
            self.way = self.house.route(self.at, self.room, goal or self.house.spot(room, self.rng), room)[1:]
            self.room = room
            if self.rest > 0:
                return False
        left = SPEED * dt
        while self.way and left > 0:
            d = math.dist(self.at, self.way[0])
            if d <= left:
                self.at, left = np.array(self.way.pop(0)), left - d
            else:
                self.at = self.at + (np.array(self.way[0]) - self.at) * left / d
                left = 0
        return True

    def is_in(self):
        """The room the person is in right now, also on the way through others."""
        x, z = self.at
        return next((r for r, v in self.house.rooms.items() if v['box'][0] <= x <= v['box'][2] and v['box'][1] <= z <= v['box'][3]), self.room)


class Air:
    """The links between the router and the devices."""

    def __init__(self, plan, rng, noise=0.025):
        self.rng, self.noise, self.router = rng, noise, np.array(plan['router'])
        self.names, self.devices = list(plan['devices']), np.array(list(plan['devices'].values()))
        shape = (len(self.names), len(FREQUENCIES), 4)
        self.steady = 1 + 0.45 * (rng.normal(size=shape) + 1j * rng.normal(size=shape))
        self.turn = np.exp(2j * np.pi * rng.random((len(self.names), 1, 4)))

    def record(self, people):
        """-> amplitudes [link, frequency, antenna]"""
        h = self.steady.copy()
        for at in people:
            there = np.hypot(*(self.router - at)) + np.hypot(*(self.devices - at).T)
            extra = there - np.hypot(*(self.devices - self.router).T)
            strength = 0.35 * np.exp(-extra / 0.8) + 0.03 * np.exp(-extra / 5)
            h += strength[:, None, None] * np.exp(-2j * np.pi * there[:, None, None] / FREQUENCIES[None, :, None]) * self.turn
        h += self.noise * (self.rng.normal(size=h.shape) + 1j * self.rng.normal(size=h.shape))
        return np.abs(h) * self.rng.uniform(0.9, 1.1, (len(h), 1, 1))     # the receiver changes its gain


class World:
    def __init__(self, plan, people, seed=1):
        self.rng = np.random.default_rng(seed)
        self.house, self.air = House(plan), Air(plan, self.rng)
        self.people = [Person(self.house, str(r), self.rng) for r in self.rng.choice(list(self.house.rooms), people, replace=False)]
        self.sensors = {r: 0.0 for r in plan.get('sensors', ())}

    def second(self):
        """-> {link: amplitudes [record, frequency, antenna]}, truth, {room: 'on' or 'off'} from the motion sensors"""
        records, moved = [], set()
        for _ in range(10):
            for p in self.people:
                if p.step(0.1):
                    moved.add(id(p))
            records.append(self.air.record([p.at + self.rng.normal(0, 0.0005, 2) for p in self.people]))
        records = np.array(records)
        truth = [{'room': p.is_in(), 'x': round(float(p.at[0]), 2), 'z': round(float(p.at[1]), 2), 'moving': id(p) in moved} for p in self.people]
        news = {}
        for r in self.sensors:
            seen = any(t['room'] == r and t['moving'] for t in truth)
            if seen and self.sensors[r] <= 0:
                news[r] = 'on'
            elif self.sensors[r] <= 0:
                news[r] = 'off'
            self.sensors[r] = 10.0 if seen else self.sensors[r] - 1
        return {n: records[:, i] for i, n in enumerate(self.air.names)}, truth, news

    def lesson(self, room, seconds=25):
        """Somebody walks around in one room, or nobody at all. -> [second]"""
        at, goal, out = np.array(self.house.spot(room, self.rng)) if room else None, None, []
        for _ in range(seconds):
            records = []
            for _ in range(10):
                if room:
                    if goal is None or math.dist(at, goal) < 0.1:
                        goal = np.array(self.house.spot(room, self.rng))
                    at = at + (goal - at) * min(1.0, SPEED * 0.1 / max(math.dist(at, goal), 1e-9))
                records.append(self.air.record([at] if room else []))
            records = np.array(records)
            out.append({n: records[:, i] for i, n in enumerate(self.air.names)})
        return out
