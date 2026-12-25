#!/usr/bin/env python3
"""
Build the BMW look v1.0 (GEMINI_PACK.BIN) from the maker's own 3.0.8 package.

No program code is changed. Only pictures and one style sheet inside 5 libraries, and 4 CarPlay
icons, are replaced. Everything else stays byte for byte as the maker built it.

usage: build_ui.py STOCK_ZIP_OR_GEMINI_PACK.BIN OUTPUT_FOLDER       needs Python 3, Pillow, squashfs-tools
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import zipfile
import zlib
from pathlib import Path
from PIL import Image

if not __debug__:
    raise RuntimeError("Python optimized execution (-O / -OO) is forbidden for firmware builds.")

ASSETS = Path(__file__).resolve().parent.parent / 'assets/ui-v1.0'
CAND_A_ASSETS = DOORS_DIR = ASSETS
MKSQUASHFS, UNSQUASHFS = 'mksquashfs', 'unsquashfs'          # tested with squashfs-tools 4.5.1, 4.6.1 and 4.7.5
RESULT_SHA256 = '919522eed35ca30dbc837d8544b8e3ff9963fda60df76a06f1e8c4e3304f0523'

STOCK_PACK_SHA256 = 'ec071709da03a97b48a68af55d25e4cb44603c3432005091ac5d61937c432522'
STOCK_SPAPP_SHA256 = 'ef01d70b22b7568cfe3da19a9d65b3491b0bd570ad325a72b03094426bfe1123'
STOCK_PACK_SIZE = 80_236_544

EXPECTED_SO_SHA256 = {
    'lib/activity/default/libhomelauncher.so': '525b6555f620e5bfa12bd78ea08d7041038211ea20b2994af8de2e2be3d27563',
    'lib/activity/liboriginalcarinterface.so': '2af08aaec4bbd81c7410819adf17b00849e30e96e4dca9693214202bc2209cff',
    'lib/libcomviews.so.1.0.0': 'f8ba2dde07f06149363301f45012b4851bd1264e040763b7a9a4fca45ea4453a',
    'lib/libsetupviews.so.1.0.0': '1df734c2264baa59db43de7468f45e5a13b788f1e357ab75c1ae74831e9a5d15',
    'lib/setupfunc/libbtsettingctrl.so': 'b8e43f3de0a11f997b04f848275f2f5ce721f68b686f40f5d8c04aa02ff8dc33',
}

QRC_LAYOUTS = {
    'lib/activity/default/libhomelauncher.so': (194966, 4580351, 4582577, 66, 63),
    'lib/activity/liboriginalcarinterface.so': (43368, 3525408, 3526590, 26, 24),
    'lib/libcomviews.so.1.0.0': (366804, 5028762, 5039600, 533, 528),
    'lib/libsetupviews.so.1.0.0': (835696, 1518449, 1523591, 136, 133),
    'lib/setupfunc/libbtsettingctrl.so': (137071, 401483, 402503, 31, 28),
}


def must(cond: bool, msg: str) -> None:
    if not cond:
        raise RuntimeError(f"BUILD CHECK FAILED: {msg}")


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def md5_ascii(data: bytes) -> bytes:
    return hashlib.md5(data, usedforsecurity=False).hexdigest().encode('ascii')


def u32(buf: bytes | bytearray, off: int) -> int:
    return struct.unpack_from('>I', buf, off)[0]


def jpeg_baseline_420(data: bytes) -> bool:
    """Confirm JPEG is SOF0 baseline 4:2:0 (2x2, 1x1, 1x1), as in the maker's files."""
    if not (data.startswith(b'\xff\xd8') and data.endswith(b'\xff\xd9')):
        return False
    i = 2
    while i < len(data) - 1:
        if data[i] != 0xFF:
            return False
        mk = data[i + 1]
        if mk in (0xD8, 0xD9):
            i += 2
            continue
        ln = struct.unpack_from('>H', data, i + 2)[0]
        if mk == 0xC2:  # progressive rejected
            return False
        if mk == 0xC0:
            ncomp = data[i + 9]
            samps = [(data[i + 10 + 3 * c + 1] >> 4, data[i + 10 + 3 * c + 1] & 15) for c in range(ncomp)]
            return samps == [(2, 2), (1, 1), (1, 1)]
        i += 2 + ln
    return False


def parse_qrc_tree(blob: bytes, b: int, n: int, t: int, expected_nodes: int, expected_items: int):
    def read_name(off: int) -> str:
        pos = n + off
        ln = struct.unpack_from('>H', blob, pos)[0]
        return blob[pos + 6:pos + 6 + 2 * ln].decode('utf-16-be')

    visited = set()
    items = []

    def walk(idx: int, prefix: str):
        must(idx not in visited, f"QRC cycle at node {idx}")
        visited.add(idx)
        entry_off = t + idx * 14
        name_off, flags = struct.unpack_from('>IH', blob, entry_off)
        name = '' if idx == 0 else read_name(name_off)
        path = f"{prefix}/{name}".lstrip('/')
        if flags & 0x02:
            count, child_off = struct.unpack_from('>II', blob, entry_off + 6)
            for i in range(count):
                walk(child_off + i, path)
        else:
            must(flags in (0, 1), f"unexpected flag {flags} for {path}")
            _, _, data_off = struct.unpack_from('>HHI', blob, entry_off + 6)
            dpos = b + data_off
            dlen = u32(blob, dpos)
            must(dpos + 4 + dlen <= n, f"data out of bounds for {path}")
            raw_stored = blob[dpos + 4:dpos + 4 + dlen]
            if flags == 1:
                ulen = u32(raw_stored, 0)
                uncomp = zlib.decompress(raw_stored[4:])
                must(len(uncomp) == ulen, f"zlib length mismatch for {path}")
            else:
                uncomp = raw_stored
            items.append((data_off, entry_off, path, flags, raw_stored, uncomp))

    walk(0, '')
    must(len(visited) == expected_nodes, f"node count {len(visited)} != {expected_nodes}")
    must(len(items) == expected_items, f"item count {len(items)} != {expected_items}")
    rows = sorted(items, key=lambda r: r[0])
    must(rows[0][0] == 0, "first QRC item must start at offset 0")
    for r1, r2 in zip(rows, rows[1:]):
        must(r1[0] + 4 + len(r1[4]) == r2[0], f"non-contiguous QRC data between {r1[2]} and {r2[2]}")
    must(0 <= n - (b + rows[-1][0] + 4 + len(rows[-1][4])) < 16, "unexpected QRC tail gap")
    return rows


def build_replacement_plan() -> dict[str, dict[str, Path]]:
    return {
        'lib/activity/default/libhomelauncher.so': {
            f'images/bmw/{p.name}': p for p in sorted(CAND_A_ASSETS.glob('bmw_*'))
        },
        'lib/activity/liboriginalcarinterface.so': {
            'images/originalcarinterface_bg.jpg': CAND_A_ASSETS / 'originalcarinterface_bg.jpg',
            'images/doorlocked.png': CAND_A_ASSETS / 'doorlocked.png',
            'images/doorunlocked.png': CAND_A_ASSETS / 'doorunlocked.png',
            'images/seatbeltfastened.png': CAND_A_ASSETS / 'seatbeltfastened.png',
            'images/seatbeltunfastened.png': CAND_A_ASSETS / 'seatbeltunfastened.png',
        },
        'lib/libcomviews.so.1.0.0': {
            'image/common_cardoor_body.png': DOORS_DIR / 'common_cardoor_body.png',
            'image/common_cardoor_front_cover.png': DOORS_DIR / 'common_cardoor_front_cover.png',
            'image/common_cardoor_left_back_door.png': DOORS_DIR / 'common_cardoor_left_back_door.png',
            'image/common_cardoor_left_front_door.png': DOORS_DIR / 'common_cardoor_left_front_door.png',
            'image/common_cardoor_right_back_door.png': DOORS_DIR / 'common_cardoor_right_back_door.png',
            'image/common_cardoor_right_front_door.png': DOORS_DIR / 'common_cardoor_right_front_door.png',
            'image/common_cardoor_tail_door.png': DOORS_DIR / 'common_cardoor_tail_door.png',
            'image/07_yes_btn_n.png': CAND_A_ASSETS / '07_yes_btn_n.png',
            'image/07_yes_btn_d.png': CAND_A_ASSETS / '07_yes_btn_d.png',
            'image/07_no_btn_n.png': CAND_A_ASSETS / '07_no_btn_n.png',
            'image/07_no_btn_d.png': CAND_A_ASSETS / '07_no_btn_d.png',
            'image/vol3.png': CAND_A_ASSETS / 'vol3.png',
            'image/mute.png': CAND_A_ASSETS / 'mute.png',
            'image/hw_01_setup_processbar_handdle.png': CAND_A_ASSETS / 'hw_01_setup_processbar_handdle.png',
            'image/hw_01_sys_volume_background.png': CAND_A_ASSETS / 'hw_01_sys_volume_background.png',
        },
        'lib/libsetupviews.so.1.0.0': {
            'images/02_switch_off.png': CAND_A_ASSETS / '02_switch_off.png',
            'images/02_switch_on.png': CAND_A_ASSETS / '02_switch_on.png',
            'images/02_switch_off_g.png': CAND_A_ASSETS / '02_switch_off_g.png',
            'images/05_prev_n.png': CAND_A_ASSETS / '05_prev_n.png',
            'images/05_prev_d.png': CAND_A_ASSETS / '05_prev_d.png',
            'images/05_prev_g.png': CAND_A_ASSETS / '05_prev_g.png',
            'images/05_next.png': CAND_A_ASSETS / '05_next.png',
            'images/05_next_d.png': CAND_A_ASSETS / '05_next_d.png',
            'images/06_next.png': CAND_A_ASSETS / '06_next.png',
            'images/06_volume_btn_nor.png': CAND_A_ASSETS / '06_volume_btn_nor.png',
            'images/06_volume_btn_d.png': CAND_A_ASSETS / '06_volume_btn_d.png',
            'qss/setupslider.qss': CAND_A_ASSETS / 'setupslider.qss',
        },
        'lib/setupfunc/libbtsettingctrl.so': {
            'images/02_switch_off.png': CAND_A_ASSETS / '02_switch_off.png',
            'images/02_switch_on.png': CAND_A_ASSETS / '02_switch_on.png',
            'images/02_switch_off_g.png': CAND_A_ASSETS / '02_switch_off_g.png',
            'images/05_prev_n.png': CAND_A_ASSETS / '05_prev_n.png',
            'images/05_prev_d.png': CAND_A_ASSETS / '05_prev_d.png',
            'images/05_prev_g.png': CAND_A_ASSETS / '05_prev_g.png',
            'images/05_next.png': CAND_A_ASSETS / '05_next.png',
            'images/05_next_d.png': CAND_A_ASSETS / '05_next_d.png',
            'images/06_next.png': CAND_A_ASSETS / '06_next.png',
            'qss/setupslider.qss': CAND_A_ASSETS / 'setupslider.qss',
        },
    }


def patch_so_qrc(rel: str, orig: bytes, replacements: dict[str, Path]) -> tuple[bytes, dict]:
    b, n, t, num_nodes, num_items = QRC_LAYOUTS[rel]
    rows = parse_qrc_tree(orig, b, n, t, num_nodes, num_items)
    by_path = {r[2]: r for r in rows}
    for path in replacements:
        must(path in by_path, f"Missing target {path} in {rel}")

    new_stored_by_doff: dict[int, bytes] = {}
    new_uncomp_by_path: dict[str, bytes] = {}
    for data_off, entry_off, path, flags, old_stored, old_uncomp in rows:
        if path in replacements:
            src_bytes = replacements[path].read_bytes()
            if path.endswith(('.png', '.jpg')):
                im_old = Image.open(io.BytesIO(old_uncomp))
                im_new = Image.open(io.BytesIO(src_bytes))
                must(
                    (im_old.size, im_old.mode, im_old.format) == (im_new.size, im_new.mode, im_new.format),
                    f"Image spec mismatch on {rel}:{path}: stock={(im_old.size, im_old.mode, im_old.format)} new={(im_new.size, im_new.mode, im_new.format)}",
                )
                if path.endswith('.jpg'):
                    must(jpeg_baseline_420(src_bytes), f"JPEG {rel}:{path} must be SOF0 baseline 4:2:0")
            elif path.endswith('.qss'):
                src_bytes.decode('utf-8')
            stored = (struct.pack('>I', len(src_bytes)) + zlib.compress(src_bytes, 9)) if flags == 1 else src_bytes
            new_stored_by_doff[data_off] = stored
            new_uncomp_by_path[path] = src_bytes
        else:
            new_stored_by_doff[data_off] = old_stored

    modified_doffs = [r[0] for r in rows if r[2] in replacements]
    low = min(modified_doffs)
    high = max(modified_doffs)
    high_row = next(r for r in rows if r[0] == high)
    start = b + low
    end = b + high + 4 + len(high_row[4])
    must(end <= n, f"QRC repacking interval out of bounds in {rel}")

    out = bytearray(orig)
    buf = bytearray()
    for data_off, entry_off, path, flags, old_stored, old_uncomp in rows:
        if low <= data_off <= high:
            new_doff = low + len(buf)
            struct.pack_into('>I', out, entry_off + 10, new_doff)
            payload = new_stored_by_doff[data_off]
            buf += struct.pack('>I', len(payload)) + payload

    slack = (end - start) - len(buf)
    must(slack >= 0, f"Insufficient QRC space in {rel}: need {-slack} more bytes")
    out[start:end] = buf + b'\x00' * slack
    must(len(out) == len(orig), f"ELF size changed in {rel}")

    # Strict full-file non-QRC byte identity check
    check = bytearray(out)
    check[start:end] = orig[start:end]
    for data_off, entry_off, path, flags, old_stored, old_uncomp in rows:
        must(check[entry_off:entry_off + 10] == orig[entry_off:entry_off + 10], f"tree metadata mutated in {rel}:{path}")
        check[entry_off + 10:entry_off + 14] = orig[entry_off + 10:entry_off + 14]
        r_doff = u32(out, entry_off + 10)
        r_dlen = u32(out, b + r_doff)
        r_raw = bytes(out[b + r_doff + 4:b + r_doff + 4 + r_dlen])
        r_flag = struct.unpack_from('>H', out, entry_off + 4)[0]
        must(r_flag == flags, f"compression flag drifted on {rel}:{path}")
        if r_flag == 1:
            r_uncomp = zlib.decompress(r_raw[4:])
            must(len(r_uncomp) == u32(r_raw, 0), f"zlib size prefix mismatch on {rel}:{path}")
        else:
            r_uncomp = r_raw
        expected_uncomp = new_uncomp_by_path.get(path, old_uncomp)
        must(r_uncomp == expected_uncomp, f"Readback mismatch on {rel}:{path}")
    must(bytes(check) == orig, f"Unexpected modification outside QRC data/tree offsets in {rel}")

    meta = {
        'stock_sha256': sha256(orig),
        'patched_sha256': sha256(bytes(out)),
        'size': len(out),
        'qrc_layout': {'data_base': b, 'names_off': n, 'tree_off': t, 'num_nodes': num_nodes, 'num_items': num_items},
        'modified_interval': [start, end],
        'replaced_count': len(replacements),
        'total_items': len(rows),
        'slack_bytes': slack,
        'replaced_paths': sorted(replacements.keys()),
    }
    return bytes(out), meta


def assemble_gemini_pack(stock_pack: bytes, new_spapp: bytes, stock_spapp: bytes) -> bytes:
    count, head = struct.unpack_from('<II', stock_pack, 216)
    must(count + head == len(stock_pack) == STOCK_PACK_SIZE, "envelope size mismatch")
    pos = 3200
    parts = {}
    for key in ['spapp.', 'spsdk.', 'rootfs.', 'kernel', 'uboot2', 'ecos']:
        must(stock_pack[pos:pos + 32].rstrip(b'\0').decode('ascii') == key, f"unexpected part {key}")
        start, length = struct.unpack_from('<II', stock_pack, pos + 68)
        parts[key] = (head + start, head + start + length, pos + 32)
        pos += 128

    a, b, spapp_md5_off = parts['spapp.']
    slot_len = b - a
    end = parts['ecos'][1]
    script_off = end + 64
    script_len = struct.unpack_from('>I', stock_pack, end + 12)[0]
    script_body = stock_pack[script_off:script_off + script_len]
    sums = list(re.finditer(rb'if test "\$md5sum_value" = ([a-f0-9]{32}) ; then', script_body))
    must(len(sums) == 41, f"expected 41 chunk MD5s, found {len(sums)}")
    must(0 < len(new_spapp) <= slot_len, f"new_spapp size {len(new_spapp)} exceeds slot {slot_len}")
    must(stock_pack[a:b] == stock_spapp.ljust(slot_len, b'\0'), "stock spapp mismatch")
    must(struct.unpack_from('<Q', new_spapp, 40)[0] == len(new_spapp), "squashfs bytes_used != file size")

    padded = new_spapp + b'\x00' * (slot_len - len(new_spapp))
    must(len(padded) == slot_len, "padded spapp size mismatch")

    out = bytearray(stock_pack)
    out[a:b] = padded
    must(len(out) == STOCK_PACK_SIZE, "pack size expanded unexpectedly")
    out[spapp_md5_off:spapp_md5_off + 32] = md5_ascii(out[a:b])

    chunk_idx = 0
    for name, (lo, hi, meta_off) in parts.items():
        must(out[meta_off:meta_off + 32] == md5_ascii(out[lo:hi]), f"part MD5 mismatch: {name}")
        for off in range(lo, hi, 2 ** 21):
            lim = min(hi, off + 2 ** 21)
            must(md5_ascii(stock_pack[off:lim]) == sums[chunk_idx].group(1), f"stock chunk {chunk_idx} mismatch")
            tok_off = script_off + sums[chunk_idx].start(1)
            out[tok_off:tok_off + 32] = md5_ascii(out[off:lim])
            chunk_idx += 1
    must(chunk_idx == len(sums) == 41, "chunk loop count mismatch")

    struct.pack_into('>I', out, end + 24, zlib.crc32(out[script_off:script_off + script_len]) & 0xFFFFFFFF)
    struct.pack_into('>I', out, end + 4, 0)
    struct.pack_into('>I', out, end + 4, zlib.crc32(out[end:script_off]) & 0xFFFFFFFF)
    out[234:266] = md5_ascii(out[head:])
    must(len(out) == STOCK_PACK_SIZE, "final pack size mismatch")
    return bytes(out)


def run_mksquashfs(src_dir: Path, out_sq: Path, mkfs_time: int):
    if out_sq.exists():
        out_sq.unlink()
    cmd = [
        str(MKSQUASHFS), str(src_dir), str(out_sq),
        '-noappend', '-comp', 'lzo', '-Xalgorithm', 'lzo1x_999',
        '-Xcompression-level', '9', '-b', '32768', '-no-exports',
        '-all-root', '-processors', '2', '-mkfs-time', str(mkfs_time),
        '-no-progress', '-nopad',
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, check=True)
    return res.stdout


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    os.umask(0o022)
    stock_in, WORK = Path(sys.argv[1]), Path(sys.argv[2]).resolve()
    WORK.mkdir(parents=True, exist_ok=True)
    for sub in ('stock_app', 'themed_app', 'out'):
        p = WORK / sub
        if p.exists():
            shutil.rmtree(p)

    if zipfile.is_zipfile(stock_in):
        with zipfile.ZipFile(stock_in) as zf:
            entries = [i for i in zf.infolist() if Path(i.filename).name == 'GEMINI_PACK.BIN']
            must(len(entries) == 1, "the archive must contain exactly one GEMINI_PACK.BIN")
            stock_pack = zf.read(entries[0])
    else:
        stock_pack = stock_in.read_bytes()
    must(len(stock_pack) == STOCK_PACK_SIZE, "Stock GEMINI_PACK.BIN size mismatch")
    must(sha256(stock_pack) == STOCK_PACK_SHA256, "Stock GEMINI_PACK.BIN SHA-256 mismatch")
    (WORK / 'stock.bin').write_bytes(stock_pack)

    spapp_start, spapp_len = struct.unpack_from('<II', stock_pack, 3200 + 68)
    head = struct.unpack_from('<II', stock_pack, 216)[1]
    must(head + spapp_start == 17408, "spapp start offset != 17408")
    spapp_block = stock_pack[17408:17408 + spapp_len]
    used_len = struct.unpack_from('<Q', spapp_block, 40)[0]
    stock_spapp = spapp_block[:used_len]
    must(sha256(stock_spapp) == STOCK_SPAPP_SHA256, "Stock spapp SHA-256 mismatch")
    must(spapp_block[used_len:] == b'\x00' * (spapp_len - used_len), "non-zero stock spapp padding")
    (WORK / 'base.sq').write_bytes(stock_spapp)
    mkfs_time = struct.unpack_from('<I', stock_spapp, 8)[0]

    subprocess.run([
        str(UNSQUASHFS), '-processors', '2', '-no-xattrs', '-no-progress',
        '-offset', '17408', '-d', str(WORK / 'stock_app'), str(WORK / 'stock.bin'),
    ], check=True, capture_output=True, text=True)

    run_mksquashfs(WORK / 'stock_app', WORK / 'roundtrip.sq', mkfs_time)
    roundtrip_spapp = (WORK / 'roundtrip.sq').read_bytes()
    must(roundtrip_spapp == stock_spapp, "Stock squashfs round-trip did NOT match byte-for-byte")
    must(assemble_gemini_pack(stock_pack, roundtrip_spapp, stock_spapp) == stock_pack, "Stock whole-pack round-trip failed")
    print(f"[OK] Stock round-trip reproduced GEMINI_PACK.BIN byte-for-byte (mkfs_time={mkfs_time}, spapp={len(stock_spapp)} B)")

    subprocess.run(['cp', '-a', str(WORK / 'stock_app'), str(WORK / 'themed_app')], check=True)

    plan = build_replacement_plan()
    so_manifest = {}
    for rel, replacements in plan.items():
        src_p = WORK / 'stock_app' / rel
        dst_p = WORK / 'themed_app' / rel
        orig = src_p.read_bytes()
        must(sha256(orig) == EXPECTED_SO_SHA256[rel], f"Unexpected stock hash on {rel}")
        patched, meta = patch_so_qrc(rel, orig, replacements)
        st = src_p.stat()
        dst_p.write_bytes(patched)
        os.chmod(dst_p, st.st_mode & 0o7777)
        os.utime(dst_p, ns=(st.st_atime_ns, st.st_mtime_ns))
        so_manifest[rel] = meta
        print(f"[OK] Patched {rel:42s} replaced={meta['replaced_count']:2d}/{meta['total_items']:3d} slack={meta['slack_bytes']:7d} B")

    oem_icon_src = CAND_A_ASSETS / 'oemIcon120.png'
    oem_icon_bytes = oem_icon_src.read_bytes()
    im_oem = Image.open(io.BytesIO(oem_icon_bytes))
    must(im_oem.size == (120, 120) and im_oem.mode == 'RGBA' and im_oem.format == 'PNG', "CarPlay oemIcon120 spec mismatch")
    carplay_manifest = {}
    for name in ('oemIcon.png', 'oemIcon120.png', 'oemIcon180.png', 'oemIcon256.png'):
        rel = f'etc/carplay/{name}'
        src_p = WORK / 'stock_app' / rel
        dst_p = WORK / 'themed_app' / rel
        st = src_p.stat()
        old_im = Image.open(src_p)
        must(old_im.size == (120, 120) and old_im.mode == 'RGBA', f"Stock {rel} unexpected format")
        dst_p.write_bytes(oem_icon_bytes)
        os.chmod(dst_p, st.st_mode & 0o7777)
        os.utime(dst_p, ns=(st.st_atime_ns, st.st_mtime_ns))
        carplay_manifest[rel] = {
            'stock_sha256': sha256(src_p.read_bytes()),
            'patched_sha256': sha256(oem_icon_bytes),
            'stock_size': st.st_size,
            'patched_size': len(oem_icon_bytes),
        }
    print(f"[OK] Replaced 4 CarPlay OEM return icons ({len(oem_icon_bytes)} B each, 120x120 RGBA 3D chrome roundel)")

    run_mksquashfs(WORK / 'themed_app', WORK / 'themed_1.sq', mkfs_time)
    run_mksquashfs(WORK / 'themed_app', WORK / 'themed_2.sq', mkfs_time)
    themed_sq = (WORK / 'themed_1.sq').read_bytes()
    must(themed_sq == (WORK / 'themed_2.sq').read_bytes(), "mksquashfs output was NOT deterministic")
    must(len(themed_sq) <= spapp_len, f"themed spapp {len(themed_sq)} exceeds partition slot {spapp_len}")
    print(f"[OK] Deterministic themed spapp SquashFS: {len(themed_sq)} B / {spapp_len} B (sha256={sha256(themed_sq)})")

    pack1 = assemble_gemini_pack(stock_pack, themed_sq, stock_spapp)
    pack2 = assemble_gemini_pack(stock_pack, themed_sq, stock_spapp)
    must(pack1 == pack2 and len(pack1) == STOCK_PACK_SIZE, "pack assembly non-deterministic or wrong size")
    must(sha256(pack1) == RESULT_SHA256, "the result is not the tested v1.0 file, nothing was saved. Tested with squashfs-tools 4.5.1, 4.6.1 and 4.7.5 (lzo support needed)")

    out_dir = WORK / 'out'
    out_dir.mkdir(exist_ok=True)
    (out_dir / 'GEMINI_PACK.BIN').write_bytes(pack1)

    logo_src = CAND_A_ASSETS / 'updatelogo.png'
    logo_bytes = logo_src.read_bytes()
    im_logo = Image.open(io.BytesIO(logo_bytes))
    must(im_logo.size == (1920, 720) and im_logo.mode == 'RGB' and im_logo.format == 'PNG', "updatelogo.png spec mismatch")
    (out_dir / 'updatelogo.png').write_bytes(logo_bytes)

    manifest = {
        'name': 'BMW look v1.0 for S7-LT 3.0.8',
        'stock_gemini_pack_sha256': STOCK_PACK_SHA256,
        'stock_spapp_sha256': STOCK_SPAPP_SHA256,
        'mkfs_time': mkfs_time,
        'themed_spapp_sha256': sha256(themed_sq),
        'themed_spapp_size': len(themed_sq),
        'spapp_slot_size': spapp_len,
        'gemini_pack_sha256': sha256(pack1),
        'gemini_pack_size': len(pack1),
        'updatelogo_sha256': sha256(logo_bytes),
        'updatelogo_size': len(logo_bytes),
        'patched_libraries': so_manifest,
        'patched_carplay_icons': carplay_manifest,
    }
    (out_dir / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    print(f"[DONE] GEMINI_PACK.BIN sha256={sha256(pack1)} ({len(pack1)} B)")
    print(f"[DONE] updatelogo.png  sha256={sha256(logo_bytes)} ({len(logo_bytes)} B)")


if __name__ == '__main__':
    main()
