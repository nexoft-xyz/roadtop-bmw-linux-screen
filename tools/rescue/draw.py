"""Draws the three pictures of the repair file and packs them in the maker's own format, same size and type as the originals (so nothing else in the file moves).
The colours read the same if the panel swaps red and blue. The maker's code draws its progress bar at x 357-664, y 329-338, and
version lines (x 138-765) at about y 55-75, 120-140, 395-415, 460-480 and 495-515: those areas stay free (positions measured in the frame buffer of the test bench).
usage: draw.py VENDOR_LOGO_BLOB OUTDIR   -> *.png to look at, pictures.xz for the builder"""
import struct, sys, lzma
from PIL import Image, ImageDraw, ImageFont
F = '/usr/share/fonts/liberation/LiberationSans-Bold.ttf'; W, H = 1024, 600
def pic(bg, title, l1, l2, l3, bar=False):
    im = Image.new('RGB', (W, H), bg); d = ImageDraw.Draw(im); w = (255, 255, 255); f = lambda n: ImageFont.truetype(F, n)
    d.text((60, 8), 'BMWFIX-7', font=f(34), fill=w); d.text((60, 146), title, font=f(84), fill=w); d.text((60, 246), l1, font=f(46), fill=w)
    if bar: d.text((60, 312), 'Progress:', font=f(36), fill=w); d.rectangle((345, 319, 676, 348), outline=w, width=2)
    else: d.text((60, 334), l2, font=f(46), fill=w)
    d.text((60, 524), l3, font=f(46), fill=w); return im
P = {'isp_begin': pic((45, 45, 45), 'REPAIRING', 'Do not switch off the car.', '', 'Do not touch the stick or any button.', True),
     'isp_ok': pic((0, 110, 0), 'v1.0 IS ON THE UNIT', 'Nothing is left to repair.', 'Pull out the stick, switch off the car,', 'wait 1 minute, then start it again.'),
     'isp_failed': pic((110, 0, 110), 'STOPPED', 'Do not try again.', 'Pull out the stick, switch off the car', 'and bring the stick back to the PC.')}
d = open(sys.argv[1], 'rb').read(); out = sys.argv[2]; blob = b''
for i in range(3):
    e = d[16 + i * 32:48 + i * 32]; n = e[:24].split(b'\0')[0].decode()[:-4]; z, o = struct.unpack('<II', e[24:32]); h = d[o:o + 32]; im = P[n]; im.save(f'{out}/{n}.png')
    if struct.unpack('<H', h[22:24])[0] == 0: b = Image.merge('RGBA', (Image.new('L', (W, H), 255), *im.split())).tobytes()       # A R G B per pixel, as in the original
    else:
        q = im.quantize(256); pal = (q.getpalette() + [0] * 768)[:768]; b = b''.join(bytes([255, *pal[k * 3:k * 3 + 3]]) for k in range(256)) + q.tobytes()
    b = h + b; rest = d[o + len(b):o + z]; assert len(b) + len(rest) == z, (n, z, len(b)); blob += b + rest; print(n, z, 'type', h[22], 'tail', len(rest))
open(out + '/pictures.xz', 'wb').write(lzma.compress(blob, preset=9)); print('pictures.xz', len(open(out + '/pictures.xz', 'rb').read()))
