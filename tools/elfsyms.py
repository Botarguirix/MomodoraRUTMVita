"""Resume secciones y simbolos de un ELF32 (solo lectura)."""
import struct, sys, collections

b = open(sys.argv[1], "rb").read()
shoff = struct.unpack_from("<I", b, 32)[0]
shentsize, shnum, shstrndx = struct.unpack_from("<HHH", b, 46)
secs = [struct.unpack_from("<10I", b, shoff + i * shentsize) for i in range(shnum)]

def cstr(off):
    return b[off:b.index(b"\0", off)].decode("latin1")

names = [cstr(secs[shstrndx][4] + s[0]) for s in secs]
for n, s in zip(names, secs):
    if s[5]:
        print(f"{n:22} addr {s[3]:08x} size {s[5]}")

for n, s in zip(names, secs):
    if s[1] not in (2, 11):  # SYMTAB, DYNSYM
        continue
    strtab = secs[s[6]][4]
    funcs, imports, objs = [], [], 0
    for off in range(s[4], s[4] + s[5], 16):
        nm, val, size, info, _, shndx = struct.unpack_from("<IIIBBH", b, off)
        kind = info & 15
        if kind == 2 and shndx:
            funcs.append((cstr(strtab + nm), size))
        elif kind == 2:
            imports.append(cstr(strtab + nm))
        elif kind == 1 and shndx:
            objs += 1
    gml = [f for f in funcs if "gml_" in f[0]]
    builtin = [f for f in funcs if f[0].startswith(("F_", "_Z")) and "gml_" not in f[0]]
    print(f"\n{n}: funciones {len(funcs)}, importadas {len(imports)}, datos {objs}")
    print(f"  gml_: {len(gml)} funciones, {sum(x[1] for x in gml)} bytes")
    print(f"  resto: {len(funcs) - len(gml)} funciones, {sum(x[1] for x in funcs) - sum(x[1] for x in gml)} bytes")
    pref = collections.Counter(f[0][:2] for f in funcs if "gml_" not in f[0])
    print("  prefijos:", pref.most_common(8))
    print("  muestra:", [f[0] for f in gml[:3]], [f[0] for f in builtin[:6]])
    libs = collections.Counter(i.split("@")[0][:3] for i in imports)
    print("  importadas por prefijo:", libs.most_common(10))
