# Notices

- **Not affiliated.** This is a private project. It is not connected with, approved by or supported by Road Top, Sunplus or BMW AG. "BMW", "iDrive" and the BMW logo are trademarks of BMW AG. Apple CarPlay and Android Auto are trademarks of their owners. The names are used only to say what this project works with.
- **Licence.** The code in `tools/` and the texts are under the [MIT licence](LICENSE). The pictures in `assets/` and `images/` are not: they imitate the look of a BMW and show a BMW car and logo. They are here so that you can build the look for your own screen. Do not sell them or use them for anything else.
- **No maker's firmware.** This repository contains no file of the maker. The tools change a copy of the maker's files that you supply yourself.
- **U-Boot.** The boot program inside the maker's files is U-Boot, licensed under GPL-2.0 by its authors (https://www.denx.de/project/u-boot/). The guard that `tools/build_rescue.py` adds to it is in `tools/rescue/guard.s`.
- **Risk.** You work on your own unit at your own risk. A wrong file or a power cut during an update can make a screen unusable.
