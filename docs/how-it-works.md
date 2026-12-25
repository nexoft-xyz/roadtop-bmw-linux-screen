# How It Works

This page covers the hardware, firmware layout, steering wheel USB recovery path, our guarded rescue image, and the mistakes that brick this unit.

## Hardware and software

- **Unit:** Road Top 10.25 inch Linux screen (1920x720, CarPlay and Android Auto) for BMW with NBT-type electronics.
- **Identifiers:** printed label `LT_LINUX_NBT`, System Version page `...-S7-lt-v3.0.x`, MCU version `W-NBT/EVO-3.00-251212`.
- **Main chip:** Sunplus SPHE8368 ("Gemini") with 128 MB flash memory.
- **Software stack:** U-Boot 2014.04, Linux 4.9.217, Qt 5.3.2.
- **Controller:** a separate STM32F103-type microcontroller handles the car's bus, power control, and picture switching between the original BMW display and the Linux side.
- **Tested car:** one BMW 1 Series F20 facelift (LCI) with the small original screen (EntryNav). Our unit came with firmware 3.0.6 and was updated to 3.0.8.

## The maker's firmware files

The maker's firmware archive `QD505-QD517-bmw-incell-S7-LT-2026.12.01-v3.0.8` holds two files:

- **`GEMINI_PACK.BIN`** (80,236,544 bytes, sha256 `ec071709da03a97b48a68af55d25e4cb44603c3432005091ac5d61937c432522`): the normal update, installed from the running screen's menu (`Setup > System > Firmware Update > System Update`). It writes six parts: boot program, controller part, kernel, root file system, system, and application. Because it needs the running menu, it cannot recover a unit that never reaches the menu.
- **`ISPBOOOT.BIN`** (97,699,840 bytes, sha256 `3c459758ac70caee4048d6ebeed4ffbc6ffbb9a0a071d7beed955030e4869964`): the factory recovery file. It erases the whole 128 MB flash memory chip first, including the settings that belong to that one unit. We never ran it on the real unit.

The startup picture is separate from both files. Placing a `1920x720` PNG named `updatelogo.png` in the root of a USB stick causes the running launcher to import it on its own into a separate location that stays across updates.

We do not host the maker's files. Owners shared the archive in a [Reddit r/F30 thread](https://www.reddit.com/r/F30/comments/1qzz2gp/), or Road Top support can be asked.

## What bricked our unit

On 24 December 2026, a test build of ours replaced `/application/bin/Launcher` with a small shell script. The unit's Linux 4.9.217 kernel has `CONFIG_BINFMT_SCRIPT` turned off, so it cannot execute scripts directly. The launcher never started.

A watchdog program (`devicewatcher`) looks for the launcher after about 20 seconds and restarts the unit. The screen cycled between the logo and a dark screen (`logo, dark, logo, dark`) for ever, and the normal update menu could not be reached.

On 25 December 2026, we repaired the unit in the car on the first real try with the USB method below, without opening the housing, connecting a serial cable, or soldering.

## Steering wheel USB recovery mode

The STM32F103-type controller watches steering wheel bus message `0x1D6`. From the controller's own program, the recovery trigger requires three conditions:

1. Ignition is on.
2. The Linux side is selected, not the original BMW picture.
3. The steering wheel sends the phone button message on the car's bus.

While the phone button is held, the controller counts 70 repeats (about 15.4 seconds). It then pulls the boot strap of the Sunplus SPHE8368 low and switches the chip off and on again (0.2 seconds). The main chip starts in its USB recovery mode and looks for `ISPBOOOT.BIN` on a USB stick. The controller releases the boot strap 15 seconds later. These times come from the controller's program in an emulator, we did not measure them in the car.

The broken Linux software on the unit is not involved at all. The maker's own app uses the same hardware recovery path for its factory update. We found no public description of the steering wheel phone button route.

The chip's recovery loader checks plain checksums only. There is no cryptographic signature check.

## Inside the guarded rescue `ISPBOOOT.BIN`

[`tools/build_rescue.py`](../tools/build_rescue.py) starts from the maker's `ISPBOOOT.BIN` (97,699,840 bytes) and our built v1.0 `GEMINI_PACK.BIN`, and builds a rescue `ISPBOOOT.BIN` of **97,765,376 bytes** (sha256 `b4846c21115b04816e3cd449452e39d340af92f84ebe7ab6a5fbb82bc990b795`). If the output differs from the expected hash, the tool stops and leaves no file.

Changes made to the maker's `ISPBOOOT.BIN`:

1. **U-Boot write guard:** every flash erase and every flash write goes through a guard in U-Boot. It allows operations only on the 198 blocks (128 KB each) of the application partition `spapp.` that the v1.0 data needs. The guard source is [`tools/rescue/guard.s`](../tools/rescue/guard.s). U-Boot itself is GPL-2.0.
2. **Dangerous commands disabled:** five dangerous commands of the maker (whole-chip erase and similar) are made harmless.
3. **Custom recovery script:** runs the checks and repair steps below.
4. **Three status pictures:** `REPAIRING`, `v1.0 IS ON THE UNIT`, and `STOPPED`. On the real screen, colours differ from the drawn assets (`REPAIRING` was drawn grey and showed blue).
5. **v1.0 application data:** the v1.0 `spapp.` payload.

Order of work when the rescue runs:

1. Show `REPAIRING`, read everything needed into memory and verify it.
2. Read the unit's own partition map.
3. Compare the partition map and the first 2 MiB of the system partition with firmware 3.0.8. If they do not fit, write nothing and show `STOPPED`.
4. Compare the unit's application partition against the v1.0 payload. If nothing differs, show `v1.0 IS ON THE UNIT` and write nothing.
5. Only if the used part of the application partition differs or cannot be read: one erase, one write, read back, and compare. At most one more round is run if needed.
6. Restart the unit.

The repair should take a minute or two (calculated; wait up to 15 minutes in the car before calling it failed). If power fails during the repair, running it again checks what is already on flash and continues from there. A second long hold of the phone button while a repair is running interrupts it.

Optional: [`tools/make_stick.py`](../tools/make_stick.py) creates a complete USB stick image with space for a log. In our car, the unit did not write the log, and the repair worked anyway. The reason is not confirmed.

## How the v1.0 look is built

[`tools/build_ui.py`](../tools/build_ui.py) checks the sha256 of the maker's `GEMINI_PACK.BIN`, replaces 74 pictures and style entries inside 5 libraries plus 4 CarPlay icons from [`assets/ui-v1.0/`](../assets/ui-v1.0/), and repacks using `squashfs-tools` with LZO. The output was identical with `squashfs-tools` 4.5.1, 4.6.1, and 4.7.5.

No program code is changed. The application part is repacked with the new pictures. The other five parts stay as the maker built them. The build tool checks that every replacement picture matches the expected size, colour mode, and format, and checks the output sha256 (`919522eed35ca30dbc837d8544b8e3ff9963fda60df76a06f1e8c4e3304f0523`). If the result differs, the tool stops and leaves no file.

## Mistakes to avoid

- **Replacing `/application/bin/Launcher` with a script:** the kernel has `CONFIG_BINFMT_SCRIPT` turned off, so scripts cannot be started directly. The launcher never runs and the unit enters a permanent boot loop.
- **A launcher that fails to run within about 20 seconds:** `devicewatcher` checks for the launcher after about 20 seconds and restarts the unit, preventing access to the update menu.
- **Using a USB stick that exposes two drives:** sticks with a built-in virtual CD made the update fail twice at the burn stage in our tests (the unit still started afterwards). Use a plain, single-partition FAT32 stick (a plain Kingston DataTraveler 3.0 worked).
- **Putting the maker's `ISPBOOOT.BIN` (97,699,840 bytes) on a USB stick:** it shares the exact file name of our rescue file (97,765,376 bytes), but erases the whole 128 MB flash chip first, wiping unit-specific settings.

Additional update precautions:

- Do not install a `GEMINI_PACK.BIN` built for `S7-lt` if the System Version page does not say `S7-lt` (nothing is known about units with other panels).
- Use `System Update` for `GEMINI_PACK.BIN`, do not choose `MCU upgrade`, and do not switch off power during the update.

## Testing and limits

- **Emulator testing:** before the car test, we ran the maker's own U-Boot binary with our rescue file in an emulator across 286 fault cases (power cuts, bad memory blocks, read errors, and wrong versions). The controller program ran separately in its own emulator.
- **Real car test:** proven once, on one unit, in one BMW 1 Series F20 LCI (EntryNav), on 25 December 2026.
- **Known limit:** if the application partition on your unit is one the file does not know, and the number of good memory blocks before it is not exactly the expected one, the file refuses with `STOPPED` and erases nothing.
- **Unknowns:** other cars, other screen sizes (8.8 inch or 12.3 inch), Android units, non-`S7-lt` panels, other MCU versions, other firmware versions, and which of the two USB leads (`USB2 U DISK` or `USB1 Carplay`) was read in our car.

## Related projects

- [yety-ua/qd513-qd515-carplay-screen-audi-a4-b9](https://github.com/yety-ua/qd513-qd515-carplay-screen-audi-a4-b9): Audi sister screen from the same chip family (owners there used a small `RST` reset hole in the housing).
- [martexas/GeminiTop](https://github.com/martexas/GeminiTop): calls a serial cable the only way back.
- [jt3d/roadtop-carbt-patch](https://github.com/jt3d/roadtop-carbt-patch): patch for S7 3.0.1.
- [tibbotech/ispe](https://github.com/tibbotech/ispe): editor for the `ISPBOOOT.BIN` format.
