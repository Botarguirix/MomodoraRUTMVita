"""Lista funciones hoja autocontenidas (sin call, sin saltos indirectos, sin PIC) para la prueba."""
import bisect, collections, re, struct, subprocess, sys

elf = sys.argv[1]
b = open(elf, "rb").read()
shoff = struct.unpack_from("<I", b, 32)[0]
shentsize, shnum, shstrndx = struct.unpack_from("<HHH", b, 46)
secs = [struct.unpack_from("<10I", b, shoff + i * shentsize) for i in range(shnum)]
cs = lambda o: b[o:b.index(b"\0", o)].decode()
sec = {cs(secs[shstrndx][4] + s[0]): s for s in secs}
h = sec[".eh_frame_hdr"]
n = struct.unpack_from("<I", b, h[4] + 8)[0]
starts = sorted(h[3] + struct.unpack_from("<i", b, h[4] + 12 + 8 * i)[0] for i in range(n))
line = re.compile(r"^\s*([0-9a-f]+):\t(\S+)\s*(.*)$")
funcs = collections.defaultdict(list)
for l in subprocess.run(["objdump", "-d", "-M", "intel", "--no-show-raw-insn", "-j", ".text", elf],
                        capture_output=True, text=True).stdout.splitlines():
    m = line.match(l)
    if m:
        a = int(m[1], 16)
        k = bisect.bisect_right(starts, a) - 1
        if k >= 0:
            funcs[starts[k]].append((a, m[2], m[3].split("#")[0].strip()))
out = []
for f, ins in funcs.items():
    while ins and (ins[-1][1] == "nop" or ins[-1][1] == "xchg" and ins[-1][2] == "ax,ax"
                   or ins[-1][1] == "lea" and re.match(r"(\w+),\[\1\+(eiz\*1\+)?0x0\]", ins[-1][2])):
        ins.pop()
    if not 40 <= len(ins) <= 500 or any(o == "call" for _, o, _ in ins):
        continue
    if any(o.startswith("j") and not re.match(r"[0-9a-f]{6,}", x) for _, o, x in ins):
        continue
    flt = sum(1 for _, o, x in ins if "xmm" in x or o.startswith("f"))
    glob = sum(1 for _, _, x in ins if re.search(r"ds:0x|0x8[0-9a-f]{6}|0x9[0-9a-f]{6}", x))
    back = sum(1 for a, o, x in ins if o.startswith("j") and int(x.split()[0], 16) <= a)
    out.append((glob == 0, flt >= 8, back > 0, len(ins), flt, glob, f))
out.sort(reverse=True)
print("candidatas:", len(out), " sin globales:", sum(o[0] for o in out))
for g, fl, bk, size, flt, glob, f in out[:25]:
    ops = collections.Counter(o for _, o, _ in funcs[f])
    print(f"{f:08x} instr={size} float={flt} bucle={int(bk)} ops={' '.join(sorted(ops))}")
if len(sys.argv) > 2:
    for arg in sys.argv[2:]:
        print("\n== " + arg)
        for a, o, x in funcs[int(arg, 16)]:
            print(f"{a:x}: {o} {x}")
