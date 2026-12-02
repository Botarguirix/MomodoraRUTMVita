# Pila de un volcado de la Vita traducida a funciones: busca en la pila del hilo direcciones de retorno del eboot y las pasa por addr2line.
# Uso: python -I tools/vita_core_pila.py VOLCADO.psp2dmp build/vita/vsvita SP_HEX BASE_EBOOT_HEX
# SP: registro 13 del hilo (THREAD_REG_INFO). BASE: entrada del hilo principal (THREAD_INFO) menos el Entry point del ELF + 0x81000000
# (el eboot no siempre se carga en 0x81000000). Necesita C:/vitasdk/bin en el PATH.
import sys, struct, gzip, subprocess
raw = open(sys.argv[1], 'rb').read(); elf = gzip.decompress(raw) if raw[:2] == b'\x1f\x8b' else raw
sp = int(sys.argv[3], 16); base = int(sys.argv[4], 16); size = 0x1d9647c; delta = base - 0x81000000
e_phoff, = struct.unpack_from('<I', elf, 0x1C); e_phentsize, e_phnum = struct.unpack_from('<HH', elf, 0x2A)
seg = None
for i in range(e_phnum):
    p_type, p_offset, p_vaddr, _, p_filesz = struct.unpack_from('<IIIII', elf, e_phoff + i * e_phentsize)
    if p_type == 1 and p_vaddr <= sp < p_vaddr + p_filesz: seg = (p_offset, p_vaddr, p_filesz)
if not seg: print("pila no incluida en el volcado"); sys.exit()
off, va, fs = seg; cands = []
for a in range(sp & ~3, min(va + fs, sp + 0x3000), 4):
    w, = struct.unpack_from('<I', elf, off + a - va)
    if base <= w < base + size and (w & 1): cands.append((a, w))
addrs = ["0x%x" % (w - delta - 1) for a, w in cands[:60]]
out = subprocess.run(["arm-vita-eabi-addr2line", "-f", "-C", "-e", sys.argv[2]] + addrs, capture_output=True, text=True).stdout.split("\n")
for k, (a, w) in enumerate(cands[:60]): print("%08x: %08x  %s" % (a, w, out[2 * k][:110]))
