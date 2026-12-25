# Unbrick a Road Top BMW Linux Screen (USB Rescue)

This guide walks you step by step through recovering a Road Top 10.25 inch BMW Linux screen that keeps restarting or is stuck on the logo. You do not need to open the unit, connect a serial cable, or solder anything.

## Is this for me?

This rescue is for you if all of the following are true:

- Your unit is a Road Top 10.25 inch Linux screen for BMW with NBT-type electronics (printed label `LT_LINUX_NBT`, System Version `...-S7-lt-v3.0.x`, MCU `W-NBT/EVO-3.00-251212`).
- Your unit was on firmware 3.0.8 and broke after a bad or modified 3.0.8 update.
- Your screen keeps restarting, stays stuck on the logo, or loops between the logo and a black screen (`logo, dark, logo, dark`) so you cannot reach the update menu.
- Your steering wheel has a working phone button, and the steering wheel volume `+` and `-` buttons change the car radio volume.
- The Road Top (Linux) side is selected: the last thing on the screen was the Road Top logo or menu, not the original BMW menu.

The rescue file checks your unit before writing anything. It compares the partition map and the first 2 MiB of the system partition with firmware 3.0.8. If they do not fit, it writes nothing and shows `STOPPED`.

> [!WARNING]
> **Do not run this on a working unit.**
> A unit that is already dead has little to lose. A working unit has a lot to lose.
> If your screen still works and you only want the BMW look, follow [the v1.0 BMW look guide](bmw-look.md) instead.

## What I need

- **A Linux PC** with Python 3, Pillow, and `squashfs-tools` with LZO support. For the stick image also `dosfstools` and `mtools`. (Our build output was identical with `squashfs-tools` 4.5.1, 4.6.1, and 4.7.5.)
- **A plain USB stick** formatted as FAT32 with one single partition. Do not use a stick that shows two drives, such as sticks with a built-in virtual CD. Updates failed twice at the burn stage with one of those; a plain Kingston DataTraveler 3.0 worked.
- **Both files from the maker's firmware archive** `QD505-QD517-bmw-incell-S7-LT-2026.12.01-v3.0.8`:
  - `GEMINI_PACK.BIN` (80,236,544 bytes, sha256 `ec071709da03a97b48a68af55d25e4cb44603c3432005091ac5d61937c432522`)
  - `ISPBOOOT.BIN` (97,699,840 bytes, sha256 `3c459758ac70caee4048d6ebeed4ffbc6ffbb9a0a071d7beed955030e4869964`)
  - We do not host the maker's files. Owners shared this archive in a [Reddit r/F30 thread](https://www.reddit.com/r/F30/comments/1qzz2gp/). You can also ask Road Top support.
- **The car**, parked outdoors.

## Build the file

Open a terminal on your Linux PC. Run the first three lines, copy the maker's `GEMINI_PACK.BIN` and `ISPBOOOT.BIN` into the `stock/` folder, and then run the last two lines:

```bash
git clone https://github.com/nexoft-xyz/roadtop-bmw-linux-screen
cd roadtop-bmw-linux-screen
mkdir -p stock build        # put the maker's two files into stock/
python3 tools/build_ui.py stock/GEMINI_PACK.BIN build/ui
python3 tools/build_rescue.py stock/ISPBOOOT.BIN build/ui/out/GEMINI_PACK.BIN build/ISPBOOOT.BIN
```

Both tools check the maker's input files first and check the finished files against the known good sha256 hashes:

- Built v1.0 `build/ui/out/GEMINI_PACK.BIN`:
  `919522eed35ca30dbc837d8544b8e3ff9963fda60df76a06f1e8c4e3304f0523`
- Built rescue `build/ISPBOOOT.BIN` (**97,765,376 bytes**):
  `b4846c21115b04816e3cd449452e39d340af92f84ebe7ab6a5fbb82bc990b795`

This `build/ISPBOOOT.BIN` is bit for bit the exact file that repaired our real unit. If a result differs, the tools stop and leave no file. Do not go on after any error message.

## Prepare the stick

> [!CAUTION]
> **Check the file size before copying `ISPBOOOT.BIN` to your USB stick.**
>
> The maker's factory file (`stock/ISPBOOOT.BIN`) and our rescue file (`build/ISPBOOOT.BIN`) have the **exact same name**.
> The maker's file erases the whole 128 MB memory chip first, including the settings that belong to your unit. We never ran it on the real unit.
>
> - **97,765,376 bytes**: our rescue file (`build/ISPBOOOT.BIN`). Copy this file.
> - **97,699,840 bytes**: the maker's factory file (`stock/ISPBOOOT.BIN`). Do not copy this file.

There are two ways. Way A is exactly what worked in our car.

**Way A: write the complete stick image.** This makes `stick.img` (4 GiB, so use a stick of 8 GB or more):

```bash
python3 tools/make_stick.py build/ISPBOOOT.BIN stick.img
```

Write `stick.img` to the stick with an image writer (for example GNOME Disks, "Restore Disk Image", or balenaEtcher). This erases the whole stick, so save its files first. To be sure you pick the right drive: unplug the stick, look at the list of drives, plug it in again. The new entry is your stick. Check its name and size.

The image also holds `FIXLOG.TXT` and `FIXDATA.BIN`: space for a log and for copies of your unit's own settings. Leave them where they are and do not publish them. In our car the unit wrote nothing into them. The repair worked anyway.

**Way B: copy one file.** Format the stick as FAT32 with one single partition, copy `build/ISPBOOOT.BIN` onto it, and put nothing else on it. We tested this way only in the emulator, not in the car.

**For both ways:** eject the stick, plug it in again and check the file on the stick itself. This must print the rescue hash `b4846c21115b04816e3cd449452e39d340af92f84ebe7ab6a5fbb82bc990b795`:

```bash
sha256sum /path/to/the/stick/ISPBOOOT.BIN
```

## In the car

1. Park outdoors with the handbrake on and the car in neutral. Start the engine and leave it running. Switch automatic start/stop off. Switch Bluetooth off on your phone, because pressing the phone button can redial.
2. Test the steering wheel buttons: press volume `+` and `-` and check that they change the car radio volume. If they do not, this method will not work.
3. Unplug everything from the screen's USB leads. Plug the USB stick into the lead marked `USB2 U DISK`. (We do not know which of the two leads was read in our car. If nothing happens after 3 minutes, you will repeat with `USB1 Carplay`.)
4. Hold the **PHONE BUTTON** on the steering wheel for **30 seconds**. After about 15 seconds (the controller counts 15.4 seconds), the logo disappears: keep holding until 30 seconds are up. If the blue picture appears earlier, let go. Touch nothing else, and do not touch the iDrive knob.
5. Let go of the phone button. After a dark screen, a **blue** picture appears: `REPAIRING`. Do not touch anything.
6. The screen restarts by itself and the home screen comes back. Leave it on for 3 minutes, then pull out the stick, switch the car off for a minute, and start the car again.

![Photo from the car while the rescue is running, showing the blue REPAIRING screen](../images/photo-rescue-running.jpg)

*Photo from our car on 25 December 2026 while the rescue was running.*

Important rules during the repair:

- **Time:** the repair should take a minute or two (calculated). Give it 15 minutes before you call it failed.
- **Hold only once per try:** a second long hold of the phone button interrupts a running repair.
- **Power cut:** if power fails during the repair, start again. The rescue file checks what is on the unit and continues from there. In the emulator this worked after every power cut, except when several memory blocks had gone bad as well.
- **After the rescue:** the unit runs our v1.0 BMW look. If you want the maker's look back, copy the maker's `GEMINI_PACK.BIN` (80,236,544 bytes) onto a stick and install it from the screen's normal menu (see [Back to the maker's look](bmw-look.md#back-to-the-makers-look)).

## What I see and what to do

Always read the words on the screen. Do not rely on the background colour. On the real screen, the colours differ from the design (`REPAIRING` was drawn grey and showed blue).

| What you see | What it means | What to do |
| --- | --- | --- |
| Logo disappears after about 15 seconds while holding the phone button | The controller triggered recovery boot | Keep holding until 30 seconds, then let go (earlier if the blue picture appears). Touch nothing else. |
| `REPAIRING` (showed blue in our car) | The repair is working | Do not touch the stick, any button, or the ignition. Wait up to 15 minutes (it should take 1 to 2 minutes, calculated). Still there after 15 minutes: switch the car off for a minute, leave the stick in the **same** lead, and start again from step 1. |
| `v1.0 IS ON THE UNIT` | Nothing is left to repair | Pull out the stick, switch the car off for a minute, and start again. |
| `STOPPED` | Something did not fit (for example, the system part is not 3.0.8, or some memory blocks of your unit have gone bad in a way the file cannot judge). Nothing or not everything was written. | Do not repeat blindly. Unplug the stick and switch the car off. |
| Screen restarts and home screen comes back | The repair has probably finished | Leave it on for 3 minutes, pull out the stick, switch the car off for a minute, and start again. If the home screen comes back without the stick, the repair is done. |
| No rescue picture after 3 minutes | Probably the stick was not read or recovery boot did not start. A dark screen alone does not prove it, but starting again is safe. | Switch the car off for a minute, move the stick to the other USB lead (`USB1 Carplay`), and try once more. |

## If it does not work

- **No picture after 3 minutes:** switch the car off for a minute, plug the stick into the other lead (`USB1 Carplay`), and repeat the car steps once more.
- **Check the file on the stick:** confirm that `ISPBOOOT.BIN` on the stick has exactly **97,765,376 bytes**.
- **Try another USB stick:** use a plain FAT32 stick with one single partition and no virtual CD drive. A plain Kingston DataTraveler 3.0 worked for us.
- **Check the button conditions:** from the controller's own program, the phone button route only triggers when ignition is on, the screen's last picture was the Linux side (not the original BMW side), and the steering wheel sends the phone button on the car's bus.
- **If you see `STOPPED`:** do not repeat blindly. The rescue file stops if the system partition is not firmware 3.0.8 or if another check fails.
- **Other recovery methods reported by owners:** on the Audi sister screen, owners used a small reset hole (`RST`) in the housing ([qd513-qd515-carplay-screen-audi-a4-b9](https://github.com/yety-ua/qd513-qd515-carplay-screen-audi-a4-b9)). Another project calls the serial cable the only way back ([GeminiTop](https://github.com/martexas/GeminiTop)). We did not open our unit or use a serial cable.

## What is proven

- **Proven:** repaired once, on one unit (`LT_LINUX_NBT`, `S7-lt`, MCU `W-NBT/EVO-3.00-251212`), in one car (BMW 1 Series F20 LCI with EntryNav), on 25 December 2026.
- **Tested on a PC first:** the maker's own boot program with our rescue file ran in an emulator across 286 fault cases (power cuts, bad memory blocks, read errors, and wrong versions). The controller program ran separately in its own emulator.
- **Not proven:** other cars, other screen sizes (8.8 inch or 12.3 inch), Android models, other controller versions, other firmware versions, and which USB lead was read in our car.
- **Risk:** use at your own risk. Do not try this on a working unit.

For the technical details behind this recovery method, read [How it works](how-it-works.md).
