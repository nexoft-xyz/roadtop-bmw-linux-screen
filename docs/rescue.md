# Recover a looping Road Top S7-LT screen

Use this only for an application failure on a **10.25″ 1920 × 720 OCA BMW NBT Linux** screen marked `LT_LINUX_NBT`, S7-LT, MCU `W-NBT/EVO-3.00-251212`, **already running 3.0.8**. An earlier build worked once in a BMW F20. The stock image described here has only run in a simulator.

Stop if you cannot confirm the panel, MCU or installed version. Ask the seller for the exact recovery package if a system update lost power, the unit shows “Something wrong in last ISP”, or the problem started outside the application. This tool cannot repair the bootloader, kernel, MCU or a damaged system partition. A working unit should be left alone.

## Prepare the file on a computer

1. Obtain the manufacturer's archive `QD505-QD517-bmw-incell-S7-LT-2026.12.01-v3.0.8` from Road Top for your unit. Owners also discussed this version in [r/F30](https://www.reddit.com/r/F30/comments/1qzz2gp/). Check the complete hashes in [SHA256SUMS](../SHA256SUMS). A matching file cannot confirm a matching screen.
2. [Download S7-STOCK-1.html](https://github.com/nexoft-xyz/roadtop-bmw-linux-screen/releases/download/s7-stock-1/S7-STOCK-1.html). Save it on the computer and open it locally in a current desktop browser. It works offline. It sends nothing to a server.
3. In the first file picker select the original `ISPBOOOT.BIN` (97,699,840 bytes) from the extracted archive. Save the verified result as **`S7-STOCK-1-recovery.bin`** in a separate folder. If any check fails, stop.
4. Use a plain, empty USB stick with one FAT32 partition. A stick with a virtual CD failed during earlier updates. Copy **only** the generated recovery file to the root, then rename that copy to **`ISPBOOOT.BIN`** (three O’s). Show file extensions to avoid a doubled suffix. Leave the factory file and `GEMINI_PACK.BIN` on the computer.
5. Eject, reconnect and select the file **from the USB stick** in the second picker. Proceed only if it says **USB file verified**. Eject the stick safely.

> [!CAUTION]
> The factory input erases the whole chip. The stock recovery output is **97,765,376 bytes**, SHA-256 **`8af8fdc1621150cfbc793738c1c23daefef25667ffd7e6fdc3d04fcfe824e21e`**. Size alone cannot distinguish different rescue builds.

## In the car

1. Park outdoors, apply the parking brake and select neutral on a manual car or Park on an automatic. Keep power stable. In the successful test the engine was running with automatic stop/start disabled. Turn off phone Bluetooth to prevent redialling. Confirm the steering wheel volume keys change radio volume. If they do not, stop.
2. Select the Road Top side if possible. Disconnect all devices from both of the display's USB leads. Insert the verified stick into **USB2 U DISK**. The exact lead used in the original repair was not recorded. Neither lead is the car's own USB socket.
3. Hold the **steering wheel phone button** once for up to **30 seconds**. The logo may disappear partway through. Release as soon as **REPAIRING** appears, or at 30 seconds. A second long press can interrupt the repair.
4. Leave power on and the stick in place. Do not touch the controls or select a gear during recovery. Read the words on screen because colours vary.
5. If the home screen appears, wait three minutes and check that it stays up. Remove the stick, switch off, lock the car, wait at least a minute and start again. Confirm the screen boots without the stick.

| What appears | What to do |
| --- | --- |
| **REPAIRING** | Wait. Do not interrupt a write. If it stays there beyond 15 minutes, record the screen and seek help before another attempt. |
| **STOCK APP OK** | The application already matched. Remove the stick and restart without it. A continuing fault is elsewhere. |
| **STOPPED** | Stop. Photograph the screen. A check or write failed. This message does not establish that nothing was written. |
| Only the same logo loop, no recovery display | If there is no sign of repair after three minutes, switch off, wait a minute and try **USB1 Carplay** once. Stop if both fail. If the state is unclear, avoid interrupting power. |

Do not choose MCU upgrade. Do not use the unmodified factory file as a fallback. The three simulated power interruptions in [the test report](tests.md) do not cover a physical write torn halfway through a page.

## Build from source

The alternative Python builder uses the standard library and both original files. Use Python 3.10 or later with LZMA support. Put the two original files under `stock/` in a checkout of this release. Run from the repository root.

```sh
python3 tools/build_rescue.py stock/ISPBOOOT.BIN stock/GEMINI_PACK.BIN build/ISPBOOOT.BIN
sha256sum -c SHA256SUMS
```

The builder refuses an existing output path. It checks the input files, compares the complete stock application across both originals, verifies the resulting image before writing it and reads it back. Copy only `build/ISPBOOOT.BIN` to an empty FAT32 stick. After reconnecting, run `sha256sum` on the file on the stick and compare all 64 characters with the output above.

To reproduce the offline file from a verified build, use `python3 tools/make_offline.py stock/ISPBOOOT.BIN build/ISPBOOOT.BIN S7-STOCK-1.html`. The browser version needs only the factory input because its application is identical to the one in the normal update.
