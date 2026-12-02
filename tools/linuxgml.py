"""Direcciones de las funciones gml_* en el ELF de Linux: busca punteros a sus nombres y el puntero de funcion vecino.
Uso: linuxgml.py ELF SALIDA.tsv"""
import re, struct, sys
b = open(sys.argv[1], "rb").read()
phoff = struct.unpack_from("<I", b, 0x1c)[0]; n = struct.unpack_from("<H", b, 0x2c)[0]
segs = [struct.unpack_from("<8I", b, phoff + 32 * i) for i in range(n)]
segs = [(va, off, fs, fl) for t, off, va, pa, fs, ms, fl, al in segs if t == 1]
def o2v(o):
    for va, off, fs, fl in segs:
        if off <= o < off + fs: return va
    return None
def o2va(o):
    for va, off, fs, fl in segs:
        if off <= o < off + fs: return va + o - off
def v2o(v):
    for va, off, fs, fl in segs:
        if va <= v < va + fs: return off + v - va
text = [(va, va + fs) for va, off, fs, fl in segs if fl & 1]
istext = lambda v: any(a <= v < e for a, e in text)
names = {}
for m in re.finditer(rb"gml_(?:Object|Script|Room|RoomCC)_[A-Za-z0-9_]+\x00", b):
    if b[m.start() - 1] == 0 or True:
        names[o2va(m.start())] = m.group()[:-1].decode()
ptr = {}
for o in range(0, len(b) - 4, 4):
    v = struct.unpack_from("<I", b, o)[0]
    if v in names:
        ptr.setdefault(v, []).append(o)
res = {}
for v, offs in ptr.items():
    for o in offs:
        for d in (4, -4, 8, -8):
            f = struct.unpack_from("<I", b, o + d)[0]
            if istext(f):
                res.setdefault(f, names[v]); break
with open(sys.argv[2], "w") as out:
    for f, nm in sorted(res.items()): out.write(f"{f:08x}\t{nm}\n")
print("nombres", len(names), "con puntero", len(ptr), "funciones", len(res))
