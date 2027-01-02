<h1 align="center">Wavefolc</h1>

<h3 align="center">A method for seeing where people move, with a Wi-Fi router as the sensor</h3>

![Animation of a house in 3D. Figures walk from room to room while lines between the router and the devices light up](docs/wavefolc.gif)

*Figure 1. Simulated demo. The figures are what the method works out from simulated radio signals and one simulated motion sensor. The black
rings show where the people really are. The one who sits still is not found.*

## Abstract

Somebody who moves changes the radio channel between a Wi-Fi router and the devices around it. Wavefolc is an open method that uses this to
show in which rooms people are moving. The router is the sensor, and the devices already connected to it are the other ends of the links. The
method covers the whole way from channel measurements to figures in a live 3D model of a house, and needs no camera, no wearable and no
extra radio in the rooms.

In tests with one person moving, the right room was named in 77 to 89 % of the 5-second windows when the rooms were learned on the same day
(chance 11 %). Learned on another day the result was clearly lower. With several people moving, and help from ordinary motion sensors, the
right room was found for 26 of 43 test positions, where luck would give about 19. Somebody who sits still is not found.

This is a research prototype. The tests are few, and nobody has reproduced them yet. The [technical report](REPORT.md) has the full account,
including what did not work.

## Research questions

1. Can a router measure movement on its links to ordinary devices that stay in one place?
2. Does the pattern across all links tell which room the movement is in, also on another day?
3. Can several people be followed at the same time?

## Method

```mermaid
flowchart LR
  T[TV] <--> R((Router))
  S[Speaker] <--> R
  P[Smart plug] <--> R
  R --> M[Motion] --> O[Rooms] --> W[People] --> V[Live 3D view]
```

*Figure 2. The router measures. A computer on the same network does the calculations and shows the view.*

1. **Measure.** The router measures the radio channel (CSI) to every device that stays in one place, about ten times a second. Only the
   amplitudes are used. The phase can also tell which way somebody walks, but that is not in the live program.
2. **Motion.** The variation on each link is compared with the resting level of that link. Jumps in the level of single receive antennas
   look like motion with nobody there, and are removed.
3. **Rooms.** Somebody walks around for 25 seconds in each room, in at least two rounds. A linear model learns what movement in each room
   looks like across all links.
4. **People.** A hidden Markov model follows one to five people. Nobody can move faster than a person walks, so motion that jumps between two
   distant rooms is taken as two people.
5. **View.** The figures are drawn live in a 3D model.

[docs/method.md](docs/method.md) describes every step so that it can be repeated with other hardware.

## Results

*Table 1. Main results from tests with real measurements. The demo is not included.*

| Question | Result | Compare with |
|---|---|---|
| Does a link react to movement? | 10 times the resting level, on a good link | |
| Which room, one person, learned on the same day | 77 % of 5 s windows. 89 % without one unreliable link | Chance 11 % |
| Which room, one person, learned on another day ¹ | 47 % of 3 s windows from one other day, 65 % from two | 68 % from the same day. Chance 17 % |
| Which room, several people, helped by motion sensors | 26 of 43 test positions | About 19 by luck |
| Motion shown when it is quiet | 0.6 % of the time | 52 % before the antenna jumps were removed |
| Is weak movement measured better with more records? ² | Agreement 0.59 at 49 a second, 0.64 at 98 | 0.28 at 10 a second |
| Which way somebody walks, from the phase ³ | 9 of 9 walks with a known direction. 73 % of all moves the tracker showed | 50 % by luck |
| Somebody who sits still | Not found | |
| Breathing ⁴ | Heard now and then, too seldom to be of use | Not heard with nobody in the building |
| Hum from the mains ⁵ | Follows the frequency of the power grid, correlation 0.81 to 0.90 | At most 0.62 when shifted in time |

¹ A separate test with fewer rooms and links and a simpler model, so it cannot be compared with the row above. The kind of movement also differed
between the days, which may explain a part of the drop. When other people were in the building too, learning on more days hardly helped.
([Table 7](REPORT.md#4-results))

² Correlation between two random halves of the links, in the calmer half of the seconds. It says how reliable the motion value is, not
whether the room is right. ([Table 8](REPORT.md#4-results))

³ Few walks, one person at a time. It has not made the rooms or the number of people better yet. ([Table 9](REPORT.md#4-results))

⁴ On two links to the same router, with three minutes of data. Nobody counted the breaths, so it has not been proved.
([Breathing](REPORT.md#breathing))

⁵ A finding about what the measurements contain. It has not helped to find people. ([Hum from the mains](REPORT.md#hum-from-the-mains))

Every room result comes from recordings that the model had not seen. [Section 4 of the report](REPORT.md#4-results) has all tables, the controls
with shuffled room names, and the attempts that failed.

## Limitations

- **Another day is harder.** A room model that had learned on one day was less accurate on another. Rooms should be learned on several days.
- **Several people are hard.** The strongest mover hides the others. Measuring more often has not solved it.
- **Stillness is not seen.** A figure that stays where somebody sat down is an assumption, not a measurement.
- **Few tests.** They were made with one type of router, and some limits were chosen on the same data as they were tested on.

## Contribution and related work

Sensing people with Wi-Fi is a research field of its own, and telling rooms apart or following several people is not new. What has not been
found elsewhere is an open project that joins all the steps with the router itself as the sensor and only ordinary devices at the other end.
No earlier use of the Broadcom chip's own channel monitor through an open driver has been found either.

Not finding something does not prove that it does not exist. The report shows [how the search was made](REPORT.md#is-it-new) and lists the
[closest earlier work](REPORT.md#2-related-work). If you know of something, please open an issue.

## Reproduce

The demo needs no router. It simulates a house, the people in it and what a router would measure:

```
git clone https://github.com/bjursten/wavefolc && cd wavefolc
pip install numpy
python3 live/run.py demo
```

The simulation shows that the parts fit together. It says nothing about how well the method works on real measurements. To use a real router,
follow [live/README.md](live/README.md#with-your-own-router). The recordings behind the results are not published, because they show when people
are present.

### Hardware

The router's Wi-Fi chip has to give channel measurements, and the router has to run software that can read them.

| Router chip | Status |
|---|---|
| Broadcom BCM43684, with OpenWrt and Linux's open `brcmfmac` driver | Tested. [Patch](patches/822-wifi-brcmfmac-bca-read-the-csi-monitor-ring.patch) and [guide](docs/csimon.md) are included. The patch is also [in the OpenWrt port](https://github.com/mlody1212/openwrt-archer-ax6000-11000/tree/main/ax6000/optional), as an option |
| Other chips with open CSI tools, such as some from Qualcomm and MediaTek | Should fit, because the method only needs amplitudes. Not tested |

Starting the monitor with a full client list can take a radio down. Read the [pitfalls](docs/csimon.md#limits-and-pitfalls) first.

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

## Open questions

- **Does it hold in other buildings?** Repeated tests are what the method needs most.
- **Does it hold with other chips?** Give `Chain.step()` in [live/run.py](live/run.py) one second of amplitudes at a time.
- **How can somebody who sits still be found?** Several ways have been tried, and none of them held. Breathing is heard too
  seldom, and whether a person who sits still changes the hum from the mains has not been tested.
- **How can two people be told from one?** Neither better tracking nor more records a second has been enough. The direction somebody walks is a new
  clue, and it has not been tested with two people.

Results that contradict these are as welcome as results that confirm them.

## Ethics and privacy

The method works through interior walls, and nobody notices it. Use it only on your own network and in your own home, and tell the people who
live there. The measurements never leave your network.

## Credits and licence

[mlody1212](https://github.com/mlody1212) wrote the support for the Broadcom chip in `brcmfmac` and the
[OpenWrt port](https://github.com/mlody1212/openwrt-archer-ax6000-11000) that the tests ran on. The ring layout comes from Broadcom's
`bcm_csimon.h` (ISC licence), and no code was copied.

Everything here is under the [ISC licence](LICENSE). No firmware is included.
