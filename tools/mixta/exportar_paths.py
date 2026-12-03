"""Exporta los paths (chunk PATH) de game.ios / data.win a vsdata/paths.bin, el mismo formato que escribe convert_vsd.cpp:
"VSP1", n, y por path: nombre (u32 largo + bytes), suave, cerrado, precision, n_puntos (u32) y los puntos (f32 x, y, velocidad).
Uso: python -I tools/mixta/exportar_paths.py GAME_IOS VSDATA_DIR"""
import struct, sys

d = open(sys.argv[1], "rb").read()
assert d[:4] == b"FORM", "no es un archivo FORM de GameMaker"
o, ch = 8, {}
while o + 8 <= len(d):
    n, sz = d[o:o + 4].decode("latin-1"), struct.unpack_from("<I", d, o + 4)[0]
    ch[n] = o + 8; o += 8 + sz
b = ch["PATH"]
cnt = struct.unpack_from("<I", d, b)[0]
out = bytearray(b"VSP1" + struct.pack("<I", cnt))
for i in range(cnt):
    p = struct.unpack_from("<I", d, b + 4 + 4 * i)[0]
    nom, suave, cerrado, prec, npt = struct.unpack_from("<5I", d, p)
    nombre = d[nom:d.index(b"\0", nom)]
    out += struct.pack("<I", len(nombre)) + nombre + struct.pack("<4I", suave, cerrado, prec, npt) + d[p + 20:p + 20 + 12 * npt]
    print(nombre.decode(), "suave", suave, "cerrado", cerrado, "precision", prec, "puntos", npt)
open(sys.argv[2] + "/paths.bin", "wb").write(out)
print("paths.bin:", len(out), "bytes")
