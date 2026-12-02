"""Quita del ELF enlazado (-Wl,-q) las reubicaciones RELATIVAS de llamadas y saltos (R_ARM_CALL, R_ARM_JUMP24, R_ARM_THM_CALL,
R_ARM_THM_JUMP24, R_ARM_NONE) cuyo origen y destino estan en el mismo segmento: el enlazador ya las resolvio y en la Vita no hacen falta
(vita-elf-create solo convierte las absolutas y las que cruzan segmentos).
Motivo: vita-elf-create (SDK 2026-08) se cae con corrupcion de memoria (0xC0000374) por encima de ~308 100 reubicaciones; Momodora
tiene ~308 000, de ellas ~250 000 llamadas relativas de la logica traducida. Se modifica el ELF en su sitio (las secciones .rel.* se
compactan y se acorta su sh_size; nada mas cambia de posicion).
Uso: python -I vita_relfiltro.py vsvita"""
import struct, sys

p = sys.argv[1]
b = bytearray(open(p, "rb").read())
assert b[:4] == b"\x7fELF" and b[4] == 1 and b[5] == 1, "ELF de 32 bits little endian"
e_phoff, e_shoff = struct.unpack_from("<II", b, 0x1c)
e_phentsize, e_phnum, e_shentsize, e_shnum = struct.unpack_from("<HHHH", b, 0x2a)
segs = []
for i in range(e_phnum):
    t, off, va, pa, fs, ms, fl, al = struct.unpack_from("<8I", b, e_phoff + i * e_phentsize)
    if t == 1: segs.append((va, va + ms))
def seg(a):
    for k, (lo, hi) in enumerate(segs):
        if lo <= a < hi: return k
    return -1
secs = [struct.unpack_from("<10I", b, e_shoff + i * e_shentsize) for i in range(e_shnum)]
RELATIVAS = {0, 3, 10, 28, 29, 30, 42}   # NONE, REL32, THM_CALL, CALL, JUMP24, THM_JUMP24, PREL31
antes = despues = 0
for i, (name, typ, flags, addr, off, size, link, info, align, entsize) in enumerate(secs):
    if typ != 9: continue   # SHT_REL
    sym_off, sym_ent = secs[link][4], secs[link][9] or 16
    tgt_addr = secs[info][3]
    n = size // 8; keep = []
    for k in range(n):
        r_off, r_info = struct.unpack_from("<II", b, off + 8 * k)
        rtype, rsym = r_info & 0xff, r_info >> 8
        antes += 1
        if rtype in RELATIVAS:
            src = r_off if r_off >= tgt_addr else tgt_addr + r_off
            st_value = struct.unpack_from("<I", b, sym_off + rsym * sym_ent + 4)[0] if rsym else 0
            if rtype == 0 or (seg(src) >= 0 and seg(src) == seg(st_value)): continue
        keep.append((r_off, r_info))
    for k, (o, inf) in enumerate(keep): struct.pack_into("<II", b, off + 8 * k, o, inf)
    struct.pack_into("<I", b, e_shoff + i * e_shentsize + 20, 8 * len(keep))
    despues += len(keep)
open(p, "wb").write(b)
print(f"vita_relfiltro: reubicaciones {antes} -> {despues}")
