# asus-numberpad

A small, readable user-space driver that makes the **NumberPad** on the
touchpad of an ASUS Zenbook **UX425QA / UM425QA** work on Linux: the
light-up number keypad printed on the touchpad.

- **Hold the NumberPad icon** (top-right corner of the touchpad) for about a
  second to switch NumberPad on or off.
- While it's on, **tapping** a printed key types it (keypad keys, so they
  work on any keyboard layout), and the keypad lights up.
- **Tap the calculator icon** (top-left corner) while it's on to switch the
  light between full and half brightness.
- **Slide from the calculator icon** into the touchpad (about 1.5 cm, any
  direction) to open the calculator. This sends the standard Calculator key, which GNOME
  opens its Calculator app for. It works whether NumberPad is on or off.
- **Moving a finger, two-finger scrolling and clicking still work** while it's
  on. Only stationary taps become keys.

Tested on Ubuntu 26.04 (kernel 7.0, GNOME on Wayland) with touchpad
`ASUE140A:00 04F3:3134`. Other ASUS models need a different layout and
touchpad name (see `numberpad/layout.py` and `numberpad/device.py`).

## Install

```bash
./install-system.sh   # once; uses sudo: python3-evdev + udev rule
./install.sh          # no sudo: installs and starts the systemd user service
```

`install-system.sh` prints every command before it runs it. After it has run,
your desktop session gets access to the three devices listed under
[Permissions](#permissions). `install.sh` points the service at *this folder*:
if you move the folder, run `./install.sh` again.

To try it by hand without the service:

```bash
python3 -m numberpad --debug
```

Logs from the service:

```bash
journalctl --user -u asus-numberpad -f
```

## Uninstall

```bash
./uninstall.sh          # stops and removes the user service
./uninstall-system.sh   # uses sudo: removes the udev rule
```

`python3-evdev` stays installed; remove it with `sudo apt-get remove python3-evdev`
if nothing else needs it.

## How it works

```
touchpad ──evdev──▶ driver.py ──▶ gestures.py decides each touch:
 (event5)                          tap            → keypad.write(KP_7) ──▶ "asus-numberpad keypad"  (uinput)
                                   move/scroll    → replay frames      ──▶ "asus-numberpad touchpad" (uinput)
                                   hold on icon   → toggle; light via hidraw0
```

| File | What it does |
|---|---|
| `numberpad/device.py` | Finds the touchpad by name in `/proc/bus/input/devices`. |
| `numberpad/layout.py` | The printed key grid and `key_at(x, y)`: plain arithmetic. |
| `numberpad/gestures.py` | The state machine that tells a tap from a swipe from a long-press. No I/O. |
| `numberpad/keys.py` | Key names → Linux key codes. |
| `numberpad/backlight.py` | Sends the light on/off command. |
| `numberpad/driver.py` | The event loop that ties them together. |

**Reading the touchpad.** The kernel exposes the touchpad as an *evdev* device
(`/dev/input/event5`). It reports changes (`ABS_X`, `BTN_TOUCH`, …) in
*frames* that end with `SYN_REPORT`. `driver.py` turns each frame into a small
`Frame` (position, finger count, clicked?) for `gestures.py`.

**Typing.** `/dev/uinput` lets a program create a virtual input device. We
create a tiny keyboard that has only the keypad keys and NumLock. Keypad keys
type digits only while NumLock is on; with it off they act as Home, Up,
PgUp and so on. The desktop switches the NumLock LED on every keyboard, our
virtual one included, and the kernel shows each LED in `/sys/class/leds`,
which anyone may read. So the driver checks its own keypad's NumLock LED
there, switches NumLock on when NumberPad turns on, and switches it back off
afterwards if it was off before. It never needs to read a real keyboard.

**Keeping the cursor.** While NumberPad is on, the driver *grabs* the touchpad:
the desktop stops seeing it. Each touch is held back until we know what it
is. If it lifts without moving, it's a key. If it moves, a second finger lands,
or the pad is clicked, the held frames are replayed, followed by the rest of
the touch, to a virtual copy of the touchpad. The desktop treats that copy like
the real one. Grab and release happen only between touches, so the desktop
never sees a finger land without also seeing it lift. Pass `--no-passthrough`
to switch this off.

**The light.** ASUS doesn't document it. The touchpad accepts a HID *feature
report* `0d 14 03 <value> ad`: value `60` then `01` turns the light on, `00`
turns it off, and `41`–`48` pick a brightness. Only two levels are visible on this
touchpad, so we use `48` (full) and `41` (half). We send it with the `HIDIOCSFEATURE` ioctl on the touchpad's own
`/dev/hidrawN` node. The kernel forwards it to the touchpad and nowhere else.
If this fails, the driver logs a warning and works without the light
(`--no-backlight` skips it entirely).

## Permissions

By default only root can open input devices. There are two common ways to let
a desktop program open them:

1. **Add yourself to the `input` group.** Many guides say this. It gives
   *every* program you run read access to *every* input device, including
   the keyboard. Any script or app could then log your keystrokes and
   passwords. We don't do this.
2. **A udev rule for exactly the devices needed** (what we do). The rule
   `udev/70-asus-numberpad.rules` tags three device nodes with `uaccess`.
   systemd-logind then grants an ACL on them to the user who is logged in at
   the laptop, and removes it at logout:
   - the touchpad's event node, matched by its exact name. Your keyboards
     stay root-only;
   - the touchpad's `hidraw` node, matched by its HID ID `0018:04F3:3134`,
     for the light;
   - `/dev/uinput`, to create the virtual keypad/touchpad. This is the same
     rule Steam ships for game controllers.

**What this still allows:** a program running as you could read touchpad
positions, and through `/dev/uinput` it could *type* (inject keystrokes). That
second one is the unavoidable price of any software keyboard. It is far less
than the `input` group, which would also let programs *read* what you type.

We deliberately don't use raw i2c access (`/dev/i2c-N` plus `I2C_SLAVE_FORCE`,
which some drivers use for the light). It would let a program talk to every
chip on that bus, behind the kernel driver's back.

The systemd user service adds some sandboxing on top, enforced by the
kernel's seccomp filter. The driver can't open network sockets, can't gain
privileges (e.g. via setuid programs), and may only use the system calls an
ordinary service needs. Stronger isolation, such as a read-only home directory,
would need user namespaces. Ubuntu restricts those for user services, so those
options are left out rather than silently ignored (see
`systemd/asus-numberpad.service`).

## Safety notes

- The code is small enough to read in one sitting (about 650 lines of Python, much of it comments). Please
  do read it; that's the point of writing it from scratch.
- It only needs `python3-evdev`, from Ubuntu's own archive. There are no
  pip packages, no downloads at runtime, and no network.
- If something goes wrong, stop it with
  `systemctl --user stop asus-numberpad`. Stopping releases the touchpad and
  turns off the light. If the process were killed hard, the kernel drops the
  grab with it, so the touchpad can't stay stuck.
- `sudo` is only used by `install-system.sh` / `uninstall-system.sh`, which
  print each command first.

## Tests

The layout and gesture logic run without any hardware:

```bash
python3 -m unittest -v
```

## Credits

The key layout and grid margins for this touchpad, and the undocumented
backlight command bytes, come from
[asus-linux-drivers/asus-numberpad-driver](https://github.com/asus-linux-drivers/asus-numberpad-driver)
(GPL-2.0). Many thanks to its authors and contributors for reverse-engineering
them. This project uses those facts only. All of the code here was written
independently, so it can be released under its own licence.

## Licence

MIT (see `LICENSE`).
