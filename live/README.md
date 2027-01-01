# The whole method, live

```
pip install numpy
python3 live/run.py demo
```

Open <http://127.0.0.1:8000>. Two invented people walk around in an invented house. The program only gets what a router and a
motion sensor in the hall would measure, and shows where it thinks they are. The black rings show where they really are.
The view loads [three.js](https://threejs.org) from a CDN, so the browser needs internet access.

![The invented house from above with walking figures](../docs/wavefolc.gif)

| File | What it does |
|---|---|
| [`run.py`](run.py) | Learns the rooms, runs once a second and serves the view |
| [`tracker.py`](tracker.py) | Follows one to five people, and decides which figures to show |
| [`simulate.py`](simulate.py) | The invented people and what the router would measure |
| [`house.json`](house.json) | Rooms, doors, walls, furniture and devices |
| [`view/`](view) | The 3D view |

`examples/sensing.py` does the measuring part: removing antenna jumps, motion, fingerprints and the room model.

## How well does it work?

**The simulation only shows that the parts fit together.** Its rooms are far easier to tell apart than real ones.
Ten simulated minutes, `run.py score <people>`:

| People | Somebody moves, figure in the same room | After more than 5 s in the room | By luck |
|---|---|---|---|
| 1 | 86 % | 98 % | 13 % |
| 2 | 79 % | 97 % | 23 % |
| 3 | 72 % | 80 % | 31 % |

**On real measurements**, with a trained room model and help from motion sensors, the tracker in this folder was compared with a
version that has extra rules.

| | This tracker | With extra rules |
|---|---|---|
| Right room, several people moving | 26 of 43 test positions | 26 of 43. About 19 would be luck |
| Within 3.5 m | 30 of 43 | 30 of 43 |
| False second figure with one person moving | 40 % of the time | 28 % |

The rule that a silent sensor empties its room, and the memory rules, were moved here from that version after it was clear
that the tracker was worse without them. The positions are therefore not an untouched test.

The correction for [jumps in the antenna levels](../docs/method.md#remove-jumps-in-the-antenna-levels) was added after these tests. On real
measurements it makes the same decisions as the version whose numbers are in the [report](../REPORT.md#4-results), table 6.
The simulated house has no such jumps.

Nobody has run this folder with a real router yet. The way in was tested with
invented records in the chip's own format, from recording to live view.

## With your own router

1. Draw your home in `house.json`. `stand` is where a figure stands in a room, and `seat` is where it sits down. Give a room a
   `seat` only if people sit still there, because figures are remembered much longer in those rooms.
2. Get records from the router, about ten per second and device (thin them out if there are more). For the Broadcom chip, see
   [docs/csimon.md](../docs/csimon.md), then for example:

   ```
   ssh router 'while :; do dd if=/sys/class/net/phy0-ap0/device/csimon bs=65536 2>/dev/null; sleep 0.2; done' | python3 live/run.py record kitchen 1
   ```
3. Record every room, and `nobody`, in at least two rounds, on different days. Rooms learned on a single day are
   recognised less well on another. Move around all the time in
   each room, and have nobody else walking about.
4. Pipe the same stream into `run.py live`. It first prints how often it was right in a round it had not seen. If that is not far
   above chance, move or add devices. No tracker will repair it.

For other hardware, give `Chain.step()` one second at a time as `{link: amplitudes}`, with the amplitudes as
`[record, frequency, antenna]`.

Ordinary motion sensors make a big difference for several people. `Chain.step(second, {'hall': 'on'})` takes them: `on` the
second a sensor goes on, `off` while it is off. `run.py live` does not read any sensors by itself.

## Keep it private

The recordings contain the addresses of your devices and show when people are there. They stay in `live/recordings`, which git
ignores. The view is only open to the computer that runs it. If you set `HOST=0.0.0.0`, everybody on your network can see it, and
it has no password. Tell the people who live with you.
