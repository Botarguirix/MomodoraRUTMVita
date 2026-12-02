"""Tabla de simbolos de un Mach-O i386 (LC_SYMTAB). Uso: macsyms.py BINARIO SALIDA.tsv -> direccion, tipo, nombre"""
import struct, sys
b = open(sys.argv[1], "rb").read()
assert struct.unpack_from("<I", b, 0)[0] == 0xFEEDFACE
ncmds = struct.unpack_from("<I", b, 16)[0]; o = 28; rows = []
for _ in range(ncmds):
    cmd, sz = struct.unpack_from("<II", b, o)
    if cmd == 2:
        symoff, nsyms, stroff, strsize = struct.unpack_from("<IIII", b, o + 8)
        for i in range(nsyms):
            sx, ty, sect, desc, val = struct.unpack_from("<IBBHI", b, symoff + 12 * i)
            e = b.find(b"\0", stroff + sx); name = b[stroff + sx:e].decode("latin1")
            if ty & 0xE0 == 0 and (ty & 0x0E) == 0x0E and name:   # definidos en una seccion, no stabs
                rows.append((val, ty, name))
    o += sz
rows.sort()
with open(sys.argv[2], "w") as f:
    for v, t, n in rows: f.write(f"{v:08x}\t{t:02x}\t{n}\n")
print("simbolos definidos", len(rows))
