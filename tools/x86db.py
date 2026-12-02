"""Base de datos del .text: desensambla una vez (objdump) y guarda funciones e instrucciones.
Uso: x86db.py build ELF OUT.pickle   |   x86db.py stats OUT.pickle
Los datos generados derivan del juego: solo en work/.
"""
import bisect, collections, pickle, re, struct, subprocess, sys

BASE = 0x08048000


def elf_info(path):
    b = open(path, "rb").read()
    shoff = struct.unpack_from("<I", b, 32)[0]
    shentsize, shnum, shstrndx = struct.unpack_from("<HHH", b, 46)
    secs = [struct.unpack_from("<10I", b, shoff + i * shentsize) for i in range(shnum)]
    cs = lambda o: b[o:b.index(b"\0", o)].decode()
    sec = {cs(secs[shstrndx][4] + s[0]): s for s in secs}
    return b, sec


def build(elf, out):
    b, sec = elf_info(elf)
    h = sec[".eh_frame_hdr"]
    n = struct.unpack_from("<I", b, h[4] + 8)[0]
    t = sec[".text"]
    starts = sorted({h[3] + struct.unpack_from("<i", b, h[4] + 12 + 8 * i)[0] for i in range(n)})
    starts = [s for s in starts if t[3] <= s < t[3] + t[5]]
    # PLT: nombre de cada entrada, para saber que llamadas salen del ejecutable
    plt = {}
    for l in subprocess.run(["objdump", "-d", "-j", ".plt", elf], capture_output=True, text=True).stdout.splitlines():
        m = re.match(r"^([0-9a-f]+) <(.+)@plt>:", l)
        if m:
            plt[int(m[1], 16)] = m[2]
    line = re.compile(r"^\s*([0-9a-f]+):\t([0-9a-f ]+)\t(.*)$")
    funcs = collections.defaultdict(list)
    p = subprocess.Popen(["objdump", "-d", "-M", "intel", "-j", ".text", elf], stdout=subprocess.PIPE, text=True)
    for l in p.stdout:
        m = line.match(l)
        if not m:
            continue
        a = int(m[1], 16)
        text = m[3].split("<")[0].split("#")[0].strip()
        op, _, args = text.partition(" ")
        args = args.strip()
        if op in ("rep", "repz", "repnz", "lock", "repe", "repne"):
            op2, _, args = args.partition(" ")
            op, args = op + " " + op2, args.strip()
        k = bisect.bisect_right(starts, a) - 1
        if k >= 0:
            funcs[starts[k]].append((a, len(m[2].split()), op, args))
    pickle.dump({"funcs": dict(funcs), "plt": plt, "starts": starts}, open(out, "wb"))
    print("funciones", len(funcs), "plt", len(plt))


def calls_of(ins):
    d, ind = set(), 0
    for a, _, op, x in ins:
        if op == "call":
            if re.match(r"^[0-9a-f]{6,}$", x.split()[0]):
                d.add(int(x.split()[0], 16))
            else:
                ind += 1
        elif op == "jmp" and not re.match(r"^[0-9a-f]{6,}", x):
            ind += 1
    return d, ind


def stats(db):
    D = pickle.load(open(db, "rb"))
    funcs, plt = D["funcs"], D["plt"]
    x87 = collections.Counter(op for f in funcs.values() for _, _, op, _ in f if op.startswith("f"))
    print("x87:", x87.most_common(25))
    sse = collections.Counter(op for f in funcs.values() for _, _, op, x in f if "xmm" in x)
    print("SSE:", sse.most_common(30))
    pc = collections.Counter()
    for f in funcs.values():
        for c in calls_of(f)[0]:
            if c in plt:
                pc[plt[c]] += 1
    print("importadas mas llamadas:", pc.most_common(30))


if __name__ == "__main__":
    build(sys.argv[2], sys.argv[3]) if sys.argv[1] == "build" else stats(sys.argv[2])
