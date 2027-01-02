<h1 align="center">Wavefolc</h1>

<h3 align="center">What an ordinary Wi-Fi router can sense: movement, rooms, direction, speed, breathing and more</h3>

![Animation of a house in 3D. Figures walk from room to room while lines between the router and the devices light up](docs/wavefolc.gif)

*Figure 1. Simulated demo. The figures are what the method works out from simulated radio signals and one simulated motion sensor. The black
rings show where the people really are. The one who sits still is not found.*

## Abstract

Everything that moves changes the radio channel between a Wi-Fi router and the devices around it. Wavefolc is an open project that finds out how much
can be read from that. The router is the sensor, and the devices already connected to it are the other ends of the links. No camera, no wearable
and no extra radio in the rooms is needed.

The largest part is a method for showing in which rooms people are moving, all the way from channel measurements to figures in a live 3D model of a house.
But the same measurements hold more: which way somebody walks and how fast, the slow rhythm of breathing, the hum of the mains, and the router's own
receiver. Two routers that measure each other can check each other, and the replies between them can be split into 16 paths instead of 4.

Some of this works in tests, some can be measured but is of no use yet, and some has failed. This page says which is which. It is a research
prototype, the tests are few, and nobody has reproduced them yet. The [technical report](REPORT.md) has the full account.

## What the router can sense

*Table 1. All parts of the project. The numbers are in [Results](#results).*

| Part | What it tells | How far it has come | Code |
|---|---|---|---|
| **Movement** | Something moves near a link, also through interior walls | Works | [sensing.py](examples/sensing.py) |
| **Rooms** | Which room somebody moves in | Works the same day, less well on another day | [sensing.py](examples/sensing.py) |
| **Several people** | Who is where, one to five people | A hint. The strongest mover hides the others | [live/](live/) |
| **Live 3D view** | Figures in a model of the house | Works, as good as the parts above | [live/](live/) |
| **Direction** | Whether somebody walks towards a link or away from it | Right in tests. Has not made the rooms better yet | [direction.py](examples/direction.py) |
| **Speed** | How fast the detour over a person changes, in metres per second | Two routers agree closely. A lower limit, not the walking speed | [paths.py](examples/paths.py) |
| **Two routers that check each other** | How large the error is, without cameras or sensors to compare with | Works on all links tested | [paths.py](examples/paths.py) |
| **16 paths instead of 4** | The echo between every pair of antennas, when both ends have four | Works on strong links, not on the weakest. Not used for people yet | [paths.py](examples/paths.py) |
| **Breathing** | The slow rhythm of somebody who lies still | Heard now and then, too seldom to be of use | [breathing.py](examples/breathing.py) |
| **Hum from the mains** | How the frequency of the power grid wanders | Works with many links. Has not helped to find people | [hum.py](examples/hum.py) |
| **The receiver's own steps** | What is electronics and what is movement | Works. Weak links become calmer | [sensing.py](examples/sensing.py), [gain.py](examples/gain.py) |
| **Distance and direction to a person** | Where somebody is, without learning the rooms | Failed so far | |
| **Somebody who sits still** | That somebody is there at all | Not found | |

## How it works

```mermaid
flowchart LR
  T[TV] <--> R((Router))
  S[Speaker] <--> R
  P[Smart plug] <--> R
  Q((Second<br/>router)) <--> R
  R --> C[Clean the<br/>measurements]
  C --> M[Movement] --> O[Rooms] --> W[People] --> V[Live 3D view]
  C --> D[Direction, speed<br/>and 16 paths]
  C --> B[Breathing]
  C --> H[Hum]
```

*Figure 2. The router measures. A computer on the same network does the calculations. The second router is only needed for the parts where two of them
check each other.*

**Measure.** The router measures the radio channel (CSI) to every device that stays in one place, 10 to 50 times a second. Each measurement has
a strength and a phase for many frequencies and four antennas. Nothing has to be installed on the devices. They only answer, as they always do.

**Clean.** The receiver itself looks like movement now and then. One antenna can jump in level, and the gain goes up and down in steps. Both are found
and removed. Before the phase can be used, the start time of each antenna is found and taken away.

**Movement and rooms.** The variation on each link is compared with the resting level of that link. Somebody walks around for 25 seconds in each room,
in at least two rounds, and a linear model learns what movement in each room looks like across all links.

**People.** A hidden Markov model follows one to five people. Nobody can move faster than a person walks, so movement that jumps between two distant
rooms is taken as two people. The figures are drawn live in a 3D model.

**Direction and speed.** An echo from a person takes a detour. When the detour gets shorter the phase turns one way, and when it gets longer it turns the
other way. How fast it turns gives the change in metres per second. Nothing has to be learned for this.

**Two routers that check each other.** When two routers measure each other, the radio takes the same path in both directions, but the receivers,
their noise and their clocks are different. What both of them see happened in the room. An error in the clocks would give opposite answers.

**16 paths instead of 4.** When the other end is also a router with four antennas, an ordinary reply leaves them 50 billionths of a second apart, so every
echo arrives in four copies. On a wide channel the
copies can be told apart. Then there is one channel for each pair of antennas.

**Breathing.** Three minutes of measurements are searched for a narrow, slow rhythm, and compared with the same link when nobody is there. Two different
devices have to agree, because electronics can have a rhythm of its own.

**Hum.** The levels of the antennas change a little at 50 and 100 Hz. The frequency of the mains wanders all the time, and the same wander shows up in
many links.

[docs/method.md](docs/method.md) describes every step so that it can be repeated with other hardware.

## Results

*Table 2. Main results from tests with real measurements. The demos are not included.*

| Question | Result | Compare with |
|---|---|---|
| **Movement and rooms** | | |
| Does a link react to movement? | 10 times the resting level, on a good link | |
| Which room, one person, learned on the same day | 77 % of 5 s windows. 89 % without one unreliable link | Chance 11 % |
| Which room, one person, learned on another day ¹ | 47 % of 3 s windows from one other day, 65 % from two | 68 % from the same day. Chance 17 % |
| Which room, several people, helped by motion sensors | 26 of 43 test positions | About 19 by luck |
| Somebody who sits still | Not found | |
| **Direction, speed and two routers** | | |
| Which way somebody walks, from the phase ² | 9 of 9 walks with a known direction. 73 % of all moves the tracker showed | 50 % by luck |
| Do two routers agree on shorter or longer? ³ | In all of 1708 seconds with clear movement. 98 % of 417 at 2.4 GHz | About 50 % when shifted in time. 84 % between links that do not share a path |
| How much does their speed differ? | 2 to 3 cm/s (median) | |
| Are the 16 paths real? ⁴ | The same path agrees in both directions, 0.28 to 0.37 on strong links. Not on the weakest, 0.08 | Other paths 0.03 to 0.07. At most 0.09 when shifted in time |
| Distance to a person, from the echoes | Failed. The two directions hardly agree | |
| Direction to a person, from the 16 paths | Failed. The echo comes from many directions at once | |
| **Breathing and hum** | | |
| Breathing ⁵ | Heard now and then, too seldom to be of use | Not heard with nobody in the building |
| Hum from the mains | Follows the frequency of the power grid, correlation 0.81 to 0.90 | At most 0.62 when shifted in time |
| **The measurements themselves** | | |
| Motion shown when it is quiet, antenna jumps removed | 0.6 % of the time | 52 % before |
| Resting level when the gain steps are kept apart | 44 % lower on average. Nothing on links that were calm already | 0.1 % with the steps shuffled, in a first version |
| Is weak movement measured better with more records? ⁶ | Agreement 0.59 at 49 a second, 0.64 at 98 | 0.28 at 10 a second |

¹ A separate test with fewer rooms and links and a simpler model, so it cannot be compared with the row above. ([Table 7](REPORT.md#4-results))

² Few walks, one person at a time. ([Table 9](REPORT.md#4-results))

³ Seconds with clear movement in both directions. ([Table 11](REPORT.md#two-routers-that-check-each-other))

⁴ Rank correlation of how the echo is spread over the paths, second by second. ([Table 12](REPORT.md#sixteen-paths-instead-of-four))

⁵ Nobody counted the breaths, so it has not been proved. ([Breathing](REPORT.md#breathing))

⁶ Correlation between two random halves of the links, in the calmer half of the seconds. It says how reliable the motion value is, not
whether the room is right. ([Table 8](REPORT.md#4-results))

Every room result comes from recordings that the model had not seen. [The report](REPORT.md#4-results) has all tables, the controls, and the attempts
that failed.

## Limitations

- **Another day is harder.** A room model that had learned on one day was less accurate on another. Rooms should be learned on several days.
- **Several people are hard.** The strongest mover hides the others. Measuring more often has not solved it.
- **Stillness is not seen.** A figure that stays where somebody sat down is an assumption, not a measurement.
- **The parts are not joined yet.** The live program uses movement and rooms. Direction, speed, the 16 paths, breathing and hum are separate programs,
  and none of them has made the rooms better so far.
- **Agreement is not truth.** Two routers that agree show that the measurement is not noise. They do not show where somebody is.
- **Few tests.** They were made with one type of router, and some limits were chosen on the same data as they were tested on.

## Contribution and related work

Sensing people with Wi-Fi is a research field of its own. Telling rooms apart, following several people, reading the direction from the phase and
hearing breathing are not new. What has not been found elsewhere:

- An open project that joins all the steps with the router itself as the sensor and only ordinary devices at the other end.
- Use of the Broadcom chip's own channel monitor through an open driver.
- Splitting ordinary replies by their antenna delays to follow movement, and checking the split with two routers in both directions. The delays have been
  used before to find the direction to a device ([related work](REPORT.md#2-related-work)).
- The wander of the mains read from Wi-Fi channel measurements.

The searches for the last two were short.

Not finding something does not prove that it does not exist. The report shows [how the search was made](REPORT.md#is-it-new) and lists the
[closest earlier work](REPORT.md#2-related-work). If you know of something, please open an issue.

## Reproduce

The demo needs no router. It simulates a house, the people in it and what a router would measure:

```
git clone https://github.com/bjursten/wavefolc && cd wavefolc
pip install numpy
python3 live/run.py demo
```

Each of the other parts has a small demo of its own, also without a router:

```
python3 examples/direction.py demo
python3 examples/paths.py demo
python3 examples/breathing.py demo
python3 examples/hum.py demo
python3 examples/gain.py demo
```

The simulations show that the calculations work. They say nothing about how well the method works on real measurements. To use a real router,
follow [live/README.md](live/README.md#with-your-own-router). The recordings behind the results are not published, because they show when people
are present.

### Hardware

The router's Wi-Fi chip has to give channel measurements, and the router has to run software that can read them.

| Router chip | Status |
|---|---|
| Broadcom BCM43684, with OpenWrt and Linux's open `brcmfmac` driver | Tested. [Patch](patches/822-wifi-brcmfmac-bca-read-the-csi-monitor-ring.patch) and [guide](docs/csimon.md) are included. The patch is also [in the OpenWrt port](https://github.com/mlody1212/openwrt-archer-ax6000-11000/tree/main/ax6000/optional), as an option |
| Other chips with open CSI tools, such as some from Qualcomm and MediaTek | Movement, rooms, people and breathing only need amplitudes, so they should fit. Direction, speed and the 16 paths need the phase too. Not tested |

Starting the monitor with a full client list can take a radio down. Read the [pitfalls](docs/csimon.md#limits-and-pitfalls) first. The chip only measures
its own clients. In the tests where routers measured each other, that check had been changed locally in the firmware, and the change is not included here.

### Contents

| | |
|---|---|
| **[REPORT.md](REPORT.md)** | Technical report: method, results, limitations and references |
| **[docs/method.md](docs/method.md)** | The method step by step, for any hardware |
| **[docs/csimon.md](docs/csimon.md)** | Reading the Broadcom chip: commands, record format and pitfalls |
| **[live/](live/)** | The whole method as a running program, with the 3D view |
| **[examples/sensing.py](examples/sensing.py)** | Motion, rooms and one person, in one small Python program |
| **[examples/phase.py](examples/phase.py)** | How to use the phase from the Broadcom chip |
| **[examples/direction.py](examples/direction.py)** | Which way somebody walks, from the phase |
| **[examples/paths.py](examples/paths.py)** | 16 paths, speed, and two routers that check each other |
| **[examples/breathing.py](examples/breathing.py)** | Breathing. [breathing_test.py](examples/breathing_test.py) tests it on public recordings with a known rate |
| **[examples/hum.py](examples/hum.py)** | The wander of the mains |
| **[examples/gain.py](examples/gain.py)** | The receiver's gain steps, kept apart from movement |

## Open questions

- **Does it hold in other buildings?** Repeated tests are what the method needs most.
- **Does it hold with other chips?** Give `Chain.step()` in [live/run.py](live/run.py) one second of amplitudes at a time.
- **How can somebody who sits still be found?** Several ways have been tried, and none of them held. The next one is to listen for breathing with two
  routers at once, because what both hear cannot come from one receiver.
- **How can two people be told from one?** Neither better tracking nor more records a second has been enough. Direction and the 16 paths are new clues,
  and they have not been tested with two people.
- **Do the 16 paths make the rooms better?** They give four times as many numbers for every wide link. A small neural network that can use them is being
  built. It is not here, because it has not been tested on enough days that it has not seen.

Results that contradict these are as welcome as results that confirm them.

## Ethics and privacy

The method works through interior walls, and nobody notices it. Use it only on your own network and in your own home, and tell the people who
live there. The measurements never leave your network.

## Credits and licence

[mlody1212](https://github.com/mlody1212) wrote the support for the Broadcom chip in `brcmfmac` and the
[OpenWrt port](https://github.com/mlody1212/openwrt-archer-ax6000-11000) that the tests ran on. The ring layout comes from Broadcom's
`bcm_csimon.h` (ISC licence), and no code was copied.

Everything here is under the [ISC licence](LICENSE). No firmware is included.
