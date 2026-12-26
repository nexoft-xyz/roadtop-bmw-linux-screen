"""Check an independently built image against both original files and the release manifest."""
from hashlib import sha256
from pathlib import Path
import sys
import zlib
import struct
from build_rescue import (APP_SHA, VENDOR_SHA, RESULT_SHA, PACK_SHA, OFF_MAIN,
                          OFF_SPAPP, PAY, UB_OFF, LOGO, LOGO_LEN, MAIN_MAX)
from gemini_pack import parse


def require(condition, label):
    if not condition:
        raise SystemExit('FAIL: ' + label)


def check_script(data, offset):
    header = bytearray(data[offset:offset+64])
    magic, crc, _, size, _, _, payload_crc = struct.unpack_from('>7I', header)
    header[4:8] = bytes(4)
    require(magic == 0x27051956 and zlib.crc32(header) == crc, 'script header')
    body = data[offset+64:offset+64+size]
    require(zlib.crc32(body) == payload_crc, 'script data')
    return body[8:].decode('ascii')


def main():
    if len(sys.argv) != 4:
        sys.exit('Usage: check_build.py FACTORY_ISP UPDATE_PACK RESULT')
    factory, pack, output = map(Path, sys.argv[1:])
    src = factory.read_bytes()
    out = output.read_bytes()
    require(sha256(src).hexdigest() == VENDOR_SHA, 'unknown factory input')
    require(sha256(pack.read_bytes()).hexdigest() == PACK_SHA, 'unknown update pack')
    require(len(out) == 97765376 and sha256(out).hexdigest() == RESULT_SHA, 'output identity')
    data, parts, _, _ = parse(pack)
    app = b''.join(data[p:p+n] for p, n in parts['spapp.'])
    require(len(app) == PAY and sha256(app).hexdigest() == APP_SHA, 'update application')
    require(out[OFF_SPAPP:OFF_SPAPP+PAY] == src[OFF_SPAPP:OFF_SPAPP+PAY] == app, 'stock application')
    end = UB_OFF + 64 + struct.unpack_from('>I', src, UB_OFF + 12)[0]
    for lo, hi in [(0, UB_OFF), (end, 0x100020), (0x100800, LOGO),
                   (LOGO + LOGO_LEN, OFF_MAIN), (OFF_MAIN + MAIN_MAX, len(src))]:
        require(src[lo:hi] == out[lo:hi], 'unexpected change at or after ' + hex(lo))
    init, main_script = [check_script(out, addr) for addr in [0x100020, OFF_MAIN]]
    require('S7-STOCK-1' in init and 'S7-STOCK-1' in main_script, 'wrong version')
    for command in ('usb write', 'nand scrub', 'saveenv', 'nand erase.part'):
        require(command not in init + main_script, 'unexpected command ' + command)
    for command in ('nand erase.spread spapp.', 'nand write 0x4000000 spapp.'):
        require(main_script.count(command) == 1, 'unexpected write target')
    print('PASS: image hash, both stock payloads, change boundaries, script CRCs and targets')


if __name__ == '__main__':
    main()
