# The method, for any hardware

This describes how to go from Wi-Fi channel measurements to "somebody is moving in that room", and then what else the same measurements can be used
for. Only the reading is tied to Broadcom. Steps 1 to 7 work on any source that gives amplitudes per frequency, for several links, about ten times a second or
more. [`examples/sensing.py`](../examples/sensing.py) contains steps 2 to 6 in less than 200 lines of Python. [The other
parts](#more-than-rooms) need the phase, more records or a second router.

It has only been run on one Broadcom chip. It should work with other hardware too, but nobody has tested that yet.

## What you need

- **A source of CSI.** For example `csimon` ([appendix A](csimon.md)), nexmon_csi, an ESP32, or an OpenWrt router with a
  MediaTek or Qualcomm chip and a CSI patch.
- **Fixed links.** Each link is one device that stays in one place and has power all the time. The more of them, and the more
  spread out, the better. A device does not have to be in use, because some keep answering in standby.
- **A computer that is always on.** The model is small and uses 2-3 % of one core. A version with more rules also kept up on the router
  itself, fed with saved measurements: 6-8 % of one of its four cores and up to 39 MB of memory. It has not been run live there.

Leave out everything that moves or belongs to a person, such as phones, watches and laptops. One
unreliable link can cost more than ten percentage points.

## Step 1: collect

Take about ten measurements per second and link. Store amplitudes as `[record, frequency, antenna]`. Never mix bandwidths: a
device that changes from 80 to 160 MHz is a new link.

**Is it worth measuring more often?** For weak movement, yes. In tests the links agreed much better about weak movement at 49 records per second
than at 10, and 98 gave only a little more ([table 8](../REPORT.md#4-results)). It has not been shown to name the room better or to
tell two people from one, and it takes time on the air from everything else on the channel.

To use it, take the power of the movement between 1 and 5 Hz over two seconds, and subtract the power above 16 Hz, which is noise. Space the records
by the time in each record, because they do not come evenly. This is not in the programs here, which expect about ten records per second. Thin
out faster measurements before you give them to the programs.

## Step 2: motion on one link

For each second:

1. Average the amplitude over neighbouring frequencies, separately for each antenna. Use 15 neighbours when there are 60
   frequencies or more, otherwise 3, with half a window between the starts.
2. Divide each record by its own mean. That removes changes in signal strength.
3. For each value, take the standard deviation over the ten records divided by the mean.
4. The median of those is one number for motion.

Between 1 and 2, remove the jumps described below.

Learn the resting level of each link by itself, for example the lowest tenth over a few hours. Compare with that and never
with a fixed number.

### Remove jumps in the antenna levels

On some links one receive antenna changes its level in a single step, back and forth, with nobody there. Step 2 takes that for motion.
In the tests it gave false motion 52 % of the time when it was quiet, and 0.6 % when the jumps were removed.

A person changes the shape over the frequencies. A jump only moves a whole antenna up or down. For each record:

1. Take the resting shape: the median of the last 200 records, about 20 seconds, for each value.
2. Divide the record by it. The median over the frequencies is the level of each antenna.
3. It is a jump if the level of any antenna is more than 6 % away from the mean of the antennas, and the values are still within 2 %
   of the resting shape when the levels have been divided out (median).
4. If it is a jump, divide each antenna by its level. Otherwise leave the record alone.

`Steady` in [`examples/sensing.py`](../examples/sensing.py) does this. The limits were tested on 20 MHz links with four antennas.

**Where the jumps come from.** The numbers point to the gain of the receiver, not to the room. Take the level of one antenna in the
record in dB, and subtract the signal strength of that antenna (byte 28 in the [record](csimon.md#record-format)). On 2.4 GHz the
difference stays at fixed values, mostly 2.5 to 3 dB apart, and the same values come back for different clients. In a jump the level
moves from one of these values to another while byte 28 stays the same. One 80 MHz link on 5 GHz showed no such steps in a long
recording. This was found by comparing records. The code that sets the gain has not been read.

**The record tells which gain was used.** Two bytes in the header of a record, 68 and 69, seem to be a mode and a gain step ([record
format](csimon.md#record-format)). They changed in 20 to 40 % of the records, and every step colours the antennas and the frequencies a little
differently. Step 2 takes that for motion as well. Learn how the records with each step differ from the mean of their second, over the last
minute, and subtract it. When it was quiet that lowered the motion value by 44 % on average. In a first version it was about a third, and the
same calculation with the steps shuffled gave 0.1 %. Links that were calm already gained nothing. Strong movement was seen just as well without
it, so the gain is in the weak links. [`examples/gain.py`](../examples/gain.py) does it. Whether the rooms get
better has not been tested, and it is not in the live program.

The difference can also be used to remove the jumps. In two recordings of 90 s that was about as good as the four steps above, not
better.

### Which way, from the phase

Step 2 says that somebody moves, not which way. The phase can tell whether the detour over the person gets shorter or longer, which means
towards the link or away from it. It takes a source with phase, and about 30 records per second or more.

1. Find the start time of each antenna and one phase for the whole record, against what stands still, and take them away.
2. Subtract the still part. What is left is the echo from what moves.
3. Compare how much of it turns forwards and backwards, between 2 and 20 Hz. Subtract the level above 20 Hz, which is noise.
4. The difference divided by the sum is the direction, from -1 to 1. Centre it on the median of the link.

To get a direction in the building, compare all links with what each of them should show. Somebody at a place who takes one step makes the detour
of each link shorter or longer by an amount that follows from where the router and the device stand. Nothing has to be learned for that.

[`examples/direction.py`](../examples/direction.py) does steps 1 to 4. In tests the direction was right, but it did not make the tracker
better ([table 9](../REPORT.md#4-results)).

## Check each link before you go on

A link can look busy and still measure nothing. The number from step 2 cannot tell movement from noise. Four checks help:

- **Fixed states.** Some devices switch between two to four fixed shapes from one answer to the next, also when nothing moves. Mixed
  together they can hide motion or look like it. Learn the shapes from another period, compare each record with the nearest one, and
  treat each state as its own path. In one 90 s recording this raised the difference between quiet and lively seconds from 1 to 16 dB.
  Whether it finds people better has not been shown. One 80 MHz link went back and forth between two shapes about once a second. It looked
  restless in 41 % of the seconds, and in 5 to 6 % when the shapes were kept apart.
- **Coherence.** Movement is still there in the next record, a tenth of a second later. Noise is not. Take the correlation between
  each record and the next over five seconds. White noise gives 0.00, and below 0.1 the link counts as noise.
  `sensing.py links <file>` prints it, and how often the antenna levels jump.
- **Walk.** Walk around where the device stands. If the number does not move, the link is no use, however lively it looks.
- **Quiet.** Record while nobody moves. Whatever the method shows then is false.

What this showed in the tests:

- **A link can be almost dead.** One hardly changed when somebody walked past. It looked like plain noise, but most of it was antenna
  jumps, in 97 % of the seconds.
- **Electronics can look like breathing.** In one case the antenna jumps came at exactly 0.2500 Hz. A person drifts. Something that repeats
  exactly every four seconds is electronics. Other devices had a rhythm of their own at 15, 20 or 28 a minute.
- **Breathing takes patience.** Use three minutes of data, compare with the same link when nobody is in the building, and require that two different
  devices agree. Even then it was heard too seldom to show somebody who sits still ([the report](../REPORT.md#breathing)).
- **The mains is in the measurements.** The ratio between antennas can change at 50 and 100 Hz. It is there whether anybody moves or not, and taking
  it away made almost no difference ([the report](../REPORT.md#hum-from-the-mains)).
- **Do not throw away a link because it jumps.** The one with the regular jumps also carried real information. Without it the rooms
  got clearly worse.
- **High coherence does not prove that somebody is there.** A link can be high all the time. Compare a link with itself
  over time, not with other links.

Coherence is a check, not a better sensor. It did not find walking people better than step 2: 0.82 alone and 0.90
together with step 2, against 0.91 for step 2 alone (best link, 0.5 is chance).

The idea of using the correlation between neighbouring records comes from
[WiDetect](https://doi.org/10.1145/3351280), and the idea of comparing with the receiver's own noise from
[wifisense-pi](https://github.com/The-Masked-Bear/wifisense-pi). No code was copied.

## Step 3: a fingerprint per second

Keep all the values from step 2.3 instead of only the median, take `log(1000 · value + 3)`, and put the links after each other
in one long row. A link that is silent is given its average.

## Step 4: learn the rooms

1. Walk around in one room for 25 seconds while you record. Do the same in every room, and once with nobody moving.
2. **Do the whole round at least twice, on different days.** Take the second round in the opposite order. The pattern of a room is not quite the
   same from day to day. In one test a model that had learned on one other day was right 47 % of the time, and one that had learned on
   two other days 65 % ([table 7](../REPORT.md#4-results)).
3. Everybody else should sit still, or preferably be somewhere else.
4. Train a linear discriminant with a shrunk covariance. There are few recordings and many values, so a bigger model learns the
   recording and not the room.
5. Include every room. A room that is left out is shown as another one, often with high confidence.

## Step 5: test it honestly

- **Learn from one round and test on the other, preferably from another day.** Seconds from the same recording are almost copies of each
  other. Mixing them between training and test gives a very good number that means nothing.
- **Shuffle the room names and run the test again.** That is what the method gives when there is nothing to learn.
- **Test on another day, with other people moving.** Expect a much lower number.
- **Use an independent witness.** A cheap motion sensor in one room is enough. Compare with random times, not only with chance.
- Merge rooms that cannot be told apart, and say so.

## Step 6: follow over time

Single seconds jump. A hidden Markov model calms them with three rules:

- Somebody who moves can go to another room, stop, or go on.
- Somebody who is still stays where they are, and looks like "nobody moving".
- Only somebody who moves can change room.

This also gives a place for a person who sits down: where they were last seen moving. That is an assumption, not a measurement.
Let it fade.

## Step 7: several people

This is the weak part. The rules, in code in [`live/tracker.py`](../live/tracker.py):

- The state is who is where, for one to five people at once: each one moves or is still in a room. Only the 120 most likely
  states are kept each second.
- A second with several people moving is scored as the average of how well it fits each of their rooms.
- Nobody can walk further in a second than a person can. If the motion jumps between two rooms far apart, there are two people.
- Two people in the same room count as one.
- A room that is the best guess again and again, although nobody is shown there, gets one more person.
- A figure stays where somebody was last seen: three minutes in a room people walk through, an hour where they sit down.
- Ordinary motion sensors help a lot where they exist. A sensor that switches on puts somebody there, and a silent one empties
  the room.

Four things to know before you try to improve it:

- **The strongest mover drowns the others.** Often the second person is not visible in any single second.
- **Measuring more often is not enough.** At 98 records per second, an artificial second person still could not be seen.
- **Do not trust artificial mixtures** of recordings with one person each. Methods that won there lost on real measurements.
- **Compare with the total motion in the building.** A method can look good just because it reacts when anything happens.

## More than rooms

Each of these is a program of its own. None of them has made the rooms better so far.

### How fast, and two routers that check each other

The [direction](#which-way-from-the-phase) tells whether the detour over a person gets shorter or longer. The mean frequency of the moving echo, with its sign,
times the wavelength tells how fast: 1 Hz is 5.8 cm/s at 5.2 GHz. It is a lower limit. An echo that looks like the still one is partly taken away together with it,
and in a simulation about two thirds of the speed was left.

To know how good it is, let two routers measure each other at the same time:

1. Measure both directions, at least 30 records per second.
2. Put the two clocks together from *when* there is movement. That says nothing about the direction, so the test stays fair.
3. Compare the sign and the speed second by second, where both see clear movement.
4. Do the same with one of them shifted in time. That is what luck gives.

The path is the same, but the receivers, noise and clocks are not. What they agree on happened in the room. A wrong clock would give opposite signs.

### 16 paths instead of 4

This needs a sender with four antennas and a channel of 80 MHz. 802.11 shifts the same signal by 0, -50, -100 and -150 ns on the four antennas, so every echo
arrives four times. Describe what each receive antenna hears as a sum of 16 pieces, four delays for each send antenna, and solve for them with least squares. The
first copy comes from the **last** antenna.

Before the seconds can be compared, each of them has to be laid on the same still echo, in time and phase for each antenna. Otherwise the delays move from second
to second. Check the split with the other direction: path *i* to *j* has to change like *j* to *i*.

Do not read a distance from the delays. One step is 3.75 m of path, and a person gives many echoes at once. [`examples/paths.py`](../examples/paths.py) does
all of this.

### Breathing

1. Take three minutes of records, evenly spaced.
2. Take the receiver's own gain away. Divide the amplitudes by the mean of their antenna, or use the angle between two antennas. Which one is best depends on the
   receiver.
3. Take the spectrum from 12 to 28 breaths a minute on a log scale, and subtract its own smooth slope. Breathing is a narrow peak above it.
4. Compare with the same link when nobody is there.
5. Follow the rate from minute to minute. It may glide, not jump.
6. Believe it only when links to two different devices give the same rate.

[`examples/breathing.py`](../examples/breathing.py) does this. It is not a medical device.

### Hum from the mains

Take the levels of the antennas against each other, remove what changes slowly, and look for the strongest frequency close to 50 and 100 Hz (or 60 and 120) in
every minute. Use the time in each record. Evenly spaced records could not tell tones that fast apart. Add up several links of the same radio, and follow the
curve that does not jump. [`examples/hum.py`](../examples/hum.py) does this.

## Checklist for another place

1. Do at least five links stay connected to the same router for a whole day?
2. Is the motion number clearly higher when somebody walks past than when nobody moves?
3. Is the coherence well above 0.1 when somebody walks past?
4. Does the unseen round beat the shuffled names by a wide margin?
5. Does it still work the next day?

If the answer to 2 or 3 is no, move or add devices. No model will repair it.
