"""Base de datos de funciones del Mach-O i386 de Mac (mismo formato que x86db.py), usando la tabla de simbolos.
Uso: macdb.py MACHO OUT.pickle
  funcs: {inicio: [(dir, long, op, args)]}  plt: {stub: nombre importado}  names: {inicio: simbolo}
  segs: [(vmaddr, fileoff, filesize, vmsize, nombre)]
Los datos generados derivan del juego: solo en work/."""
import bisect, collections, pickle, re, struct, subprocess, sys, tempfile


def macho(path):
    b = open(path, "rb").read()
    ncmds = struct.unpack_from("<I", b, 16)[0]; o = 28
    sects, segs, symtab, dysym = {}, [], None, None
    for _ in range(ncmds):
        cmd, sz = struct.unpack_from("<II", b, o)
        if cmd == 1:
            name = b[o + 8:o + 24].rstrip(b"\0").decode()
            vmaddr, vmsize, fileoff, filesize, _, _, nsects, _ = struct.unpack_from("<8I", b, o + 24)
            segs.append((vmaddr, fileoff, filesize, vmsize, name))
            for i in range(nsects):
                s = o + 56 + 68 * i
                sects[b[s:s + 16].rstrip(b"\0").decode()] = struct.unpack_from("<9I", b, s + 32)
        elif cmd == 2:
            symtab = struct.unpack_from("<IIII", b, o + 8)
        elif cmd == 0xB:
            dysym = struct.unpack_from("<18I", b, o + 8)
        o += sz
    symoff, nsyms, stroff, _ = symtab
    def symname(i):
        sx = struct.unpack_from("<I", b, symoff + 12 * i)[0]
        e = b.find(b"\0", stroff + sx); return b[stroff + sx:e].decode("latin1")
    syms = {}
    for i in range(nsyms):
        sx, ty, sect, desc, val = struct.unpack_from("<IBBHI", b, symoff + 12 * i)
        if ty & 0xE0 == 0 and (ty & 0x0E) == 0x0E:
            syms.setdefault(val, symname(i))
    def stubs(secname):
        st = sects.get(secname)
        if not st: return {}
        addr, size, r1, r2 = st[0], st[1], st[7], st[8]
        step = r2 or 4
        out = {}
        for k in range(size // step):
            idx = struct.unpack_from("<I", b, dysym[12] + 4 * (r1 + k))[0]
            if idx < nsyms: out[addr + k * step] = symname(idx)
        return out
    return b, sects, segs, syms, stubs


def build(path, out):
    b, sects, segs, syms, stubs = macho(path)
    plt = stubs("__symbol_stub")
    ptrs = {**stubs("__nl_symbol_ptr"), **stubs("__la_symbol_ptr")}
    tx = sects["__text"]; taddr, tsize, toff = tx[0], tx[1], tx[2]
    starts = sorted(a for a in syms if taddr <= a < taddr + tsize)
    tmp = tempfile.NamedTemporaryFile(delete=False); tmp.write(b[toff:toff + tsize]); tmp.close()
    p = subprocess.Popen(["objdump", "-D", "-b", "binary", "-m", "i386", "-M", "intel", f"--adjust-vma={taddr:#x}", tmp.name],
                         stdout=subprocess.PIPE, text=True, bufsize=1 << 20)
    line = re.compile(r"^\s*([0-9a-f]+):\t([0-9a-f ]+)\t(.*)$")
    funcs = collections.defaultdict(list)
    for l in p.stdout:
        m = line.match(l)
        if not m: continue
        a = int(m[1], 16)
        text = m[3].split("<")[0].split("#")[0].strip()
        op, _, args = text.partition(" ")
        args = args.strip()
        # objdump en modo binario escribe los destinos como 0x...: igual que en ELF (sin 0x)
        if op == "call" or op == "jmp" or (op.startswith("j") and len(op) <= 4):
            args = re.sub(r"^0x([0-9a-f]+)$", lambda m: f"{int(m[1], 16):08x}", args)
        if op in ("rep", "repz", "repnz", "lock", "repe", "repne"):
            op2, _, args = args.partition(" ")
            op, args = op + " " + op2, args.strip()
        k = bisect.bisect_right(starts, a) - 1
        if k >= 0: funcs[starts[k]].append((a, len(m[2].split()), op, args))
    pickle.dump({"funcs": dict(funcs), "plt": plt, "ptrs": ptrs, "starts": starts, "names": syms,
                 "segs": segs, "sects": sects}, open(out, "wb"))
    print("funciones", len(funcs), "stubs", len(plt), "punteros importados", len(ptrs))


if __name__ == "__main__":
    build(sys.argv[1], sys.argv[2])
