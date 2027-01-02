# Appendix A: reading csimon through brcmfmac

Everything here was tested on a BCM43684 (rev 3) with firmware 17.10.188.75 in a TP-Link Archer AX6000 v1.

## Patch

`patches/822-…` applies on top of the `brcmfmac` patches in
[mlody1212/openwrt-archer-ax6000-11000](https://github.com/mlody1212/openwrt-archer-ax6000-11000) (checked against `main`
at `b438cdf` and `runner-experimental` at `da05899`). It does not apply to mainline `brcmfmac`, which cannot run this chip.
It has been tested on `58fdb7e`. The port also has it now, as an
[optional patch](https://github.com/mlody1212/openwrt-archer-ax6000-11000/tree/main/ax6000/optional).

It is off by default. With the parameter off, the driver does what it did before.

## Switching it on

`bca_csimon` is read when a radio starts, so set it and restart that radio:

```
echo 1 > /sys/module/brcmfmac/parameters/bca_csimon
```

Unbinding and binding its PCI device restarts the radio. The log then says `CSI monitor on`.

Start the monitor with an empty list, add an associated client (the MAC as 12 hex digits, here every 100 ms) and read whole records:

```
brcm-iovar phy0-ap0 setbuf csimon 0200000000000000000001001400000000000000
brcm-iovar phy0-ap0 setbuf csimon 01000000<MAC>01001400000064000000
dd if=/sys/class/net/phy0-ap0/device/csimon of=/tmp/csi.bin bs=65536
```

The first word is the command: 0 removes a client, 1 adds one, 2 starts and 3 stops the monitor. The last word is the
interval in ms.

## Record format

A record has 2048 bytes.

| Byte | Content |
|---|---|
| 4 | MAC address of the client |
| 10 | BSSID |
| 20 | Time in µs, little-endian uint32. It wraps after 71 minutes, and can step back a few µs when records come out of order |
| 28 | Signal strength at each of the four antennas, in dBm, int8 |
| 68 | 3 or 131 so far. Probably a mode of the receiver |
| 69 | 50 to 99 so far. Probably the gain step of the receiver. It follows the level of the record (correlation 0.94 to 0.98) |
| 96 | I/Q pairs, little-endian int16 |

- Byte 92 tells the bandwidth: 3 is 20 MHz, 15 is 80 MHz and 30 is 160 MHz. That is observed, not a specification, and so are
  bytes 20, 28, 68 and 69. [`examples/gain.py`](../examples/gain.py) uses the last two to keep the gain steps apart from movement.
- The level of the I/Q pairs does not always follow byte 28. On 2.4 GHz the difference moves in fixed steps, see
  [Remove jumps in the antenna levels](method.md#remove-jumps-in-the-antenna-levels).
- The pairs come in rows of four, one for each antenna of the router. That is an interpretation, based on how the phases
  behave within and between the columns.
- There are 56 pairs on a 20 MHz channel (14 frequencies) and 480 at 160 MHz (120 frequencies).
- **The rest of the record is old memory with large random values.** Cut it off, or it drowns the measurement.
- One antenna can be all zeros, for example while the radio uses it for background radar detection.
- The ring holds 32 records. Read it several times a second.
- The ring has one reader. Two programs that read it at the same time share the records between them.

## Using the phase

The method only needs amplitudes. Anybody who wants the phase has to put three things right first.
[`examples/phase.py`](../examples/phase.py) does it.

- **The rows are not evenly spaced.** In tones of 312.5 kHz from the middle of the channel, a 20 MHz record has
  ±4, ±8, ±12, ±16, ±20, ±24 and ±26. At 160 MHz the rows go from -248 to 248, mostly four tones apart, and a few tones are there twice.
  The positions were worked out from how the phase turns when the timing varies. Four recordings gave the same whole numbers. Later recordings
  of other links at 20 and 80 MHz fit them too.
- **Each 20 MHz block has its own sign:** 1, -1, -1, -1, 1, -1, -1, -1, from the lowest frequency.
- **Single antennas jump in time.** From one record to the next an antenna can be early or late compared with the others. At 160 MHz the step
  was 3.125 ns, exactly one sample at 320 million samples per second. At 80 MHz it was mostly 6.25 ns, and at 20 MHz the antennas were 5 to
  15 ns apart or more, in steps that have not been explained. Find the time of each antenna in every record instead of counting on a fixed step.
  One phase for the whole record is then enough.

On one 160 MHz recording somebody who moved changed the corrected channel 9.0 times as much as at rest. With one common correction
for all four antennas it was 1.5 times. Amplitudes alone gave 9.6 times, so the phase does not make motion easier to see.
What it adds is the [direction](method.md#which-way-from-the-phase), the speed, and the [16 paths](method.md#16-paths-instead-of-4).

## Limits and pitfalls

- At most ten clients per radio. The limit is a table in the firmware. The eleventh is refused, and the driver only reports a
  general firmware error. A client that disconnects keeps its place.
- More clients can take turns: remove one and add another while the monitor runs. Each of them is then measured part of the time.
- Only clients associated to this router can be measured. Another router is not one of them. In the tests where
  [routers measured each other](../REPORT.md#two-routers-that-check-each-other) the check had been changed locally in the firmware.
- **Stopping and then starting the monitor with a full client list can take a radio down.** It comes back by itself, but all
  clients have to reconnect. Start with an empty list and add the clients afterwards, or leave the monitor running. The firmware seems
  to look up every client in the list when it starts, without checking that it is still there.
- Restarting one radio can make the clients on the other one reconnect too.
- A debugfs `reset` of the radio crashed the kernel on an older version of the port. That was not caused by the patch. Newer
  versions of the port have fixes for it, which have not been tested here.
- After a client has been away it may have to be added again.
- About 10 records per second and client worked for ten clients at a time, with the other radio measuring too.
- One client has been measured faster, at 10 ms: 90 questions a second, and 99.5 % of them were answered. At that rate the ring is full
  after a third of a second.
- Several clients at the same time have also been measured faster. An interval of 21 ms gave about 45 records per second from each of them, and 9 ms
  gave 94 to 100, except for one client with 86. No records were lost when the ring was read every 8 ms. At 21 ms every 16 ms is enough.
  This was done with firmware where the check of which clients may be measured had been changed locally. The pace should not depend on that, but
  several fast clients have not been tested with the original firmware.
- Faster measuring takes time on the air. See [table 8](../REPORT.md#4-results) in the report.
- Adding a client that is already in the list only changes its interval.
