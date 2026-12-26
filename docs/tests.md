# S7-STOCK-1 verification

**Real hardware, 25 December 2026** — One BMW F20 LCI with the 10.25″ S7-LT NBT screen recovered from a launcher boot loop using an earlier guarded USB file and the steering wheel phone button. That build carried different application data. No one has tested this exact stock release in the car.

**Stock build, 26 December 2026** — The Python builder and the offline tool produced the same 97,765,376 bytes. The entire application matches both original 3.0.8 containers. Its SHA-256 is `cf1bc54278ecc9d4e0ded5e0a3af7ab22785977b11dde9547bd78a2101596dbb`. The offline checker rejected a factory file presented as a rescue, a wrong filename, a wrong input size and one-byte changes to the input and output.

## Emulator results

The bench booted the recovery image from an emulated FAT32 stick. It ran the image's ARM U-Boot code with simulated flash, USB transfers and peripherals. It checked the guard bounds at each flash operation and compared chip data and spare areas before and after each run. One run used U-Boot's own MD5 routine throughout. The others accelerated that routine on the host.

| Test | Runs | Observed result |
| --- | ---: | --- |
| Broken launcher, including the second USB port with factory bad blocks and a run with native MD5 | 3 | Correct stock bytes after read-back and a restart request |
| Already stock | 1 | No flash write, OK screen |
| Damage in the final 4 KiB | 1 | Detected and repaired |
| Mismatched system prefix, wrong layout, disagreeing map copies, unreadable stock page, corrupted USB payload | 5 | Each stopped with zero flash writes |
| Interrupt after 80, 4,000 or 12,848 completed flash operations, then start recovery again | 6 | Three simulated interruptions and three verified repairs |

Across **16 starts**, no flash operation fell outside the allowed application blocks and no USB sectors were written. A completed full repair erased 198 blocks and programmed 12,654 pages. Read the [per-run record](results.tsv) for observed counts. The emulator and manufacturer binaries are not included. These are observations from this test bench, not a guarantee of recovery.

A restart request in the emulator does not establish that a physical screen, touch controller, vehicle interface or USB lead will work. The interruption cases stop between operations. They do not model every possible electrical fault. This release intentionally stops when it cannot read the application reliably enough to compare it.

## Check a build independently

From the repository root, run `python3 tools/check_build.py stock/ISPBOOOT.BIN stock/GEMINI_PACK.BIN build/ISPBOOOT.BIN`. This checks the release hash, all application bytes against both originals, changes outside the permitted file regions, both script CRCs and the script write targets. It does not flash a device or run the emulator.
