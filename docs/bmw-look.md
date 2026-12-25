# BMW Look (v1.0) Custom UI Theme

The v1.0 look is the maker's firmware 3.0.8 with a dark BMW iDrive-like design. Only pictures and one style sheet are replaced. No program code is changed. It was first installed in our car on 24 December 2026 and has been running again since the [rescue](rescue.md) on 25 December.

## Gallery

### Photos from the car

![Home screen photo from the car with the v1.0 BMW look](../images/photo-home-v1.0.jpg)

*Photo taken in the car: home screen with the v1.0 look and a black F20 five-door car on the "Original car interface" tile.*

![Parking screen photo from the car with the original BMW display on the left and the v1.0 side panel on the right](../images/photo-beside-bmw-parking-v1.0.jpg)

*Photo taken in the car: original BMW parking picture on the left, our v1.0 side panel on the right with the black F20 five-door car, seat belt icon, and door lock icon.*

### Pictures made on a PC (not photos)

The four pictures below were made on a PC from the same artwork. They are not photos from the car.

![PC picture of the v1.0 home screen page 1](../images/render-home-1-v1.0.png)

*PC picture (not a photo): home screen page 1 (Original car interface, CarPlay, Android Auto, Bluetooth).*

![PC picture of the v1.0 home screen page 2](../images/render-home-2-v1.0.png)

*PC picture (not a photo): home screen page 2 (AirPlay, Autolink, USB, EQ).*

![PC picture of the v1.0 Car Settings screen](../images/render-settings-v1.0.png)

*PC picture (not a photo): Car Settings screen with the dark switches, slider, and selection frame.*

![PC picture of the startup logo artwork](../images/render-startup-v1.0.png)

*PC picture (not a photo): startup picture artwork. The startup picture is installed separately as `updatelogo.png` (see [Startup picture](#startup-picture)).*

## What changes and what does not

**What changes:**

- 74 pictures and style entries inside 5 libraries, plus 4 CarPlay icons.
- On the screen: home tiles, wallpaper, left bar icons, switches, sliders, arrows, OK and cancel buttons, volume display, the car picture beside the original BMW menu with lock and seat belt icons, door-open pictures, and the CarPlay "back to car" icon.
- The car drawn in the artwork is a black BMW F20 five-door.

**What does not change:**

- No program code is changed.
- The application part is repacked with the new pictures. The other five parts of `GEMINI_PACK.BIN` stay as the maker built them.
- The startup picture is separate and is not inside `GEMINI_PACK.BIN`.

**Firmware version note:**

- Installing `GEMINI_PACK.BIN` writes all six parts of the firmware (boot program, controller part, kernel, root file system, system, and application).
- A unit with an older version is updated to 3.0.8. Our unit came with 3.0.6.

## Install

> [!WARNING]
> **Check your System Version page first.**
> Tested only on one Road Top 10.25 inch Linux screen (1920x720, printed label `LT_LINUX_NBT`, MCU `W-NBT/EVO-3.00-251212`) in one BMW 1 Series F20 LCI with EntryNav.
> Nothing is known about units with other panels, other screen sizes (8.8 inch or 12.3 inch), or Android models.
> **If your unit differs from this in screen size, resolution, label, MCU version or the `S7-lt` on the System Version page, do not install this.**

### What you need

- A Linux PC with Python 3, Pillow, and `squashfs-tools` with LZO support. (Our build output was identical with `squashfs-tools` 4.5.1, 4.6.1, and 4.7.5.)
- The maker's `GEMINI_PACK.BIN` from archive `QD505-QD517-bmw-incell-S7-LT-2026.12.01-v3.0.8` (80,236,544 bytes, sha256 `ec071709da03a97b48a68af55d25e4cb44603c3432005091ac5d61937c432522`). We do not host the maker's files. Owners shared the archive in a [Reddit r/F30 thread](https://www.reddit.com/r/F30/comments/1qzz2gp/), or you can ask Road Top support.
- A plain FAT32 USB stick (one partition, 4 to 16 GB). Do not use a stick that shows two drives, such as sticks with a built-in virtual CD; updates failed twice at the burn stage with one, while a plain Kingston DataTraveler 3.0 worked.

### Build the update file on Linux

Run the first three lines, put the maker's `GEMINI_PACK.BIN` into `stock/`, then run the build command:

```bash
git clone https://github.com/nexoft-xyz/roadtop-bmw-linux-screen
cd roadtop-bmw-linux-screen
mkdir -p stock build
python3 tools/build_ui.py stock/GEMINI_PACK.BIN build/ui
```

`tools/build_ui.py` checks the maker's `GEMINI_PACK.BIN` first and compares the built `build/ui/out/GEMINI_PACK.BIN` with the known good sha256:

`919522eed35ca30dbc837d8544b8e3ff9963fda60df76a06f1e8c4e3304f0523`

If the result differs, the tool stops and leaves no file.

### Install in the car

1. Format the plain USB stick as FAT32 (one partition, 4 to 16 GB) and copy only `build/ui/out/GEMINI_PACK.BIN` onto it. Do not reuse a rescue stick without formatting it, and do not put any `ISPBOOOT.BIN` file on the stick. Eject it, plug it in again and check the file on the stick with `sha256sum`.
2. Park outdoors, handbrake on, neutral. Switch automatic start/stop off. Start the engine and leave it running until the update is done and the screen has restarted.
3. Plug the USB stick into the lead marked `USB2 U DISK`.
4. On the screen, go to **Setup > System > Firmware Update > System Update**.
5. **Do not choose "MCU upgrade".**
6. **Do not switch off the car during the update.**
7. Pull the USB stick out afterwards.

## Startup picture

The startup picture is separate from `GEMINI_PACK.BIN`.

The build also makes the v1.0 startup picture: `build/ui/out/updatelogo.png`. Copy it to the root folder of a USB stick, keep the name `updatelogo.png` (`1920x720`, RGB PNG; other pictures are not tested). The running launcher imports it by itself, writes it to its own place, and keeps it after updates.

## Back to the maker's look

To return to the maker's original look (a startup picture that you imported stays), copy the maker's `GEMINI_PACK.BIN` (80,236,544 bytes, sha256 `ec071709da03a97b48a68af55d25e4cb44603c3432005091ac5d61937c432522`) onto a plain FAT32 USB stick (one partition, 4 to 16 GB) and install it the same way:

1. Park outdoors, handbrake on, neutral, automatic start/stop off. Start the engine and leave it running until the screen has restarted.
2. Plug the stick into the lead marked `USB2 U DISK`.
3. Open **Setup > System > Firmware Update > System Update**.
4. Do not choose "MCU upgrade" and do not switch off during the update.
5. Pull the stick out afterwards.

## Make your own design

1. Replace pictures in [`assets/ui-v1.0/`](../assets/ui-v1.0/) with files that have the exact same size, colour mode, and format. The build tool refuses pictures that do not fit.
2. Remove the final hash check in [`tools/build_ui.py`](../tools/build_ui.py).
3. Build with `python3 tools/build_ui.py stock/GEMINI_PACK.BIN build/ui` and test the result on a PC first before installing it in the car.

Only change pictures and style entries. Replacing program files can brick the unit. See [How it works](how-it-works.md) for the known causes of a bricked unit.
