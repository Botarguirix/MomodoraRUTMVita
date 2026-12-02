"""Convierte capturas BMP del runner a PNG. Uso: bmp2png.py A.bmp [B.bmp ...]"""
import struct, sys, zlib
for fn in sys.argv[1:]:
    b = open(fn, 'rb').read(); off = struct.unpack_from('<I', b, 10)[0]; w, h = struct.unpack_from('<ii', b, 18); bpp = struct.unpack_from('<H', b, 28)[0]
    st = (w * bpp // 8 + 3) & ~3; rows = []
    for y in range(abs(h)):
        yy = abs(h) - 1 - y if h > 0 else y; r = b[off + yy * st: off + yy * st + w * bpp // 8]; k = bpp // 8
        px = bytearray(w * 3); px[0::3] = r[2::k]; px[1::3] = r[1::k]; px[2::3] = r[0::k]
        rows.append(b'\0' + bytes(px))
    ch = lambda t, d: struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)
    open(fn[:-4] + '.png', 'wb').write(b'\x89PNG\r\n\x1a\n' + ch(b'IHDR', struct.pack('>IIBBBBB', w, abs(h), 8, 2, 0, 0, 0)) + ch(b'IDAT', zlib.compress(b''.join(rows), 6)) + ch(b'IEND', b''))
