"""Llamadas desde las funciones gml_* del Mach-O de Mac (con simbolos) a funciones que no son gml_*.
Desensambla __text con objdump (binario plano) y resuelve los stubs de importacion con la tabla indirecta.
Uso: macllamadas.py MACHO SALIDA.tsv  -> destino, llamadas estaticas, n de funciones gml que lo llaman"""
import collections, re, struct, subprocess, sys, tempfile, bisect

b = open(sys.argv[1], "rb").read()
ncmds = struct.unpack_from("<I", b, 16)[0]; o = 28
sects, symtab, dysym = {}, None, None
for _ in range(ncmds):
    cmd, sz = struct.unpack_from("<II", b, o)
    if cmd == 1:
        nsects = struct.unpack_from("<I", b, o + 48)[0]
        for i in range(nsects):
            s = o + 56 + 68 * i
            sn = b[s:s + 16].rstrip(b"\0").decode()
            sects[sn] = struct.unpack_from("<9I", b, s + 32)
    elif cmd == 2:
        symtab = struct.unpack_from("<IIII", b, o + 8)
    elif cmd == 0xB:
        dysym = struct.unpack_from("<18I", b, o + 8)
    o += sz
symoff, nsyms, stroff, strsize = symtab
def symname(i):
    sx = struct.unpack_from("<I", b, symoff + 12 * i)[0]
    e = b.find(b"\0", stroff + sx); return b[stroff + sx:e].decode("latin1")
syms = []
for i in range(nsyms):
    sx, ty, sect, desc, val = struct.unpack_from("<IBBHI", b, symoff + 12 * i)
    if ty & 0xE0 == 0 and (ty & 0x0E) == 0x0E:
        syms.append((val, symname(i)))
syms.sort(); addrs = [a for a, _ in syms]
# stubs de importacion
indoff, nind = dysym[12], dysym[13]
st = sects["__symbol_stub"]; saddr, ssize, r1, r2 = st[0], st[1], st[7], st[8]
stub = {}
for k in range(ssize // r2):
    idx = struct.unpack_from("<I", b, indoff + 4 * (r1 + k))[0]
    if idx < nsyms: stub[saddr + k * r2] = symname(idx)
tx = sects["__text"]; taddr, tsize, toff = tx[0], tx[1], tx[2]
tmp = tempfile.NamedTemporaryFile(delete=False); tmp.write(b[toff:toff + tsize]); tmp.close()
p = subprocess.Popen(["objdump", "-D", "-b", "binary", "-m", "i386", f"--adjust-vma={taddr:#x}", "--no-show-raw-insn", tmp.name],
                     stdout=subprocess.PIPE, text=True, bufsize=1 << 20)
def owner(a):
    i = bisect.bisect_right(addrs, a) - 1
    return syms[i][1] if i >= 0 else "?"
isg = lambda n: "gml_" in n and "GLOBAL" not in n
cnt, who = collections.Counter(), collections.defaultdict(set)
rx = re.compile(r"^\s*([0-9a-f]+):\s+call\s+(?:0x)?([0-9a-f]+)\b")
for line in p.stdout:
    m = rx.match(line)
    if not m: continue
    src, dst = int(m[1], 16), int(m[2], 16)
    f = owner(src)
    if not isg(f): continue
    d = stub.get(dst) or owner(dst)
    if isg(d): d = "<gml>"
    cnt[d] += 1; who[d].add(f)
with open(sys.argv[2], "w") as out:
    for d, c in cnt.most_common():
        out.write(f"{d}\t{c}\t{len(who[d])}\n")
print("destinos distintos", len(cnt), "llamadas", sum(cnt.values()))
