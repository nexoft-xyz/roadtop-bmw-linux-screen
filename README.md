# Road Top BMW Linux CarPlay Screen: Unbrick a Boot Loop and BMW Look (v1.0)

This project recovers a bricked Road Top 10.25 inch BMW Linux CarPlay and Android Auto screen (S7-LT, firmware 3.0.8) from a boot loop over USB, without opening the unit or soldering. It also builds a dark BMW iDrive-like custom UI theme (v1.0) on top of the maker's 3.0.8 firmware.

## Which problem do you have?

- **[My screen keeps restarting or is stuck on the logo](docs/rescue.md)**: unbrick a unit caught in a boot loop (logo, then black screen, repeating) after a bad 3.0.8 update.
- **[I want the BMW look](docs/bmw-look.md)**: install the v1.0 custom UI theme on a working screen.

The rescue stick and the v1.0 look were tested in **one** car, on **one** unit. Read [what is proven and what is not](#what-is-proven-and-what-is-not) before you start.

## Photos from the car

![Rescue running on the car screen showing the blue REPAIRING picture](images/photo-rescue-running.jpg)

*Photo from the car on 25 December 2026. The unit shows the blue `REPAIRING` screen while our rescue file repairs the broken application partition.*

![Home screen in the car running the v1.0 BMW look](images/photo-home-v1.0.jpg)

*Photo from the car showing the v1.0 home screen with the dark BMW iDrive-like design and a black F20 five-door car on the first tile.*

## Danger: the maker's `ISPBOOOT.BIN`

> [!CAUTION]
> **Do not put the maker's `ISPBOOOT.BIN` on your USB stick.**
>
> The maker's factory file and our rescue file have the **exact same name**: `ISPBOOOT.BIN`.
> The maker's file erases the whole 128 MB memory chip first, including the settings that belong to your unit. We never ran it on the real unit.
>
> Check the size, and then the full SHA-256 of the file on the finished stick, before you take it to the car:
> - **97,765,376 bytes**: our rescue file (`build/ISPBOOOT.BIN`).
> - **97,699,840 bytes**: the maker's factory file (wipes the whole chip).

## Why we built this

On 24 December 2026, a test build of ours replaced `/application/bin/Launcher` with a small shell script. The unit's Linux kernel cannot run scripts (`CONFIG_BINFMT_SCRIPT` is off), so a watchdog (`devicewatcher`) restarted the screen after about 20 seconds and blocked access to the update menu.

On 25 December 2026, we repaired the unit in the car on the first real try over USB, with no opening, no serial cable, and no soldering. The unit booted back into our v1.0 BMW look.

## What is proven and what is not

**Tested hardware (one car, one unit):**

- Car: BMW 1 Series F20 facelift (LCI) with the small original screen (EntryNav).
- Unit: Road Top 10.25 inch Linux screen (1920x720) for BMW with NBT-type electronics.
- Printed label: `LT_LINUX_NBT`.
- System Version page: `...-S7-lt-v3.0.x` (our unit came with 3.0.6).
- MCU version: `W-NBT/EVO-3.00-251212`.

**Proven:**

- The USB rescue repaired our real unit once on 25 December 2026.
- Before the car test, we ran the maker's own boot program with our rescue file in a PC emulator across 286 fault cases (power cuts, bad memory blocks, read errors, and wrong versions). The controller program was tested separately in its own emulator.
- The v1.0 look was first installed in the car on 24 December 2026 and has been running again since the rescue on 25 December.

**Not proven:**

- Nothing here is tested on another car, another screen size (8.8 inch or 12.3 inch), an Android model, another panel type (anything whose System Version page does not say `S7-lt`), another MCU version, or another firmware version.
- We do not know which of the two USB leads (`USB2 U DISK` or `USB1 Carplay`) was read during the rescue in our car.
- Use everything here at your own risk. A dead unit has little to lose, while a working unit has a lot to lose. Do not try the rescue on a working unit.

## Maker's firmware files

We do not host the maker's files. Both build tools use the maker's archive `QD505-QD517-bmw-incell-S7-LT-2026.12.01-v3.0.8`, check input hashes, and check their result (if it differs, they stop and leave no file):

| File | Size | SHA-256 | Role |
| --- | --- | --- | --- |
| `stock/GEMINI_PACK.BIN` | 80,236,544 bytes | `ec071709da03a97b48a68af55d25e4cb44603c3432005091ac5d61937c432522` | Maker's normal update |
| `stock/ISPBOOOT.BIN` | 97,699,840 bytes | `3c459758ac70caee4048d6ebeed4ffbc6ffbb9a0a071d7beed955030e4869964` | Maker's factory file (wipes chip; input only) |
| `build/ui/out/GEMINI_PACK.BIN` | 80,236,544 bytes | `919522eed35ca30dbc837d8544b8e3ff9963fda60df76a06f1e8c4e3304f0523` | v1.0 BMW look menu update |
| `build/ISPBOOOT.BIN` | 97,765,376 bytes | `b4846c21115b04816e3cd449452e39d340af92f84ebe7ab6a5fbb82bc990b795` | Guarded USB rescue file |

Owners shared the maker's archive in a [Reddit r/F30 thread](https://www.reddit.com/r/F30/comments/1qzz2gp/). You can also ask Road Top support.

## How it works

Holding the steering wheel phone button for more than about 15 seconds makes the unit's small STM32F103-type controller put the Sunplus SPHE8368 ("Gemini") main chip into USB recovery mode. The broken Linux launcher is not involved.

Our rescue `ISPBOOOT.BIN` adds a write guard inside U-Boot so only the application partition (`spapp.`) can be erased or written. It disables five dangerous factory commands, checks the partition map and the first 2 MiB of the system partition against 3.0.8, and writes the v1.0 application data only if the used part differs or cannot be read. The repair should take a minute or two (calculated).

Our v1.0 look replaces 74 pictures and style entries inside 5 libraries plus 4 CarPlay icons in `GEMINI_PACK.BIN`, with no program code changed. The startup picture (`updatelogo.png`) is imported separately by the running launcher.

Read the full technical details and the mistakes that brick this unit in [How it works](docs/how-it-works.md).

## Related projects

- [yety-ua/qd513-qd515-carplay-screen-audi-a4-b9](https://github.com/yety-ua/qd513-qd515-carplay-screen-audi-a4-b9): Audi sister screen from the same chip family.
- [martexas/GeminiTop](https://github.com/martexas/GeminiTop): project that calls the serial cable the only way back.
- [jt3d/roadtop-carbt-patch](https://github.com/jt3d/roadtop-carbt-patch): patch for S7 3.0.1.
- [tibbotech/ispe](https://github.com/tibbotech/ispe): editor for the `ISPBOOOT.BIN` format.

## Authors and licence

- Authors: see [AUTHORS.md](AUTHORS.md).
- Licence and notices: see [LICENSE](LICENSE) and [NOTICE.md](NOTICE.md). U-Boot itself is GPL-2.0.
- This project is not affiliated with Road Top or BMW.
