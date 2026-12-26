<h1 align="center">Wavefolc</h1>

<h3 align="center">See where people move, with your Wi-Fi router</h3>

<p align="center">The router is the sensor. The devices you already have are the other ends.<br>
Wavefolc is the whole method, from radio waves to people in a live 3D house.</p>

<p align="center"><b>No cameras. No wearables. No extra radios in the rooms.</b></p>

![Animation of a house in 3D. Figures walk from room to room while lines between the router and the devices light up](docs/wavefolc.gif)

<p align="center"><i>Simulated demo. The figures are what the method works out from simulated radio signals and one simulated motion sensor.<br>
The black rings are where the people really are. The one who sits still is not found.</i></p>

## The method

A router already talks to devices all over the home. Somebody who moves changes the radio waves between them, and the router can
measure that. Wavefolc puts the router at the centre and does the rest:

```mermaid
flowchart LR
  T[TV] <--> R((Router))
  S[Speaker] <--> R
  P[Smart plug] <--> R
  R --> M[Motion] --> O[Rooms] --> W[People] --> V[Live 3D view]
```

1. **The router listens.** About ten times a second it measures the radio channel to every device that stays in one place.
2. **Find the motion.** See how much each link varies compared with its own resting level. Remove jumps in the antenna levels, which look
   like motion with nobody there, and sort out links that only measure noise.
3. **Learn the rooms.** Walk around for 25 seconds in each room, twice. A small model learns what movement in each room looks like
   from the router, across all the links together.
4. **Follow the people.** Keep track of one to five people at once. Nobody can walk faster than a person can, so motion that jumps
   between two distant rooms means two people.
5. **Show the house.** Draw them live in a 3D model.

The router does the measuring. A computer on the same network does the calculations and shows the view.
Every step is [written down](docs/method.md) so that others can repeat it.

## What is new

The whole, from one router. The parts have been shown before, in labs, in closed products or with extra boards in the rooms. As far as
is known, no other open project joins them into one method that

- has the router itself as the sensor, and needs only the Wi-Fi devices that are already there
- learns the rooms from a few minutes of walking
- follows several people at once and shows them live in 3D
- tests itself: on a round it has never seen, against shuffled room names, and against each link's own noise

The [report](REPORT.md#is-it-new) shows how the search for earlier work was made. If you know of something, please open an issue.

## Compared with other ways

| | Camera | Motion sensor | Wi-Fi sensing with extra boards | **Wavefolc** |
|---|---|---|---|---|
| New hardware in the rooms | Yes | Yes | Yes | **No** |
| Takes pictures of people | Yes | No | No | **No** |
| Senses through interior walls | No | No | Yes | **Yes** |
| Tells rooms apart | One device per room | One device per room | Yes | **Yes** |
| Finds somebody who sits still | Yes | Seldom | Some do | **Not yet** |

## Try it

The demo needs no router. It starts a simulated house with simulated people:

```
git clone https://github.com/bjursten/wavefolc && cd wavefolc
pip install numpy
python3 live/run.py demo
```

## Results

From tests with a real router:

| | |
|---|---|
| **10 ×** | the resting level when somebody moves near a good link |
| **77 to 89 %** | of the time in the right room, with one person moving. Chance is 11 % |
| **26 of 43** | test positions in the right room with several people moving, helped by ordinary motion sensors. About 19 would be luck |
| **52 % to 0.6 %** | of the time with false motion when it is quiet, before and after the antenna jumps are removed |

The room results come from recordings that the model had never seen. The lower number includes an unreliable link. This is a research
prototype with few tests behind it, and nobody has reproduced the results yet. The [report](REPORT.md) has the details, including what did
not work.

## Which routers

The router's Wi-Fi chip has to give channel measurements (CSI), and the router has to run software that can read them.

| Router chip | Status |
|---|---|
| Broadcom BCM43684, with OpenWrt and Linux's open `brcmfmac` driver | Tested. [Patch](patches/822-wifi-brcmfmac-bca-read-the-csi-monitor-ring.patch) and [guide](docs/csimon.md) are included. The patch is also [in the OpenWrt port](https://github.com/mlody1212/openwrt-archer-ax6000-11000/tree/main/ax6000/optional), as an option |
| Other chips with open CSI tools, such as some from Qualcomm and MediaTek | Should fit, because the method only needs amplitudes. Nobody has tested them with it yet |

No earlier use of the Broadcom chip's own monitor through an open driver has been found, so that part may be useful by itself.

## Contents

| | |
|---|---|
| **[docs/method.md](docs/method.md)** | The method step by step |
| **[live/](live/)** | The whole method as a running program, with the 3D view |
| **[examples/sensing.py](examples/sensing.py)** | Steps 2 to 4 for one person, in one small Python program |
| **[examples/phase.py](examples/phase.py)** | How to use the phase from the Broadcom chip, for those who want to try more than amplitudes |
| **[REPORT.md](REPORT.md)** | Method, results, limitations and references |
| **[docs/csimon.md](docs/csimon.md)** | Reading the Broadcom chip: commands, record format and pitfalls |

## Contribute

- **Try the method somewhere else.** More tests are needed to know how well it works in general.
- **Try another router.** Give `Chain.step()` in [live/run.py](live/run.py) one second of amplitudes at a time.
- **Find the person who sits still.** Several ways have been tried, and none of them held.

Starting the monitor with a full client list can take a radio down. Read the
[pitfalls](docs/csimon.md#limits-and-pitfalls) first.

## Privacy

The method works through walls, and nobody notices it. Use it only on your own network and in your own home, and tell the people who
live there. The measurements never leave your network.

## Credits and licence

Sensing people with Wi-Fi is a research field of its own, and Wavefolc [stands on that work](REPORT.md#2-related-work).
[mlody1212](https://github.com/mlody1212) wrote the support for the Broadcom chip in `brcmfmac` and the
[OpenWrt port](https://github.com/mlody1212/openwrt-archer-ax6000-11000) that the tests ran on. The ring layout comes from Broadcom's
`bcm_csimon.h` (ISC licence), and no code was copied.

Everything here is under the [ISC licence](LICENSE). No firmware is included.
