# Road Top S7-LT boot loop recovery over USB

My 10.25″ Road Top Linux screen kept showing the logo, going black and restarting. The update menu never opened. On **25 December 2026**, I recovered it in a BMW F20 using a FAT32 stick and the steering wheel **phone button**. The screen stayed in the dashboard. I didn't use the rear reset hole, a serial cable or a soldering iron.

The phone button works because a separate controller can start USB recovery even when the Linux launcher is dead. The repair restricts flash writes to the application partition. **S7-STOCK-1 restores the original Road Top 3.0.8 application byte for byte.** It includes no replacement menu, startup logo or sound.

> [!WARNING]
> The recovery method worked on one car with an earlier application image. **This stock build has passed 16 emulator runs and has not been tried in a car.** Do not use it on a working unit or to upgrade firmware.

[Check your hardware and follow the guide](docs/rescue.md) · [Download the offline repair tool](https://github.com/nexoft-xyz/roadtop-bmw-linux-screen/releases/tag/s7-stock-1) · [Read the technical details](docs/how-it-works.md) · [See the test results](docs/tests.md)

## Check the unit first

| Item | Unit recovered in the car |
| --- | --- |
| Display | Road Top 10.25″ Linux, 1920 × 720 OCA, BMW NBT, label `LT_LINUX_NBT` |
| System | BMW incell **S7-LT**, already on **3.0.8** when the launcher failed |
| MCU | `W-NBT/EVO-3.00-251212` |
| Car | BMW 1 Series F20 LCI, EntryNav, 6-pin LVDS |

It shipped with 3.0.6. I had already updated it to 3.0.8 before the boot loop. This does **not** establish that a unit still on 3.0.6 can use this repair. Other panels, other MCU versions, Android units and interrupted system updates are outside the tested case.

## Two files share the same name

> [!CAUTION]
> **Never put the maker's original `ISPBOOOT.BIN` on your stick.** Its factory procedure erases the entire chip, including unit-specific settings. Keep the original on your computer. An older rescue can also have the same size as this one. Check the full hash on the stick.

| File | Bytes | Where it belongs |
| --- | ---: | --- |
| Factory input | 97,699,840 | Computer only |
| S7-STOCK-1 output | 97,765,376 | Root of the FAT32 stick, named `ISPBOOOT.BIN` |

The verified **output** SHA-256 is `8af8fdc1621150cfbc793738c1c23daefef25667ffd7e6fdc3d04fcfe824e21e`.

The [offline HTML file](https://github.com/nexoft-xyz/roadtop-bmw-linux-screen/releases/download/s7-stock-1/S7-STOCK-1.html) checks the original, creates the recovery image locally and checks the finished USB copy. The project distributes the repair changes separately from the maker's firmware. [Python build instructions](docs/rescue.md#build-from-source) are also available.

## What failed in my car

I had replaced `/application/bin/Launcher` with a shell script. The kernel lacks direct script execution support. The launcher never started, so the watchdog restarted the unit after roughly 20 seconds. Holding MENU did not rescue it. The original BMW picture appeared in reverse. Holding the steering wheel phone button with the prepared stick connected started recovery.

![The earlier recovery running in the F20, showing REPAIRING](images/photo-rescue-running.jpg)

*The original in-car repair on 25 December. The photo documents the hardware recovery route. The stock release uses different status text.*

[Authors](AUTHORS.md) · [Licence](LICENSE) · [Notices](NOTICE.md)
