#!/usr/bin/env python3
"""Build a guarded USB recovery image with the original 3.0.8 application.
Usage: python3 tools/build_rescue.py stock/ISPBOOOT.BIN stock/GEMINI_PACK.BIN build/ISPBOOOT.BIN
Never copy the factory input to the stick. It erases the entire chip.
The stock variant has been tested in emulation only."""
import sys, os, struct, zlib, hashlib, lzma
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
from gemini_pack import parse
from pathlib import Path
if not __debug__:
    sys.exit("Checks disabled by -O or PYTHONOPTIMIZE. Use ordinary Python.")
md5 = lambda d: hashlib.md5(d).hexdigest()
TAG = 'S7-STOCK-1'
VENDOR_SHA = '3c459758ac70caee4048d6ebeed4ffbc6ffbb9a0a071d7beed955030e4869964'
PACK_SHA = 'ec071709da03a97b48a68af55d25e4cb44603c3432005091ac5d61937c432522'
RESULT_SHA = '8af8fdc1621150cfbc793738c1c23daefef25667ffd7e6fdc3d04fcfe824e21e'
APP_SHA = 'cf1bc54278ecc9d4e0ded5e0a3af7ab22785977b11dde9547bd78a2101596dbb'
# Known page hashes help locate a partition on a chip with bad blocks.
KNOWN = [('01ca198bd1b7a263653eee8df82bcad3', 'failed'), ('7d55eb850cafcf6f347c31bf39a6dbef', 'prior')]
UB_OFF, UB_BASE = 0x10000, 0xF00040
OFF_SPAPP, OFF_MAIN, MAIN_MAX, PAY = 0x3533800, 0x5CA7C00, 0xB800, 0x18B7000
BLK, SDK_BLOCKS, APP_BLOCKS, PAY_BLOCKS = 0x20000, 384, 216, 198      # good blocks that the maker's recovery gives to spsdk. and spapp., and blocks the payload needs
# The stock SquashFS fills the last 4 KiB block. Compare every byte, including its tail.
USED = PAY
RAM_MAIN, RAM_LOG, RAM_W, RAM_PEEK, RAM_BASE, RAM_PAYLOAD, RAM_BACK, RAM_CHUNK = 0x3800000, 0x3900000, 0x3A00000, 0x3A10000, 0x3A20000, 0x4000000, 0x6000000, 0x1000040
PIC_OFF, PIC_LEN, LOGO, LOGO_LEN, RAM_LOGO = 0x5331C00, 0x559400, 0x5344800, 0x546800, 0x2803000      # panel settings and the three pictures in the vendor file
# --- flash write guard (rescue/guard.s, assembled for this address; the bytes are repeated here so the builder needs no assembler)
CAVE, WORDS = 0xF034AC, 0xF036E0          # code inside the vendor's flash benchmark ("ssnand"), which is disabled; six words used by guard and script
GUARD = bytes.fromhex(open(H + '/rescue/guard.hex').read())
G_DMA, G_EXEC, G_ERASE = CAVE, CAVE + 0xC, CAVE + 0x18
def b_to(at, to, link): return struct.pack('<I', (0xEB000000 if link else 0xEA000000) | (((to - at - 8) >> 2) & 0xFFFFFF))
CODE = [  # address, vendor instruction, new instruction, why
    (0xF0425C, b_to(0xF0425C, 0xF03708, True), b_to(0xF0425C, G_DMA, True), 'program (raw): through the guard'),
    (0xF04780, b_to(0xF04780, 0xF03708, True), b_to(0xF04780, G_DMA, True), 'program (with ECC): through the guard'),
    (0xF04510, b_to(0xF04510, 0xF03784, True), b_to(0xF04510, G_EXEC, True), 'program execute: through the guard'),
    (0xF04B34, b_to(0xF04B34, 0xF03784, True), b_to(0xF04B34, G_ERASE, True), 'block erase: through the guard'),
    (0xF04180, struct.pack('<I', 0x1A000000 | ((0xF04290 - 0xF04180 - 8) >> 2)), struct.pack('<I', 0x1A000000 | ((0xF04528 - 0xF04180 - 8) >> 2)), 'raw program without DMA (never selected by the driver): returns an error, it would bypass the guard'),
    (0xF36728, struct.pack('<I', 0x1A000000 | ((0xF367B0 - 0xF36728 - 8) >> 2)), struct.pack('<I', 0x1A000000 | ((0xF36700 - 0xF36728 - 8) & 0x3FFFFFF) >> 2), 'erase loop: a failed erase ends the command with an error (the maker prints a message and goes on)'),
    (0xF02474, struct.pack('<2I', 0xE3520001, 0xE92D4DF0), struct.pack('<2I', 0xE3A00001, 0xE12FFF1E), '"ssnand" test command: returns at once, its body holds the guard')]
# --- five pointers in U-Boot's literal pools: address, vendor target, new target, what it did there
PTR = [(0xF2EEA0, b'nand scrub.chip -y', b'true', 'picture routine: whole-chip scrub when a picture is not loaded'),
       (0xF10C04, b'nand scrub.chip -y', b'true', 'partition parser: whole-chip scrub when the map does not fit'),
       (0xF1C120, b'ispsp markbad4bcherr', b'true', 'after a failed recovery: erases block 0 (boot header)'),
       (0xF21AF0, b'saveenv', b'true', 'after a finished recovery: rewrites the settings block'),
       (0xF06818, b'nand erase.part %s', b'false', 'display start: repair of vendordata / vd_restore')]
CHECK = [(0xF00400, WORDS), (WORDS + 0x20, 0xF4AE00)]     # U-Boot code compared by the init script before anything else. From 0xF00400: U-Boot itself stores its interrupt stack address at 0xF00080
PART_SIZES = 'uboot2_1Menv_512Kenv_redund_512Kecos_4Mkernel_4608Krootfs._5Mopt._384Kspsdk._48Mspapp._27Mnvm_8Mpq_128Klogo_6Mtcon_128Kiop_car_256Kiop_sby_256Kruntime_cfg_1Mvi_128Kisp_logo_7680Kvendordata_256Kpat_logo_3Mversion_info_256Kvd_restore_256Kanm_logo_128Kpic_1920K'
TRAILER = (TAG + ' repair file for the Road Top 10.25" BMW NBT screen. It rewrites only the application partition (spapp.) with the stock 3.0.8 application.\n'
           'The vendor file with the same name is exactly 97,699,840 bytes long and ERASES THE WHOLE CHIP. Never put that one on a stick.\n').encode()
def sum32(d): return sum(struct.unpack('<%dI' % (len(d) // 4), d)) & 0xffffffff
def seal(hdr, body):
    h = bytearray(hdr); h[24:28] = struct.pack('>I', sum32(body)); h[4:8] = b'\0' * 4; h[4:8] = struct.pack('>I', sum32(bytes(h))); return bytes(h)
def uscript(name, text, t=0x6B2D0000):
    b = text.encode('ascii'); d = struct.pack('>II', len(b), 0) + b
    h = struct.pack('>7I4B32s', 0x27051956, 0, t, len(d), 0, 0, zlib.crc32(d), 5, 2, 6, 0, name.encode().ljust(32, b'\0'))
    return h[:4] + struct.pack('>I', zlib.crc32(h)) + h[8:] + d
def main_script(chunks, whole, spsdk0, tag, addrs, known, pic, shown):
    """Read the stick, check the map, compare, restrict writes, then read back."""
    L = []; a = L.append; lst = lambda *n: ' '.join('%x' % x for x in n)
    def bar(w, v): a('if test "$fix_pic" = 1 ; then'); a(f'ispsp progress {w:#x} {v:#x}'); a('fi')      # the maker's picture and bar: (w + v) / (2 * size). It must only ever grow, to at most 100 %
    a(f'echo ==== {tag} main ====')
    a(f'mw.l {WORDS:#x} 0x0 0x2')                                # window closed (it already is: the words are 0 in the file)
    a(f'env export -c {RAM_LOG:#x}'); a(f'env import -d -c {RAM_LOG:#x} 0x10004')      # rebuild U-Boot's variable table with its largest size (512). The one made at start has room for about 80 names
    def start():     # start values; set again after the unit's stored settings are loaded, so that nothing stored there can steer this script
        a(f'setenv fix_tag {tag}'); a('setenv fix_state start')
        for v, d in (('try', '0'), ('v', 'none'), ('w', ''), ('start', 'none'), ('before', 'none'), ('mp', 'none'), ('r', 'none'), ('lo', '0'), ('hi', '0'), ('d1', 'none'), ('d2', 'none'), ('ok1', 'no'), ('ok2', 'no')): a(f'setenv fix_{v} {d}'.rstrip())
        for v in ('isp_all_or_update_done', 'isp_force_to_abort', 'isp_in_progress'): a(f'setenv {v}')
        a('setenv isp_main_storage nand'); a(f'setenv isp_ram_addr {RAM_CHUNK:#x}'); a(f'setenv isp_size_total {PAY:#x}')
    start()
    # Read-only USB media. Do not copy any settings from the unit to the stick.
    # the maker's "updating" picture, at the place where the maker's own recovery shows it: before anything is written
    for v, x in (('isp_RTCFG_offset', 0x5340800), ('isp_RTCFG_size', 0x3C00), ('isp_tcon_offset', 0x5331C00), ('isp_tcon_size', 0xB400), ('isp_logo_offset', 0x5344800), ('isp_logo_size', 0x546800), ('version_info_offset', 0x5AE4C00), ('version_info_size', 0x400)): a(f'setenv {v}_in_ISPBOOOT {x:#x}')
    a('setenv fix_pic 0'); a('for t in 1 2 3 ; do'); a('if test "$fix_pic" = 0 ; then'); a(f'mw.l {RAM_BACK:#x} 0xa5a5a5a5 {PIC_LEN // 4:#x}'); a(f'if fatload $isp_if $isp_dev {RAM_BACK:#x} /ISPBOOOT.BIN {PIC_LEN:#x} {PIC_OFF:#x} ; then'); a(f'md5sum {RAM_BACK:#x} {PIC_LEN:#x} fix_m')
    a(f'if test "$fix_m" = {pic} ; then'); a('setenv fix_pic 1'); a('fi'); a('fi'); a('fi'); a('done'); bar(0, 0)     # panel settings and pictures are readable: only then the display code may use them
    # the display code reads the pictures from the stick a second time and does not notice an error. What it holds now must be the picture file, else the repair would run with a dark screen
    a('if test "$fix_pic" = 1 ; then'); a(f'md5sum {RAM_LOGO:#x} {LOGO_LEN:#x} fix_m'); a(f'if test "$fix_m" != {shown} ; then'); a('setenv fix_pic 0'); a('fi'); a('fi')
    # 1 payload into memory, every chunk checked, up to 3 reads each
    a('echo; echo step 1: read the stock application into memory'); a('setenv fix_bad no'); a('if test "$fix_pic" != 1 ; then'); a('setenv fix_bad pictures'); a('fi'); a(f'mw.l {RAM_PAYLOAD:#x} 0xa5a5a5a5 {PAY // 4:#x}')
    for i, (off, ln, m) in enumerate(chunks):
        a('setenv fix_c no'); a('for t in 1 2 3 ; do'); a('if test "$fix_c" != ok ; then')
        a(f'if fatload $isp_if $isp_dev {addrs[i]:#x} /ISPBOOOT.BIN {ln:#x} {off:#x} ; then'); a(f'md5sum {addrs[i]:#x} {ln:#x} fix_m')
        a(f'if test "$fix_m" = {m} ; then'); a('setenv fix_c ok'); a('fi'); a('fi'); a('fi'); a('done')
        a('if test "$fix_c" != ok ; then'); a(f'setenv fix_bad chunk{i}'); a('fi')
    a('if test "$fix_bad" != no ; then'); a('setenv fix_state E1_usb_read'); a('else'); bar(PAY // 4, 0); a('fi')
    # 2 this unit's own settings block (CRC checked). Every valid copy must name the same partitions. What has to survive the import is kept in memory, not in variables
    a('setenv fix_env no'); a('if test "$fix_state" = start ; then'); a('echo; echo step 2: find the settings block')
    a(f'mw.l {RAM_W:#x} 0x0 0x2000'); a(f'mw.l {RAM_W + 0x28:#x} $fix_pic'); a(f'env export -c {RAM_BASE:#x}')
    a('for o in ' + lst(*range(0x200000, 0xC80000, 0x20000)) + ' ; do')
    a(f'mw.b {RAM_CHUNK:#x} 0x00 0x10800'); a(f'nand read {RAM_CHUNK:#x} $o 0x10800 || nand read {RAM_CHUNK:#x} $o 0x10800 || nand read {RAM_CHUNK:#x} $o 0x10800')
    a(f'if env import -d -c {RAM_CHUNK:#x} 0x10004 ; then'); a('setenv o')
    # a copy counts only where it starts. At the address of a bad block the read slides on to the next good block and would show the copy behind it a second time
    a('setenv isp_find_area_end'); a(f'ispsp find_area $o {BLK:x}'); a('setexpr fix_y $isp_find_area_end - $o'); a(f'if test "$fix_y" = {BLK:x} ; then'); a(f'setexpr fix_x *{RAM_W + 0x30:#x} + 0')
    a('if test "$fix_x" = 0 ; then'); a(f'env export -t {RAM_W + 0x1000:#x} mtdids mtdparts part_sizes'); a(f'mw.l {RAM_W + 0x34:#x} 0x$o')     # the copy that the unit's own boot code uses (0xf0ea88)
    a('else'); a(f'mw.l {RAM_W + 0x3000:#x} 0x0 0x800'); a(f'env export -t {RAM_W + 0x3000:#x} mtdids mtdparts part_sizes'); a(f'mw.l {RAM_W + 0x38:#x} 0x$o')
    a(f'if cmp.l {RAM_W + 0x1000:#x} {RAM_W + 0x3000:#x} 0x800 ; then'); a('true'); a('else'); a(f'mw.l {RAM_W + 0x3C:#x} 0x1'); a('fi'); a('fi')
    a(f'setexpr fix_x *{RAM_W + 0x30:#x} + 1'); a(f'mw.l {RAM_W + 0x30:#x} 0x$fix_x'); a('fi'); a('fi'); a('done')
    a(f'env import -d -c {RAM_BASE:#x} 0x10004')
    for v in ('mtdparts', 'part_sizes'): a(f'setenv {v}')
    a(f'env import -t {RAM_W + 0x1000:#x} 0x2000')
    start(); a('setenv fix_stage settings')
    for v, o in (('pic', 0x28), ('copies', 0x30), ('env', 0x34), ('env2', 0x38), ('differ', 0x3C)): a(f'setexpr fix_{v} *{RAM_W + o:#x} + 0')
    a('if test "$fix_copies" = 0 ; then'); a('setenv fix_env no'); a('setenv fix_state E2_no_env'); a('elif test "$fix_differ" != 0 ; then'); a('setenv fix_state E3_copies')
    a(f'elif test "$part_sizes" = {PART_SIZES} ; then'); a('setenv fix_state map'); a('else'); a('setenv fix_state E3_part_sizes'); a('fi'); a('fi')
    # 3 the real addresses. Sizes: vendor size plus whole blocks. Content: spsdk. starts with the 3.0.8 content. Count: exactly the vendor's number of good blocks between the starts of spsdk., spapp. and nvm
    a('if test "$fix_state" = map ; then'); a('echo; echo step 3: check the map'); a(f'mw.l {RAM_W:#x} 0x0 0x3')
    for i, p in enumerate(('spsdk.', 'spapp.', 'nvm')): a(f'nand getaddr {p} {RAM_W + 4 * i:#x}'); a(f'setexpr fix_a{i + 1} *{RAM_W + 4 * i:#x} + 0')
    a('setexpr fix_s1 $fix_a2 - $fix_a1'); a('setexpr fix_s2 $fix_a3 - $fix_a2')
    for v, n in (('s1', 48 << 20), ('s2', 27 << 20)):
        a(f'setenv fix_{v}ok no'); a('for s in ' + lst(*(n + k * BLK for k in range(17))) + ' ; do'); a(f'if test "$fix_{v}" = $s ; then'); a(f'setenv fix_{v}ok yes'); a('fi'); a('done')
    a('if test "$fix_s1ok$fix_s2ok" = yesyes ; then'); a('setenv fix_m none'); a('for t in 1 2 3 ; do'); a(f'if test "$fix_m" != {spsdk0} ; then'); a(f'mw.l {RAM_CHUNK:#x} 0xa5a5a5a5 0x80000')
    a(f'if nand read {RAM_CHUNK:#x} spsdk. 0x200000 ; then'); a(f'md5sum {RAM_CHUNK:#x} 0x200000 fix_m'); a('fi'); a('fi'); a('done')
    a(f'if test "$fix_m" = {spsdk0} ; then'); a('setenv fix_state count'); a('else'); a('setenv fix_state E4_spsdk'); a('fi')
    a('else'); a('setenv fix_state E3_map'); a('fi'); a('fi')
    a('if test "$fix_state" = count ; then')     # the maker's own block counter (ispsp find_area, reads only the bad-block table): address right after the n-th good block from a start address
    for v, p, n in (('e1', 1, SDK_BLOCKS + 1), ('e2', 2, 1), ('e3', 2, APP_BLOCKS + 1), ('e4', 3, 1), ('e5', 2, PAY_BLOCKS)): a('setenv isp_find_area_end'); a(f'ispsp find_area $fix_a{p} {n * BLK:x}'); a(f'setenv fix_{v} $isp_find_area_end')
    a('setexpr fix_d1 $fix_e1 - $fix_e2'); a('setexpr fix_d2 $fix_e3 - $fix_e4')
    a('for s in ' + lst(*(k * BLK for k in range(1, 17))) + ' ; do'); a('if test "$fix_d1" = $s ; then'); a('setenv fix_ok1 near'); a('fi'); a('done'); a('if test "$fix_d1" = 0 ; then'); a('setenv fix_ok1 exact'); a('fi')
    a('for s in ' + lst(*(k * BLK for k in range(APP_BLOCKS - PAY_BLOCKS + 1))) + ' ; do'); a('if test "$fix_d2" = $s ; then'); a('setenv fix_ok2 yes'); a('fi'); a('done')
    # what stands at the start of spapp. now: a known version, blank flash (an earlier erase was cut), or unknown
    a('setenv fix_start unknown'); a('for t in 1 2 3 ; do'); a('if test "$fix_start" = unknown ; then'); a(f'mw.l {RAM_CHUNK:#x} 0xa5a5a5a5 0x8000'); a(f'nand read {RAM_CHUNK:#x} spapp. 0x20000'); a(f'md5sum {RAM_CHUNK:#x} 0x800 fix_before')
    for m, name in known: a(f'if test "$fix_before" = {m} ; then'); a(f'setenv fix_start {name}'); a('fi')
    a(f'md5sum {RAM_CHUNK:#x} 0x20000 fix_m'); a(f'if test "$fix_m" = {md5(bytes([0xff]) * 0x20000)} ; then'); a('setenv fix_start blank'); a('fi'); a('fi'); a('done')
    a('if test "$fix_ok2" != yes ; then'); a('setenv fix_state E3_count'); a('elif test "$fix_ok1" = no ; then'); a('setenv fix_state E3_count'); a('elif test "$fix_ok1$fix_start" = nearunknown ; then'); a('setenv fix_state E3_start')
    # the unit boots with the first readable copy of its map. If only one copy could be read now, it may be the older one: then only an exact block count is accepted, 'near' is not
    a('elif test "$fix_ok1$fix_copies" = near1 ; then'); a('setenv fix_state E3_single')
    a('else'); a('setenv fix_state ready'); a('setexpr fix_lo $fix_a2 / 800'); a('setexpr fix_hi $fix_e5 / 800'); a('setenv fix_end none'); bar(PAY // 4, 0); a('fi'); a('fi')
    # Demand two identical, successful reads of different content before any erase.
    a('if test "$fix_state" = ready ; then')
    a('for t in 0 0 0 0 1 0 0 0 2 0 0 0 ; do'); a('if test "$t$fix_v" = 0differs ; then'); a('true'); a('elif test "$fix_state" = ready ; then')
    a('if test "$t" != 0 ; then')
    # There are no spare padding blocks in this image. If a repeatable comparison
    # is impossible, stop rather than guessing whether the last write finished.
    a(f'setexpr fix_refused *{WORDS + 12:#x} + 0')
    a('if test "$fix_v" != differs ; then'); a('setenv fix_state E6_weak')
    a('elif test "$fix_refused" != 0 ; then'); a('setenv fix_state E8_table'); a('else')
    a('echo; echo step 4: write spapp., round $t'); a('setenv fix_try $t'); a('setenv fix_mp none'); a('setenv fix_stage writing$t')
    a(f'md5sum {RAM_PAYLOAD:#x} {PAY:#x} fix_m'); a(f'if test "$fix_m" != {whole} ; then'); a('setenv fix_state E7_ram'); a('setenv fix_r ram'); a('else')
    a('setenv fix_r erase_failed'); a(f'mw.l {WORDS:#x} 0x$fix_lo'); a(f'mw.l {WORDS + 4:#x} 0x$fix_hi')
    a(f'if nand erase.spread spapp. {PAY:#x} ; then'); a('setenv fix_r write_failed'); a(f'if nand write {RAM_PAYLOAD:#x} spapp. {PAY:#x} ; then'); a('setenv fix_r ok'); a('fi'); a('fi'); a(f'mw.l {WORDS:#x} 0x0 0x2'); a('fi')
    a('setenv fix_w $fix_w $t:$fix_r'); a('if test "$t" = 1 ; then'); bar(PAY // 2, 0); a('fi'); a('fi'); a('fi')
    a('if test "$fix_state" = ready ; then')
    a('echo; echo step 5: read back and compare, round $t'); a('setenv fix_v readerror'); a(f'mw.l {RAM_BACK:#x} 0xa5a5a5a5 {USED // 4:#x}')
    a(f'if nand read {RAM_BACK:#x} spapp. {USED:#x} ; then'); a(f'md5sum {RAM_BACK:#x} {USED:#x} fix_m')
    a(f'if test "$fix_m" = {whole} ; then'); a('setenv fix_v ok'); a('setenv fix_state good'); a('elif test "$fix_m" = "$fix_mp" ; then'); a('setenv fix_v differs'); a('else'); a('setenv fix_v unstable'); a('fi'); a('setenv fix_mp $fix_m')
    a('fi'); a('fi'); a('fi'); a('done')
    a(f'mw.l {WORDS:#x} 0x0 0x2'); a('if test "$fix_state" = ready ; then'); a('setenv fix_state E5_verify'); a('fi'); a('fi')
    a('if test "$fix_state$fix_try" = good0 ; then'); bar(PAY // 2, PAY); a('elif test "$fix_state" = good ; then'); bar(0, PAY); a('fi')
    # Flash work is over. Keep the USB stick read-only.
    a('echo; echo ==== result: $fix_state ====')
    # 6 repaired in this run: restart, the unit starts the original application. Nothing to repair: OK picture. Refused or failed: failed picture. Both pictures stay
    a('if test "$fix_state" = good ; then'); a('if test "$fix_try" != 0 ; then'); a('echo repaired, restart'); a('reset'); a('fi'); a('setenv isp_all_or_update_done 0x01'); a('elif test "$fix_pic" != 1 ; then'); a('echo no picture, restart'); a('reset'); a('else'); a('setenv isp_force_to_abort yes'); a('fi')
    return '\n'.join(L) + '\n'
def init_script(tag, main, sums):
    c = [f'echo ==== {tag} init ====']
    for i, (s, e) in enumerate(CHECK): c.append(f'md5sum {s:#x} {e - s:#x} fix_u{i}')
    c += [f'if test "$fix_u0$fix_u1" != {sums[0]}{sums[1]} ; then', 'echo not the repair boot code, restart', 'reset', 'fi',
          'setenv isp_main_storage nand', 'setenv fix_ld no', 'for t in 1 2 3 ; do', 'if test "$fix_ld" != ok ; then',
          f'if fatload $isp_if $isp_dev {RAM_MAIN:#x} /ISPBOOOT.BIN {len(main):#x} {OFF_MAIN:#x} ; then', f'md5sum {RAM_MAIN:#x} {len(main):#x} fix_m',
          f'if test "$fix_m" = {md5(main)} ; then', 'setenv fix_ld ok', 'fi', 'fi', 'fi', 'done', 'if test "$fix_ld" = ok ; then', f'source {RAM_MAIN:#x}', 'else', 'echo main script unreadable', 'fi']
    return '\n'.join(c) + '\n'
def patch_uboot(src, code=True, ptr=True):
    n = struct.unpack('>I', src[UB_OFF + 12:UB_OFF + 16])[0]; hdr = src[UB_OFF:UB_OFF + 64]; body = bytearray(src[UB_OFF + 64:UB_OFF + 64 + n]); o = lambda a: a - UB_BASE
    assert seal(hdr, bytes(body)) == hdr, 'my checksum does not reproduce the vendor header'
    rel = {struct.unpack('<I', body[i:i + 4])[0] for i in range(0, n - 7, 4) if body[i + 4:i + 8] == b'\x17\0\0\0'}     # words that U-Boot adjusts when it moves itself
    touched = []
    if code:
        assert not [x for x in rel if CAVE <= x < WORDS + 0x20], 'relocated word inside the guard'; assert CAVE + len(GUARD) <= WORDS
        body[o(CAVE):o(CAVE) + len(GUARD)] = GUARD; body[o(WORDS):o(WORDS) + 0x20] = b'\0' * 0x20; touched += [(CAVE, len(GUARD)), (WORDS, 0x20)]
        for a, old, new, _ in CODE: assert body[o(a):o(a) + len(old)] == old, hex(a); assert a not in rel; body[o(a):o(a) + len(new)] = new; touched.append((a, len(new)))
    if ptr:
        for a, old, new, _ in PTR:
            v = struct.unpack('<I', body[o(a):o(a) + 4])[0]; assert bytes(body[o(v):o(v) + len(old)]) == old and a in rel, hex(a)
            body[o(a):o(a) + 4] = struct.pack('<I', body.index(b'\0' + new + b'\0') + 1 + UB_BASE); touched.append((a, 4))
    return seal(hdr, bytes(body)), bytes(body), touched
def build(vendor, pack):
    src = Path(vendor).read_bytes()
    if hashlib.sha256(src).hexdigest() != VENDOR_SHA:
        raise ValueError('Wrong factory file. Expected the original S7-LT 3.0.8 ISPBOOOT.BIN')
    if hashlib.sha256(Path(pack).read_bytes()).hexdigest() != PACK_SHA:
        raise ValueError('Wrong update file. Expected the original S7-LT 3.0.8 GEMINI_PACK.BIN')
    b = bytearray(src)
    hdr, body, _ = patch_uboot(src)
    b[UB_OFF:UB_OFF + 64 + len(body)] = hdr + body
    sums = [md5(body[s - UB_BASE:e - UB_BASE]) for s, e in CHECK]
    # The factory image already contains the required app. Do not replace it.
    pk, parts, md, _ = parse(pack)
    chunks, addrs = [], []
    offset = 0
    assert len(parts['spapp.']) == len(md['spapp.']) == 13
    for (po, ln), m in zip(parts['spapp.'], md['spapp.']):
        d = pk[po:po + ln]
        assert md5(d) == m and d == src[OFF_SPAPP + offset:OFF_SPAPP + offset + ln]
        chunks.append((OFF_SPAPP + offset, ln, m))
        addrs.append(RAM_PAYLOAD + offset)
        offset += ln
    pay = src[OFF_SPAPP:OFF_SPAPP + PAY]
    assert offset == PAY and RAM_PAYLOAD + PAY <= RAM_BACK
    assert hashlib.sha256(pay).hexdigest() == APP_SHA
    assert pay[:4] == b'hsqs' and struct.unpack_from('<Q', pay, 40)[0] == 0x18b6068
    known = [(md5(pay[:0x800]), 'stock')] + KNOWN
    assert len({m for m, _ in known}) == 3
    # own pictures instead of the maker's ("Updating...", "Burn success, welcome!", "Burn failed, please try again!"): same place, size, header and type
    pics = lzma.decompress(open(H + '/rescue/pictures.xz', 'rb').read()); k = 0
    for i, name in enumerate((b'isp_ok.bin', b'isp_begin.bin', b'isp_failed.bin')):
        e = b[LOGO + 16 + 32 * i:LOGO + 48 + 32 * i]; z, po = struct.unpack('<II', e[24:32]); assert e[:24].rstrip(b'\0') == name and pics[k:k + 32] == b[LOGO + po:LOGO + po + 32]; b[LOGO + po:LOGO + po + z] = pics[k:k + z]; k += z
    assert k == len(pics) and len(b) == len(src)
    text = main_script(chunks, md5(pay), md['spsdk.'][0], TAG, addrs, known, md5(b[PIC_OFF:PIC_OFF + PIC_LEN]), md5(b[LOGO:LOGO + LOGO_LEN]))
    main = uscript('BMWFIX main', text); assert len(main) <= MAIN_MAX, hex(len(main)); b[OFF_MAIN:OFF_MAIN + MAIN_MAX] = main.ljust(MAIN_MAX, b'\0')
    init = uscript('BMWFIX init', init_script(TAG, main, sums)); assert len(init) <= 0x7E0, hex(len(init)); b[0x100020:0x100800] = init.ljust(0x7E0, b'\0')
    assert len(b) == len(src) and b[OFF_SPAPP:OFF_SPAPP + PAY] == pay
    b += TRAILER.ljust(0x10000, b'\n')
    assert len(b) == 97765376
    return b

def main():
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    out = Path(sys.argv[3])
    if out.exists() or out.is_symlink():
        sys.exit('STOP: output already exists. Use a new path.')
    try:
        data = build(*sys.argv[1:3])
        digest = hashlib.sha256(data).hexdigest()
        if digest != RESULT_SHA:
            sys.exit(f'STOP: unexpected output {digest}. Nothing written.')
        out.parent.mkdir(parents=True, exist_ok=True)
        with out.open('xb') as f:
            f.write(data)
        if hashlib.sha256(out.read_bytes()).hexdigest() != RESULT_SHA:
            sys.exit('STOP: disk verification failed. Do not use this file.')
    except (OSError, ValueError, AssertionError) as exc:
        sys.exit(f'STOP: {exc or "failed image check"}. Do not use the output.')
    print(f'{out}  {len(data)} bytes  SHA-256 {digest}')
    print('Stock 3.0.8 application. Emulator tested only. Check the hash on the USB stick.')

if __name__ == '__main__':
    main()
