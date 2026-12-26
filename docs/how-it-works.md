# Why the phone button worked

The 10.25″ unit in this case has two relevant processors. A Sunplus SPHE8368 runs the Linux interface. A separate STM32F103-type controller handles vehicle messages and power switching. The original display path could still show the BMW picture in reverse while the Linux side was restarting.

## The failure

A shell script occupied the path where Linux expected the launcher executable. This kernel has `CONFIG_BINFMT_SCRIPT` disabled. A direct attempt to start the script therefore failed, even though a shell was installed. After an initial wait of about 20 seconds, `devicewatcher` checked for a process named `Launcher` and restarted the unit when it was missing. The normal update menu depended on that same launcher.

## The independent recovery path

In the controller simulation, a sustained phone-button press produced 70 repeats in about 15.4 seconds. The controller changed the boot selection and power-cycled the main processor. It then searched USB for `ISPBOOOT.BIN` before Linux started. This explains why a long phone-button press could work while MENU was unresponsive. Those timings come from the simulation. The in-car procedure used a hold of up to 30 seconds.

The successful repair did not use RST. Reports about the [Audi sister unit](https://github.com/yety-ua/qd513-qd515-carplay-screen-audi-a4-b9/issues/1) describe a different firmware and procedure. We cannot confirm RST timing or the successful USB lead on this BMW.

## What the recovery file changes

The [builder](../tools/build_rescue.py) starts with the exact original 3.0.8 factory container. The factory recovery can erase the full 128 MiB chip. The generated file instead runs a guarded copy of U-Boot from USB. The installed bootloader, MCU, original boot logo and unit-specific settings are outside the intended write range.

1. The builder checks both input hashes and compares all 13 application chunks with the corresponding bytes in the original factory container. It leaves the entire **25,915,392-byte** application unchanged. The status screens appear only during recovery.
2. The [write guard](../tools/rescue/guard.s) starts closed. Five factory paths that can scrub the chip, mark a block, save settings or erase vendor data are disabled. The driver stops on erase failure.
3. The recovery script loads and checks its status graphics and application before opening any write window. It checks the stored partition data, compares readable map copies, counts usable blocks and compares the first 2 MiB of `spsdk.` with the expected 3.0.8 data. These are compatibility checks, not a hardware identification test.
4. It compares all of `spapp.` covered by the payload, including the final partial erase block. A matching read ends the repair with no erase. Two successful reads must agree on different content before a write. If reads stay unreliable, the script stops.
5. For a repair, the guard permits writes only inside the physical range covering the first 198 good 128 KiB blocks of `spapp.`. The script rechecks the payload in RAM, erases and writes, closes the window and compares the entire result. It allows at most two write rounds. A verified repair requests a restart.
6. No diagnostic log or copy of settings is written to the USB stick. The stock repair does not clear an interrupted factory update flag or rewrite system partitions.

The [offline file generator](../tools/make_offline.py) stores only the changed boot-program bytes, recovery scripts, temporary status graphics and a safety notice. It replays those changes and checks the result against the Python build. The browser independently verifies the factory input, stock application and complete output with SHA-256. The on-device script uses the comparison routines available in the original boot program.

[Recovery guide](rescue.md) · [Evidence and limitations](tests.md)
