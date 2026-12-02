"""Estadisticas del .text x86 de un ELF a partir de 'objdump -d -M intel'. Uso: x86stats.py ELF"""
import collections, re, struct, subprocess, sys, bisect

elf = sys.argv[1]
b = open(elf, "rb").read()
BASE = 0x08048000
shoff = struct.unpack_from("<I", b, 32)[0]
shentsize, shnum, shstrndx = struct.unpack_from("<HHH", b, 46)
secs = [struct.unpack_from("<10I", b, shoff + i * shentsize) for i in range(shnum)]
cs = lambda o: b[o:b.index(b"\0", o)].decode()
sec = {cs(secs[shstrndx][4] + s[0]): s for s in secs}

# Inicios de funcion segun la tabla de busqueda de .eh_frame_hdr (datarel | sdata4)
h = sec[".eh_frame_hdr"]
n = struct.unpack_from("<I", b, h[4] + 8)[0]
starts = sorted(h[3] + struct.unpack_from("<i", b, h[4] + 12 + 8 * i)[0] for i in range(n))
t = sec[".text"]
starts = [s for s in starts if t[3] <= s < t[3] + t[5]]

line = re.compile(r"^\s*([0-9a-f]+):\t(\S+)\s*(.*)$")
mn = collections.Counter()
cat = collections.Counter()
funcs = collections.defaultdict(collections.Counter)
p = subprocess.Popen(["objdump", "-d", "-M", "intel", "--no-show-raw-insn", "-j", ".text", elf],
                     stdout=subprocess.PIPE, text=True)
total = 0
for l in p.stdout:
    m = line.match(l)
    if not m:
        continue
    a, op, args = int(m[1], 16), m[2], m[3]
    if op in ("rep", "repz", "repnz", "lock"):
        cat["prefijo " + op] += 1
        op, args = (args.split(None, 1) + [""])[:2]
    total += 1
    mn[op] += 1
    k = bisect.bisect_right(starts, a) - 1
    f = funcs[starts[k]] if k >= 0 else funcs[0]
    f["n"] += 1
    if "xmm" in args:
        c = "SSE"
    elif op.startswith("f"):
        c = "x87"
    else:
        c = "entero/control"
    cat[c] += 1
    f[c] += 1
    if op in ("call", "jmp"):
        direct = re.match(r"^[0-9a-f]{6,}\b", args)
        if not direct:
            cat[op + " indirecto"] += 1
            f["ind"] += 1
        else:
            cat[op + " directo"] += 1
            if op == "call":
                f["calls"] += 1

print("funciones con limites:", len(starts), " instrucciones:", total)
for k, v in cat.most_common():
    print(f"  {k:18} {v:9} {100 * v / total:5.1f}%")
print("mnemonicos distintos:", len(mn))
acc = 0
for i, (k, v) in enumerate(mn.most_common(), 1):
    acc += v
    if i in (20, 50, 100, 150):
        print(f"  los {i} mas frecuentes cubren {100 * acc / total:.2f}%")
sz = sorted(f["n"] for f in funcs.values())
print("instrucciones por funcion: mediana", sz[len(sz) // 2], " p90", sz[int(len(sz) * .9)], " max", sz[-1])
leaf = [(a, f) for a, f in funcs.items() if not f["calls"] and not f["ind"]]
print("funciones hoja:", len(leaf), " hoja con SSE/x87 y >=40 instr:",
      sum(1 for a, f in leaf if f["n"] >= 40 and f["SSE"] + f["x87"] > 5))
