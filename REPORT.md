# Wavefolc: what an ordinary Wi-Fi router can sense of the people around it

Technical report, December 2026, revised January 2027. Not peer reviewed.

## Abstract

Somebody who moves changes the radio channel between a Wi-Fi router and the devices around it. This report describes Wavefolc, a whole
method with the router at the centre: from what the router measures to people in the rooms of a house, live and in 3D. The router is the
sensor, and the devices that are already there are the other ends. The method finds the motion on each link, learns what movement in each
room looks like across all links, and follows one to five people over time. It takes plain amplitudes and is not tied to one chip. The report also describes
what else the same measurements hold: the direction and speed of movement, breathing, the hum of the mains and the steps of the receiver.

In tests, a moving person raises the measured variation about ten times on a good link. With one person moving, the right room was named
in 77 % of 5-second windows in a round the model had not seen (chance 11 %), and in 89 % without one unreliable link. Both rounds were made on
the same day. In a smaller test the model was right in 68 % of 3-second windows when it had learned on the same day, 47 % when it had learned
on one other day and 65 % on two others (chance 17 %). With several people moving, and help from ordinary motion sensors, the right room
was found for 26 of 43 test positions. About 19 would be luck. People sitting still could not be told from an empty room. A rhythm like
breathing was heard now and then, too seldom to be of use. When it was quiet the method first showed motion 52 % of the time. The cause was
sudden jumps in the level of single receive antennas, and when they were removed 0.6 % was left. Weak movement was measured much more reliably
with about 50 records per second than with 10. From the phase it was also possible to tell which way somebody walked, in 9 of 9 walks with a known
direction, but that has not made the rooms or the number of people better. Two routers that measured each other agreed on whether an echo came closer in
all of 1708 seconds with clear movement, which gives a measure of the error without anything to compare with. Replies between routers could be split into
16 paths instead of 4, and the split held in both directions on the strong links. The distance and the direction to a person could not be found from them.

The measurements came from the channel monitor in a Broadcom BCM43684 chip, `csimon`, read through Linux's open `brcmfmac` driver with unmodified
firmware, except in the tests of faster measuring, of direction and of routers that measure each other. The only earlier uses of it that have been found go through Broadcom's closed
driver. The evaluation is small, and nobody has reproduced it yet.

## 1. Introduction

A body that moves near the path between two radios changes the channel between them. Much research has used this to detect people, tell
rooms apart or count persons, often in a lab or with hardware placed for the purpose. What has been missing is an open description of
the whole way, from the radio to people in a house, that others can repeat and test.

This report contributes:

1. **The method as a whole** ([docs/method.md](docs/method.md)): motion, rooms, several people and a live 3D view, measured by
   the router itself. It is included as a [running program](live/).
2. **Tests that show when it fails:** on a round the model has not seen, against shuffled room names, and against each link's own noise.
3. **An evaluation on real measurements**, including what did not work (sections 4 and 5).
4. **An open way to read a chip** that has only been found used through closed software before (section 3.2 and
   [appendix A](docs/csimon.md)).
5. **More than rooms:** direction, speed, breathing, the hum of the mains, and [two routers that check each other](#two-routers-that-check-each-other)
   over [16 paths](#sixteen-paths-instead-of-four), each with a small program and its own controls.

### Is it new?

**The method as a whole.** No other open project has been found that joins all of the steps with the router itself as the sensor and only
ordinary devices at the other end.
Section 2 lists the closest ones. That search was less thorough than the one for the chip.

**Reading the chip.** No earlier work that reads `csimon` through an open driver has been found. The search in December 2026 covered
GitHub (code, repositories, issues and commits), GitLab, the OpenWrt thread on open Broadcom drivers, research databases, and the web in
English and Chinese. The timeline points the same way: the open driver learned to run this chip in the OpenWrt port by mlody1212 [7],
whose source was published on 16 December 2026.

**Splitting replies and letting two routers check each other.** A few short searches found nobody who splits ordinary replies by their antenna delays to follow
movement, or who checks such a split from both ends. The idea of using the delays is older (section 2).

Not finding something does not prove that it does not exist. If you know of earlier work, please open an issue, and the report will be
corrected.

The idea of sensing people with ordinary Wi-Fi devices is **not** new, and neither is telling rooms apart or handling several
people. Section 2 lists who did that before.

## 2. Related work

**The same monitor, through closed software.** A thesis at TU Darmstadt, completed in January 2025, reverse engineered
Broadcom's userland, driver and firmware for the CSI monitor [4]. Only its description has been found, not the thesis itself. Two open
projects from 2026 use `csimon` through Broadcom's own driver: one on an ASUS GT-AX11000, with motion and three positions in a
room [5], and one on a Fiberhome HG6371F, with presence for the whole place [6].

**CSI from Broadcom chips with modified firmware.** Nexmon CSI covers several older chips [1]. AX-CSI did it on the BCM43684
in 2021 [2], and BE-CSI on Wi-Fi 7 access points in 2026 [3].

**CSI on OpenWrt with other chips.** There is open work for Qualcomm IPQ8074 [8] and MediaTek MT7986 [9].

**Ordinary devices, rooms and several people.** "Et Tu Alexa?" detected which rooms were occupied from outside the building,
in 11 offices and apartments [10]. A commercial system on millions of routers handles several people by which device is
nearest [11]. CSI-Bench is an open data set from real homes that includes room-level localisation [12]. mesh-radar-wifi [13]
and Wisp [14] show rooms on a floor plan with ESP32 boards.

**The delays between the antennas of a sender.** 802.11 tells a sender with several antennas to send the same signal from each of them with a small shift in
time. A patent with priority from 2016 uses that known delay to find the direction from a sender to a receiver, in order to locate the receiver [19]. Only the
summary has been read. A paper from 2026 treats the shifts as a disturbance that has to be handled when channels are measured [20].

## 3. Method

### 3.1 From radio waves to people

```mermaid
flowchart LR
  A[Stationary<br/>Wi-Fi devices] <-->|radio waves| B((Router))
  B -->|channel<br/>measurements| C[Motion<br/>per link]
  C --> D[Which room]
  D --> E[Who is where]
  E --> F[Live 3D view]
```

*Figure 1. The method, with the router at the centre. Only the router's part depends on the hardware.*

The steps in short. [docs/method.md](docs/method.md) describes them so that they can be repeated with other hardware.

- **Motion:** normalise each record, average neighbouring frequencies, remove jumps in the antenna levels, and take the variation over
  one second.
- **Room:** for each link, how much each group of frequencies varies, for each antenna. Somebody walks around for 25 seconds
  in each room, in two rounds. A linear model learns one round and is tested on the other.
- **Tracking:** a hidden Markov model over which rooms are occupied, by one to five people. Ordinary motion sensors in some
  rooms limit what it may believe.
- **View:** a figure for each person, live in a 3D model of the building. A figure stays for a while where somebody was last seen moving.

### 3.2 The source used in the tests

The method takes amplitudes from any source. In the tests they came from `csimon`, the channel monitor in the firmware of Broadcom's
BCM43684.

`brcmfmac` already gives the firmware some host memory (HME), and region 5 of it is the ring for `csimon`. The firmware offers
the monitor in bit 0 of `dcap2`, and uses the ring only if the host answers with the same bit in `hcap2`. The driver wrote 0
there. [The patch](patches/822-wifi-brcmfmac-bca-read-the-csi-monitor-ring.patch) answers with the bit when the module
parameter `bca_csimon` is set, and lets root read whole records from a sysfs file. The ring layout comes from Broadcom's
published header `bcm_csimon.h` (ISC licence). No code was copied. Commands and record format are in
[appendix A](docs/csimon.md).

### 3.3 Setup

- A router with the BCM43684 chip, firmware 17.10.188.75, about 10 records per second and device. Tables 8 and 9 are the exceptions. They used faster
  measuring, and firmware where the check of which clients may be measured had been changed locally. Table 9 used routers of the same type together. In tables
  11 and 12 routers of the same type measured each other, with the same change. An unchanged chip only measures its own clients. The change is not published.
- Ordinary Wi-Fi devices that stay in one place as the other ends. No Wi-Fi hardware was added for the measurements. One link was
  unreliable, so results are given with and without it.
- Portable devices are kept out of the room model, because they move.

## 4. Results

*Table 1. Motion on one link (160 MHz, one recording of 110 s, first movement and then none).*

| Measure | Still | Moving | Contrast |
|---|---|---|---|
| Amplitude per frequency | 0.048 | 0.24 | 5 |
| Averaged over neighbouring frequencies | 0.012 | 0.12 | 10 |

*Table 2. Which room, one person. Both rounds were made on the same day.*

| Test | Result | Compare with |
|---|---|---|
| Unseen round, "nobody" is one of the classes | 77 % of 5 s windows | Chance 11 %. Shuffled labels 14 % on average, 43 % at most |
| The same, without the unreliable link | 89 % | Shuffled labels 10 % on average, 35 % at most |
| All links, a single number per link | 72 % | |
| Several people moving, a single number per link | About a quarter of the rooms | |

The unreliable link was left out after the first result was known. Removing any other single link changed the result to between 63 and
80 %. The first row was computed by the original program and again by the
separate rewrite in [`examples/sensing.py`](examples/sensing.py), with the same result. The
rounds are not fully independent. The agreement with independent motion sensors varied a lot. Table 7 shows what happens on another day.

*Table 3. Several people, with motion sensors helping the tracker.*

| Test | Result |
|---|---|
| Test positions, not used for training | Right room for 26 of 43, within 3.5 m for 30. About 19 in the right room would be luck |
| False second figure with one person moving | 28 % of the time |

The tracker in [`live/`](live/) has fewer special rules. On the same data it gave 26 of 43, 30, and a false
second figure 40 % of the time.

*Table 4. What did not work.*

| Tried | Outcome |
|---|---|
| People sitting still | Could not be told from an empty room |
| Breathing, in short recordings at 10 records per second | No common peak in the spectrum. Longer recordings are described [below](#breathing) |
| Phase difference between antennas | Contrast 2.6, against 5 for amplitude |
| The whole channel with its phase, each antenna corrected in time ([appendix A](docs/csimon.md#using-the-phase)) | Contrast 9.0, against 9.6 for averaged amplitudes. Same recording as table 1 |
| Where along the path somebody moves, from the phase at 160 MHz | Motion was seen, but not where. A fixed echo that is blocked looks the same |
| The direction to a device, from the phase between antennas | No better than with shuffled positions |
| Giving the tracker the direction somebody walks (table 9) | Slightly better predictions, no better rooms, more figures |
| The distance to a person, from how late the echo is at 80 MHz | The two directions between two routers hardly agreed: 0.21, and at most 0.14 when shifted in time. On other links no better than shifted |
| Smoothing that distance with the speed, as satellite navigation does | 0.14 to 0.25, against up to 0.50 when shifted in time |
| The direction to a person, from the phases of the 16 paths (table 12) | Two links that end in the same router should see the echo in the same direction there. Correlation 0.03 to 0.07, no better than shifted |
| The same walking speed seen by different routers | Rank correlation 0.27 at best, and -0.02 at worst |
| One or two people, from whole echoes added together | 0.68 to 0.70 on artificial pairs, where 0.5 is chance. Just under the limit that was set before |
| Walking speed, from one link measured 46 times a second instead of 10 | Did not follow the motion sensors better than chance. There were few events, so a weak effect could have been missed |
| Small neural network trained on added-up recordings of one person | 74-77 % of the rooms in artificial mixtures of three people, against 33 % before. On real measurements it was worse: 0.63-0.72 against 0.82, where 0.5 is chance |
| Splitting each second into a mixture of known rooms | False second figure 75 % of the time, against 28 % |
| Slow changes over ten seconds instead of fast ones, for naming the room | 49 % of 10 s windows, against 84 % |
| Correlation between neighbouring records [15], for detecting that somebody walks | 0.82 alone and 0.90 combined, against 0.91 for the usual motion value (best link, 0.5 is chance) |
| One or two people moving, from whether all links rise and fall together, at 98 records per second | An artificial second person did not change the measure: 0.36 with, 0.37 without |

*Table 5. How much of the time a link showed only its own noise (5 s windows, coherence below 0.1).*

| Link | Only noise | Median coherence |
|---|---|---|
| The weakest link | 76 % | 0.02 |
| The others | 0 to 41 % | 0.15 to 0.84 |

*Table 6. Motion shown before and after jumps in the antenna levels were removed. Quiet means at least five minutes from any change of a
motion sensor.*

| Measure | Before | After |
|---|---|---|
| Motion shown when it was quiet | 52 % of the time | 0.6 % |
| The same, when the tracker got no help from the sensors | 48 % | 0.9 % |
| Real motion that was shown, no help from the sensors | 91 % | 82 % |
| The right room for it, no help from the sensors | 37 % | 50 % |

The third row looks better before the correction than it was, because motion was shown half of the time anyway. The correction does not
make the method more sensitive. A short passage is often missed, and the sample is small.

The jumps have an exact form. One of the four receive antennas changes its level in a single step, by about a quarter on one link,
and the shape over the frequencies stays the same to within 2 %. A person changes the shape. On one link the jumps came exactly every
fourth second and lasted for about one, and that link alone caused all of the false motion. On the weakest link in table 5 there were
jumps in 97 % of the seconds, so most of what looked like noise there was jumps: without them its motion value fell from 0.038 to 0.009.
Leaving out the link with the regular jumps was no solution. It carried real information too, and the result in table 3 fell
from 26 to 16 of 43.

The correction uses only earlier records, and the room model was not trained again. Tables 1 to 5 were made before it was added.

*Table 7. Which room, one person, learned on the same day or on other days. Share of 3 s windows, chance 17 %.*

| Learned from | Right room |
|---|---|
| One round on the same day | 68 % |
| One round on another day | 47 % |
| Two rounds on two other days | 65 % |
| All three | 75 % |

This is a separate test with fewer rooms and links than table 2, and only rooms that were recorded every time. The model is simpler: the nearest
average pattern. The numbers should therefore be compared with each other and not with table 2. They are means over two test rounds. Single
combinations gave 40 to 58 % for one other day, and 60 and 69 % for two. The day was not the only difference: the person walked around in the test
rounds and in the round from the same day, but stood in one place and waved in the rounds from other days. A part of the drop may come from that.

In two other test rounds other people were in the building too. There, learning from three rounds instead of one hardly helped: 46 % against
44 %, and 44 % against 39 %.

Part of the difference between two days is a shift that is the same in all rooms. When it was removed with the help of the right answers, the result
rose from 43 to 53 % over all pairs of days. None of the ways that were tried to find the shift without the answers worked.

*Table 8. How reliable the motion value is at different rates. The same 1170 seconds and links, thinned out from the fastest rate. Rank
correlation between the motion in two random halves of the links.*

| Records per second and link | All seconds | The calmer half |
|---|---|---|
| 10 | 0.77 | 0.28 |
| 20 | 0.78 | 0.36 |
| 49 | 0.82 | 0.59 |
| 98 | 0.85 | 0.64 |

The motion value is here the power between 1 and 5 Hz in two seconds. At 49 and 98 records per second the noise can be measured separately, above
16 and 30 Hz, and subtracted. That gives a part of the gain: without it the calmer half has 0.52 and 0.60. The price is time on the air. A
20 MHz channel was busy 39 % of the time at 10 records per second, 48 % at 45 and 64 % at 100. That includes all other traffic, and it depends on how
many devices are measured.

**More records have not been shown to name the room better.** When noise was added to recordings at 10 per second, four times the noise made no
difference, and sixteen times lowered the share of right places from 83 to 75 %. That test learned and tested within the same round. It suggests
that noise is not what limits the room model.

*Table 9. Which way somebody walks, from the phase, at about 45 records per second. Only the places of the routers and devices were used, and nothing was
learned. The main tests were written down before they were run. Stricter controls and the rows about moves in the tracker were added afterwards.*

| Test | Right | By luck |
|---|---|---|
| Walks with a known direction, all links | 9 of 9 | Half |
| The same with fewer links, the worst case | 7 of 9 | Half |
| Opposite walks gave opposite signs | 15 of 16 pairs | Half. Less than 1 % of shuffled directions did as well |
| All moves between rooms that the tracker showed | 73 % of 93 | 50 % |
| The same, the half with the clearest direction | 85 % | 50 % |
| The two halves of the antennas agree when something moves | 82 and 94 % in two recordings | 50 % |

The walks were few, between the same few places, and mostly with one person walking at a time. The tracker is a weak witness, because it builds
on the amplitudes of the same links. In an earlier test on other recordings the direction was no better than luck. The numbers were computed with
the two outermost tones of the 20 MHz records placed 0.6 MHz too far out. A later check showed no clear difference.

**The direction did not make the tracker better.** A model that follows place and direction second by second was given the direction. It
predicted what the links would show 2, 4 and 6 seconds later slightly better (0.05 to 0.08 bits per second more, on top of 1.1 to 2.0), and
worse when the direction was reversed. But the right room was the most likely one within 3 seconds in 13 of 16 cases, against 16 of 16 without
that model, and more figures were shown. The model assumed one person, which may be the reason.

### Two routers that check each other

When two routers measure each other, the radio takes the same path in both directions. The receivers, their noise, their gain and their clocks are separate. If
both see the same change, it happened on the path and not in one of them. An error in the clocks would even give opposite signs. That makes it possible to
measure the error without cameras, motion sensors or anybody who tells what was right.

*Table 11. What the two directions agree on, at about 45 records per second. Only seconds with clear movement: the strongest 30 % in both directions, and a clear
direction in both. The last row uses all seconds. The limits for the first, third and fourth row were written down before they were calculated.*

| Question | Result | Compare with |
|---|---|---|
| Does the detour get shorter or longer? 80 MHz, 5 GHz | The same answer in all of 1708 seconds | About 50 % when shifted in time. 84 % between different links |
| The same at 20 MHz, 2.4 GHz | 98 % of 417 seconds | |
| How fast, in m/s: correlation | 0.99 on the best links, 0.79 on the weakest, where the limit was 0.9 | |
| How fast: difference between the two (median) | 0.016 to 0.027 m/s. 0.06 m/s at 2.4 GHz | |
| Do they also agree in the calmest tenth of the time? | Correlation 0.27 to 0.59 | At most 0.17 when shifted in time |

- **Different links agree as well, but less.** Two links that do not share a path gave the same sign in 84 % of the seconds, because both see the same person. The last
  16 % is what sharing the path adds.
- **This is agreement, not truth.** It shows how alike two measurements are. The speed is how fast the detour changes, not how fast somebody walks.
  In a simulation it came out at about two thirds of the true value, because an echo that looks like the still one is partly taken away with it.
- **It can be a motion detector that needs no training.** Movement is when both directions have agreed for the last five seconds. The limit is set by the
  same calculation with one of them shifted in time. It reacted nearly every time a motion sensor did, in one
  short test. False alarms in a still building have not been measured, so it is not known how good it is.
- **A slow rhythm was sometimes heard in both directions** when it was calm, 5 to 9 times a minute and broad. That is not breathing.
- **Following a person with only the links between routers did not hold.** It beat its limit, but worked just as well with the speed reversed, and the best fixed point did
  better. A shift in time is therefore not enough as a control. What is claimed to help has to be reversed too.

[`examples/paths.py`](examples/paths.py) is a separate rewrite. On a part of another recording it gave the same sign in all of 187 clear seconds (51 % when shifted in
time), and a median difference of 0.041 m/s.

### Sixteen paths instead of four

A router sends an ordinary reply from all four antennas, and 802.11 shifts them by 0, 50, 100 and 150 ns so that they do not cancel each other. Every echo therefore
comes four times, 50 ns apart. In a building most echoes come within less than 50 ns, so at 80 MHz the copies can be told apart. Each of the four receiving
antennas then has one channel for each of the four sending antennas.

The check needs nothing to compare with. The path from antenna *i* to antenna *j* is the same as the path from *j* to *i* the other way. So if the split is real, the
echo has to be spread over the 16 paths in the same way in both directions, second by second, with the indices swapped.

*Table 12. Rank correlation between the two directions, for how a moving echo is spread over the 16 paths.*

| Link | The same path | Other paths | Shifted in time, at most |
|---|---|---|---|
| Strong links | 0.28 to 0.37 | 0.07 | 0.08 |
| The weakest link | 0.08 | 0.03 | 0.09 |

- **The order is reversed.** The first try failed, because the first copy was taken to be from the first antenna. The shifts in 802.11 are negative, so the
  first copy comes from the last antenna. That was written down as a prediction, and the reversed order was then the best of all 24 on every link and in both
  halves of the time.
- **The phases are real as well.** How the phase lies between the antennas agreed in the two directions: 0.18 to 0.48 on the strong links, against at most 0.07 to 0.13
  when shifted in time. The weakest link gave nothing.
- **It varies.** In other parts of the recordings the strongest link gave between 0.16 and 0.37, always well above the other paths.

**An echo sounder it is not.** An artificial echo that was added to real measurements was found within 0.1 ns. But a person gives many echoes at once, and one step at
80 MHz is 3.75 m of path. The distance to a person could not be read (table 4). Nor could the direction: in half of the seconds the strongest direction
held no more than 50 to 71 % of the echo. A single direction would have given nearly all of it.

What is left is four times as many numbers that are known to be real. Whether they make the rooms better has not been tested.

### Breathing

The first try used short recordings and found nothing (table 4). It takes about three minutes of data, and a comparison with the same link when
nobody is in the building. With that, two links to the same router now and then showed the same slow rhythm.

- Both links were clear in 14 % of the windows. They then agreed within one breath a minute in 86 %, against 33 to 47 % when one of them was shifted
  in time. The windows overlap, so there are fewer independent ones than that suggests.
- With nobody in the building it was not seen in any of 53 windows.
- Nobody counted the breaths, so it has not been proved that it was breathing.
- Several devices have an electronic rhythm of their own in the same range. Two different devices therefore have to agree.
- With that rule the program was sure in only 2 % of the minutes in the latest run, with people in the building. It cannot tell who it is or in which
  room, so it is not used for the figures. The calculation is in [`examples/breathing.py`](examples/breathing.py).

The calculation was also tested against a known rate, in public recordings of a breathing manikin between two other routers [16].
[`examples/breathing_test.py`](examples/breathing_test.py) repeats that test.

*Table 10. Breathing of the manikin, one minute of data, 12 to 28 breaths a minute. Right means within one breath. Guessing gives about 2 of 17.*

| Transmitter weakened by | Phase between antennas | Amplitudes alone |
|---|---|---|
| 0 dB | 17 of 17 | 9 of 17 |
| 10 dB | 16 of 17 | 3 of 17 |
| 20 dB | 6 of 17 | 2 of 17 |
| 30 dB | 4 of 17 | 0 of 17 |

With the Broadcom chip it was the other way round. An artificial rhythm added to real measurements was found in 44 % of the windows from the
amplitudes and in 18 % from the ratio between antennas, and a stronger one in 78 and 44 %. Which of them is best depends on the receiver. There is no
recording without breathing in the public data, so table 10 says nothing about false alarms.

### Hum from the mains

The ratio between the receive antennas changes at 50 and 100 Hz, in step with the mains. Tones that fast can be seen although there are only about 45
records per second, because the records are unevenly spaced and each one has its time in microseconds.

- The frequency of the mains wanders a little all the time. Many links to different devices showed the same wander, but not all. 50 and 100 Hz
  gave the same curve separately (correlation 0.92), and two made-up frequencies gave nothing.
- The curve followed the grid frequency published by a grid operator, with correlation 0.90 at a delay of 55 s. The delay was chosen on that
  recording. With the delay locked, later recordings gave 0.81 to 0.90. At delays more than two minutes off the highest was 0.62.
- The cause is not known. Rectifiers in power supplies are a likely one. Fluorescent lamps are known to change the channel at twice the mains
  frequency, and simulations of Wi-Fi channels can include that [17]. Switching lights off changed nothing in the few cases checked.
- **It does not help to find people so far.** Taking the hum away lowered the resting level by 0.4 %, and movement was seen just as well with it.
  Whether somebody who sits still changes it has not been tested.

[`examples/hum.py`](examples/hum.py) finds the curve. One link is often too weak. With many links for each of them, two routers gave curves with correlation 0.75.

A short search found no earlier report of the wander of the mains being read from Wi-Fi channel measurements.

### The receiver's own steps

The gain of the receiver goes up and down in steps many times a second, and every step colours the antennas and the frequencies a little differently. That looks
like weak movement. Two bytes in the header of each record seem to tell which step was used. When the colour of each step was learned and taken away, the resting
level fell by 44 % on average. Links that were calm already gained nothing, and strong movement was seen just as well without it. In a first version the fall was about a
third, and with the steps shuffled 0.1 %. [`examples/gain.py`](examples/gain.py) does this, and [docs/method.md](docs/method.md#remove-jumps-in-the-antenna-levels) has the
details. Whether the rooms get better has not been tested.

## 5. Discussion

- **A link senses a zone, not a room.** It also reacts through interior walls. "The room where the device stands" is the wrong
  way to read it.
- **Several people are hard for a simple reason.** In most of the misses the right room was not the best guess in any single
  second. The strongest mover hides the others. Better tracking cannot repair that.
- **Artificial mixtures are not a test.** Two methods looked good on them and failed on real measurements. Compare with a control
  that only measures how much movement there is in the whole building.
- **One unreliable link can spoil the rest.** It cost more than ten percentage points.
- **Check that each link measures something.** The usual motion value cannot tell movement from noise or from jumps in the receiver. One
  link in the room model hardly reacted to movement, and that was not noticed until each record was compared with the next.
  [docs/method.md](docs/method.md) has the check.
- **Test with nobody moving.** False motion like that in table 6 does not show in a test where people walk about.
- **Electronics can look like breathing.** The jumps on one link had a rhythm of exactly 0.2500 Hz, close to a person's breathing at
  rest. The peak was as narrow as a 15-minute window allows. Breathing drifts.
- **Learn on several days.** The pattern of a room is partly the same from day to day, and partly not. In table 7 a second day made up for most
  of the loss.
- **Let the path be its own witness.** Most controls here needed a motion sensor, an empty building or a shift in time. Two routers in both directions need none of
  them, and they tell noise from movement second by second.
- **Unknown rooms are a trap.** A room that has not been learned is shown as another room, often with high confidence.

## 6. Limitations

- The tests are few and made with one type of router, so the numbers may be quite different elsewhere.
- Table 2 was learned and tested on the same day. Table 7 shows that another day is harder, but that test is small.
- In table 8 nobody knows how much movement there really was. Agreement between the links shows less noise, not a right answer.
- Some thresholds were chosen on the same data as they were tested on.
- In table 3 the motion sensors help the tracker, so the numbers do not describe Wi-Fi alone.
- Table 9 has nine walks with a known direction. It has not been tested with several people walking at the same time.
- Tables 11 and 12 come from short recordings close to each other in time, and the row for 2.4 GHz from a single link. The firmware had been changed so that routers could be measured.
- The breathing heard with the Broadcom chip has no counted breaths to compare with. Table 10 is a manikin and other routers.
- The hum has been compared with the grid in a few recordings only, close to each other in time.
- In table 6 motion sensors decide what is quiet, and they can miss somebody. The limits were set on the same data. The correction was only
  tested on 20 MHz links. The jumps probably come from the gain of the receiver, and two bytes in the record seem to tell which gain was used
  ([docs/method.md](docs/method.md#remove-jumps-in-the-antenna-levels)). That is a conclusion from the records, and the code that sets the gain
  has not been read.
- **The monitor can take a radio down.** Stopping and starting it with a full client list can do that. See the pitfalls in [appendix
  A](docs/csimon.md).
- Tested on one firmware version only.

## 7. Privacy

The method can show that somebody is home and roughly where, through walls and without them noticing. Use it only on your own
network and in your own home, and tell the people who live there. Recordings of this kind show when people are
present, so none are published. They can also carry the breathing of somebody who lies still, and the hum of the mains. In sound recordings the wander
of the mains is used to find out when they were made [18], and the same may be possible here.

## 8. Conclusion

A Wi-Fi router and ordinary devices were enough to go the whole way from radio waves to people in a 3D house. In the tests the method saw
motion and named the room of a single person most of the time, when it had learned the rooms on the same day or on several other days. For several
people it is a hint, not a sensor to rely on, and somebody who sits still is not found. The phase adds the direction and the speed, and two routers can check each
other without anything else to compare with. Breathing and the hum of the mains can be heard, but they are of no use for finding people yet. The next thing to
learn is how well it works in other buildings and with other chips.

## Availability

This repository has the method, the [running program](live/) with a tracker for several people and a 3D view of an invented house, a
[small program for each of the other parts](examples/), and the driver patch. The recordings are not included. Everything here is under the [ISC licence](LICENSE), like
`brcmfmac`. No firmware is included.

## Acknowledgements

[mlody1212](https://github.com/mlody1212) wrote the support for this chip in `brcmfmac` and the OpenWrt port. Without it there
would be nothing to patch.

## References

1. Nexmon CSI. <https://github.com/seemoo-lab/nexmon_csi>
2. AX-CSI: Enabling CSI Extraction on Commercial 802.11ax Wi-Fi Platforms. WiNTECH 2021.
   <https://dl.acm.org/doi/10.1145/3477086.3480833>
3. BE-CSI: Unlocking 320 MHz CSI on Commodity Wi-Fi 7 Devices. 2026. <https://doi.org/10.1145/3831662.3844167>
4. Reversing Broadcom's WiFi CSI Monitor. Thesis, SEEMOO, TU Darmstadt, 2025.
   <https://www.seemoo.tu-darmstadt.de/theses/reversing-broadcoms-wifi-csi-monitor/>
5. RPi-Asus-RuView. 2026. <https://github.com/Kolya080808/RPi-Asus-RuView>
6. libre-hg6371f-ap. 2026. <https://github.com/gsh20040816/libre-hg6371f-ap>
7. OpenWrt for Archer AX6000 v1 and AX11000 v1. 2026. <https://github.com/mlody1212/openwrt-archer-ax6000-11000>
8. ath11k-cfr-ipq8074. 2026. <https://github.com/kk1987/ath11k-cfr-ipq8074>
9. Router CSI Toolkit. 2026. <https://github.com/jjjwu/router-csi-toolkit>
10. Et Tu Alexa? When Commodity WiFi Devices Turn into Adversarial Motion Sensors. NDSS 2020.
    <https://www.ndss-symposium.org/ndss-paper/et-tu-alexa-when-commodity-wifi-devices-turn-into-adversarial-motion-sensors/>
11. Scaling WiFi Sensing for Ubiquitous Home Monitoring. 2025. <https://arxiv.org/abs/2506.04322>
12. CSI-Bench: A Large-Scale In-the-Wild Dataset for Multi-task WiFi Sensing. 2025. <https://arxiv.org/abs/2505.21866>
13. mesh-radar-wifi. 2026. <https://github.com/deddroid/mesh-radar-wifi>
14. Wisp. 2026. <https://github.com/albert-canfield/wisp>
15. WiDetect: Robust Motion Detection with a Statistical Electromagnetic Model. IMWUT 2019.
    <https://doi.org/10.1145/3351280>
16. BreatheSmart: recordings of a breathing manikin between two Wi-Fi routers. NIST. <https://doi.org/10.18434/mds2-2963>.
    Described in IEEE Access 2022, <https://doi.org/10.1109/ACCESS.2022.3230003>
17. Delay Profile and Fluorescent Lighting Effects. MathWorks, WLAN Toolbox.
    <https://www.mathworks.com/help/wlan/ug/delay-profile-and-fluorescent-lighting-effects.html>
18. Using the ENF Criterion for Determining the Time of Recording of Short Digital Audio Recordings. IWCF 2009.
    <https://doi.org/10.1007/978-3-642-03521-0_11>
19. Identifying angle of departure of multi-antenna transmitters. US patent 9814051, 2017. <https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/9814051>
20. Same Signal, Different Story: Demystifying Receiver Effects in Wi-Fi Channel State Information. 2026. <https://arxiv.org/abs/2605.26836>
