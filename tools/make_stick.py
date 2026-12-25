#!/usr/bin/env python3
"""Build a stick image for the rescue file: MBR, one FAT32 partition, three files that lie in one piece each, in this order:
  ISPBOOOT.BIN   the repair file
  FIXLOG.TXT     16 log slots of 64 KB, filled in by the unit (plain text)
  FIXDATA.BIN    copies of the unit's own small partitions and, after a failed repair, what was read back
The unit writes into the sectors of the last two files directly. Boot sector, FAT and directory are never written in the car.
Positions are fixed (LOG_LBA, DATA_LBA) and checked by the unit: without the marker text at that sector it writes nothing to the stick.
A plain FAT32 stick with nothing but ISPBOOOT.BIN on it works too, the unit then keeps no log.
usage: make_stick.py ISPBOOOT.BIN OUT.img      needs dosfstools and mtools"""
import subprocess, os, struct, sys, tempfile, hashlib
MB, SPC, START, LOG_LBA, DATA_LBA = 4096, 8, 2048, 209392, 211440
SLOTS, SLOT = 16, 0x10000
FREE = b'BMWFIX-7 log slot, still free.\n'.ljust(512, b'\n')
AREAS = [('settings copy 1 (raw flash block)', 0x100, 0x20000), ('settings copy 2 (raw flash block)', 0x200, 0x20000), ('vendordata', 0x300, 0x40000), ('vd_restore', 0x500, 0x40000), ('runtime_cfg', 0x700, 0x100000), ('tcon', 0xF00, 0x20000),
         ('pq', 0x1000, 0x20000), ('vi', 0x1100, 0x20000), ('version_info', 0x1200, 0x40000), ('iop_car', 0x1400, 0x40000), ('iop_sby', 0x1600, 0x40000), ('read-back of spapp. after a failed repair', 0x1800, 0x18B7000)]
DATA_SECTORS = 0xE000
HEAD = ('BMWFIX-7 data area. sector offset, bytes, content:\n' + ''.join(f'{o:x} {n:x} {p}\n' for p, o, n in AREAS)).encode(); assert len(HEAD) <= 1024
HEAD = HEAD.ljust(1024, b'\n')          # the unit checks the first 512 bytes
def files(d):
    open(d + '/FIXLOG.TXT', 'wb').write(FREE.ljust(SLOT, b'\n') * SLOTS); open(d + '/FIXDATA.BIN', 'wb').write(HEAD.ljust(DATA_SECTORS * 512, b'\0')); return [d + '/FIXLOG.TXT', d + '/FIXDATA.BIN']
def make(src, out, mb=MB, spc=SPC, extra=True, label='BMWFIX'):
    sect = mb * 2048; env = dict(os.environ, MTOOLS_SKIP_CHECK='1'); at = f'{out}@@{START * 512}'
    if os.path.exists(out): os.unlink(out)
    with open(out, 'wb') as f:
        f.truncate(sect * 512); mbr = bytearray(512); mbr[446:462] = struct.pack('<B3sB3sII', 0x80, b'\xfe\xff\xff', 0x0c, b'\xfe\xff\xff', START, sect - START); mbr[510:512] = b'\x55\xaa'; f.write(mbr)
    subprocess.run(['mkfs.fat', '-F', '32', '-s', str(spc), '-n', label, '--offset', str(START), out, str((sect - START) // 2)], check=True, stdout=subprocess.DEVNULL)
    with tempfile.TemporaryDirectory() as d:
        for p, n in [(src, 'ISPBOOOT.BIN')] + ([(x, os.path.basename(x)) for x in files(d)] if extra else []): subprocess.run(['mcopy', '-i', at, p, '::' + n], check=True, env=env)
    if mb == MB and spc == SPC and extra: check(src, out)
    return out
def check(src, out):
    with open(out, 'rb') as f:
        rd = lambda lba, n: (f.seek(lba * 512), f.read(n))[1]; b = rd(START, 512); res, nf, fsz = struct.unpack('<H', b[14:16])[0], b[16], struct.unpack('<I', b[36:40])[0]; fat = rd(START + res, fsz * 512); data = START + res + nf * fsz
        at = {}; d = rd(data, SPC * 512)
        for i in range(0, len(d), 32):
            e = d[i:i + 32]
            if e[0] in (0, 0xe5) or e[11] & 8: continue
            c = struct.unpack('<H', e[20:22])[0] << 16 | struct.unpack('<H', e[26:28])[0]; z = struct.unpack('<I', e[28:32])[0]; n = -(-z // (SPC * 512))
            assert all(struct.unpack_from('<I', fat, 4 * (c + k))[0] == (c + k + 1 if k < n - 1 else 0x0fffffff) for k in range(n)), 'file is not in one piece'
            at[e[:11].decode()] = (data + (c - 2) * SPC, z)
        assert list(at) == ['ISPBOOOTBIN', 'FIXLOG  TXT', 'FIXDATA BIN'] and at['FIXLOG  TXT'] == (LOG_LBA, SLOTS * SLOT) and at['FIXDATA BIN'] == (DATA_LBA, DATA_SECTORS * 512), at
        s = open(src, 'rb').read(); assert rd(at['ISPBOOOTBIN'][0], at['ISPBOOOTBIN'][1]) == s; assert rd(LOG_LBA, 512) == FREE and rd(DATA_LBA, 1024) == HEAD
    return at
RESCUE = 'b4846c21115b04816e3cd449452e39d340af92f84ebe7ab6a5fbb82bc990b795'     # the only file that belongs on this stick
if __name__ == '__main__':
    if len(sys.argv) != 3: sys.exit(__doc__)
    if hashlib.sha256(open(sys.argv[1], 'rb').read()).hexdigest() != RESCUE: sys.exit('STOP: this is not the rescue file made by build_rescue.py. No image written.')
    try: make(sys.argv[1], sys.argv[2]); at = check(sys.argv[1], sys.argv[2])
    except BaseException:
        if os.path.exists(sys.argv[2]): os.unlink(sys.argv[2])
        raise
    print(sys.argv[2], at)
