# Appendix A: reading csimon through brcmfmac

Everything here was tested on a BCM43684 (rev 3) with firmware 17.10.188.75 in a TP-Link Archer AX6000 v1.

## Patch

`patches/822-…` applies on top of the `brcmfmac` patches in
[mlody1212/openwrt-archer-ax6000-11000](https://github.com/mlody1212/openwrt-archer-ax6000-11000) (checked against `main`
at `b438cdf` and `runner-experimental` at `da05899`). It does not apply to mainline `brcmfmac`, which cannot run this chip.
It has been tested on `58fdb7e`.

It is off by default. With the parameter off, the driver does what it did before.

## Switching it on

`bca_csimon` is read when a radio starts, so set it and restart that radio:

```
echo 1 > /sys/module/brcmfmac/parameters/bca_csimon
```

Unbinding and binding its PCI device restarts the radio. The log then says `CSI monitor on`.

Add an associated client (the MAC as 12 hex digits, here every 100 ms), start the monitor and read whole records:

```
brcm-iovar phy0-ap0 setbuf csimon 01000000<MAC>01001400000064000000
brcm-iovar phy0-ap0 setbuf csimon 0200000000000000000001001400000000000000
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
| 96 | I/Q pairs, little-endian int16 |

- Byte 92 tells the bandwidth: 3 is 20 MHz, 15 is 80 MHz and 30 is 160 MHz. That is observed, not a specification.
- The pairs come in rows of four, one for each antenna of the router. That is an interpretation, based on how the phases
  behave within and between the columns.
- There are 56 pairs on a 20 MHz channel (14 frequencies) and 480 at 160 MHz (120 frequencies).
- **The rest of the record is old memory with large random values.** Cut it off, or it drowns the measurement.
- One antenna can be all zeros, for example while the radio uses it for background radar detection.
- The ring holds 32 records. Read it several times a second.

## Limits and pitfalls

- At most ten clients per radio. The eleventh is refused, and the driver only reports a general firmware error. A client that
  disconnects keeps its place.
- Only clients associated to this router can be measured.
- **Stopping and then starting the monitor with a full client list can take a radio down.** It comes back by itself, but all
  clients have to reconnect. Remove the clients first, or leave the monitor running.
- A debugfs `reset` of the radio crashed the kernel on an older version of the port. That was not caused by the patch.
- After a client has been away it may have to be added again.
- About 10 records per second and client worked for ten clients at a time. Faster was not tested.
