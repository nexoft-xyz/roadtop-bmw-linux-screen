"""Generate a single offline patch from a verified pair of images. No firmware is bundled."""
import base64
import hashlib
import json
from pathlib import Path
import struct
import sys
import zlib

from build_rescue import (APP_SHA, LOGO, OFF_MAIN, MAIN_MAX, OFF_SPAPP, PAY,
                          RESULT_SHA, UB_OFF, VENDOR_SHA)


def patch_ranges(src, dest):
    # Only emit altered runs in the small boot program. Status graphics,
    # scripts and the safety notice are authored here and can be copied whole.
    runs = []
    pos = UB_OFF
    end = UB_OFF + 64 + struct.unpack_from('>I', src, UB_OFF + 12)[0]
    while pos < end:
        if src[pos] == dest[pos]:
            pos += 1
            continue
        start = pos
        while pos < end and src[pos] != dest[pos]:
            pos += 1
        runs.append((start, pos))
    runs.append((0x100020, 0x100800))
    for i in range(3):
        size, offset = struct.unpack_from('<II', src, LOGO + 40 + 32 * i)
        # Keep each original 32-byte image header.
        runs.append((LOGO + offset + 32, LOGO + offset + size))
    runs.extend([(OFF_MAIN, OFF_MAIN + MAIN_MAX), (len(src), len(dest))])
    replay = bytearray(src)
    records = []
    for lo, hi in runs:
        assert hi <= OFF_SPAPP or lo >= OFF_SPAPP + PAY
        replay[lo:hi] = dest[lo:hi]
        records.append([lo, base64.b64encode(dest[lo:hi]).decode('ascii')])
    assert replay == dest
    binary = json.dumps(records, separators=(',', ':')).encode('ascii')
    return base64.b64encode(zlib.compress(binary, 9)).decode('ascii')


def main():
    if len(sys.argv) != 4:
        sys.exit('Usage: make_offline.py FACTORY_FILE VERIFIED_REPAIR_FILE OUTPUT.html')
    src, dest = [Path(p).read_bytes() for p in sys.argv[1:3]]
    if hashlib.sha256(src).hexdigest() != VENDOR_SHA or hashlib.sha256(dest).hexdigest() != RESULT_SHA:
        sys.exit('STOP: need the exact original and verified repair files.')
    text = Path(__file__).with_name('offline.template.html').read_text(encoding='utf-8')
    for key, value in {'PATCH': patch_ranges(src, dest), 'INPUT': VENDOR_SHA,
                       'OUTPUT': RESULT_SHA, 'APP': APP_SHA}.items():
        text = text.replace('{{' + key + '}}', value)
    with Path(sys.argv[3]).open('x', encoding='utf-8', newline='\n') as f:
        f.write(text)


if __name__ == '__main__':
    main()
