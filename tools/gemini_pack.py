"""parse a GEMINI_PACK.BIN: chunk list per partition and the md5 values its own script checks after writing"""
import re, struct, hashlib
def parse(path):
    b = open(path, 'rb').read()
    sz, base = struct.unpack('<II', b[0xd8:0xe0]); assert b[0xc0:0xcc] == b'ISP_UPDT.BIN' and base == 0x400, (hex(sz), hex(base))
    assert hashlib.md5(b[base:base + sz]).hexdigest() == b[0xea:0x10a].decode(), 'outer md5'
    init = b[base + 0x20:]; ln = struct.unpack('>I', init[12:16])[0]; t = init[72:64 + ln].decode('latin1')
    off, = [int(x, 16) for x in re.findall(r'isp_image_header_offset \+ (0x[0-9a-f]+)', t)]; n, = [int(x, 16) for x in re.findall(r'isp_update_file_name (0x[0-9a-f]+)', t)]
    m = b[base + off:base + off + n]; ln = struct.unpack('>I', m[12:16])[0]; s = m[72:64 + ln].decode('latin1')
    parts = {}; cur = None; o = None; md = {}
    for l in s.splitlines():
        if (x := re.match(r'echo Updating (\S+) \.\.\.', l)): cur = x[1]; parts[cur] = []; md[cur] = []
        elif (x := re.search(r'isp_image_header_offset \+ (0x[0-9a-f]+)', l)): o = base + int(x[1], 16)
        elif (x := re.search(r'fatload .* \$isp_update_file_name (0x[0-9a-f]+)', l)): parts[cur].append((o, int(x[1], 16)))
        elif (x := re.search(r'"\$md5sum_value" = ([0-9a-f]{32})', l)): md[cur].append(x[1])
    return b, parts, md, s
