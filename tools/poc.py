"""Prueba de concepto: traduce funciones x86 aisladas a C y genera el arnes del original.

Uso (WSL):  poc.py gen ELF OUT      -> OUT/translated.inc, OUT/orig.s, OUT/cases.bin
            poc.py cmp A.bin B.bin  -> compara salidas
Todo lo generado deriva del juego: solo local (work/).
"""
import collections, random, re, struct, subprocess, sys

FUNCS = [("meshcenter", 0x08B9CCD0), ("matscale", 0x08A806D0),
         ("pointtri", 0x089D2420), ("gridfill", 0x08B4B0B0)]
ELFBASE, GBASE, ARENA, NCASES = 0x08048000, 0x20000000, 4096, 20000
REGS = ("eax", "ecx", "edx", "ebx", "esp", "ebp", "esi", "edi")
LOW8 = {"al": "eax", "cl": "ecx", "dl": "edx", "bl": "ebx"}
CC = {"jmp": "1", "je": "zf", "jne": "!zf", "jb": "cf", "jae": "!cf", "jbe": "(cf|zf)", "ja": "!(cf|zf)",
      "jl": "(sf!=of)", "jge": "(sf==of)", "jle": "(zf|(sf!=of))", "jg": "(!zf&&sf==of)",
      "js": "sf", "jns": "!sf", "jp": "pf", "jnp": "!pf"}


def disasm(elf, start):
    out = subprocess.run(["objdump", "-d", "-M", "intel", f"--start-address={start}",
                          f"--stop-address={start + 0x1000}", "-j", ".text", elf],
                         capture_output=True, text=True, check=True).stdout
    ins, raw = [], bytearray()
    for l in out.splitlines():
        p = l.split("\t")
        if len(p) < 2 or not re.match(r"^\s*[0-9a-f]+:$", p[0]):
            continue
        by = bytes.fromhex(p[1])
        if len(p) < 3:  # continuacion de una instruccion larga
            raw += by
            continue
        raw += by
        text = p[2].split("<")[0].split("#")[0].strip()
        op, _, args = text.partition(" ")
        ins.append((int(p[0].strip()[:-1], 16), op, args.strip()))
        if op == "ret":
            break
    return ins, bytes(raw)


def ea(s):
    inner = s[s.index("[") + 1:s.rindex("]")]
    if not re.match(r"^[a-z0-9+\-*]+$", inner):
        raise NotImplementedError("direccion " + s)
    return "(uint32_t)(" + inner.replace("eiz", "0") + ")"


def rd(o):
    if o in REGS:
        return o
    if o in LOW8:
        return f"({LOW8[o]}&0xffu)"
    if o.startswith("DWORD PTR"):
        return f"LD32({ea(o)})"
    if o.startswith("BYTE PTR"):
        return f"LD8({ea(o)})"
    if re.match(r"^0x[0-9a-f]+$|^\d+$", o):
        return o + "u"
    raise NotImplementedError("operando " + o)


def wr(o, v):
    if o in REGS:
        return f"{o} = {v};"
    if o in LOW8:
        r = LOW8[o]
        return f"{r} = ({r}&0xffffff00u) | ((uint32_t)({v})&0xffu);"
    if o.startswith("DWORD PTR"):
        return f"ST32({ea(o)}, {v});"
    if o.startswith("BYTE PTR"):
        return f"ST8({ea(o)}, {v});"
    raise NotImplementedError("destino " + o)


def frd(o):
    if o.startswith("xmm"):
        return o
    if o.startswith("DWORD PTR"):
        return f"LDF({ea(o)})"
    raise NotImplementedError("float " + o)


def logic(r):
    return f"zf = ({r})==0; sf = ({r})>>31; pf = !__builtin_parity(({r})&0xff); cf = 0; of = 0;"


def tr(op, a):
    x = a.split(",") if a else []
    if op == "nop" or op == "data16" or (op == "xchg" and a == "ax,ax"):
        return ";"
    if op == "push":
        return f"{{ uint32_t v = {rd(x[0])}; esp -= 4; ST32(esp, v); }}"
    if op == "pop":
        return f"{{ uint32_t v = LD32(esp); esp += 4; {x[0]} = v; }}"
    if op == "mov":
        return wr(x[0], rd(x[1]))
    if op == "movzx":
        return wr(x[0], rd(x[1]))
    if op in ("add", "sub", "cmp"):
        sign = "+" if op == "add" else "-"
        flags = ("cf = r < a; of = ((~(a^b))&(a^r))>>31;" if op == "add"
                 else "cf = a < b; of = ((a^b)&(a^r))>>31;")
        store = "" if op == "cmp" else wr(x[0], "r")
        return (f"{{ uint32_t a = {rd(x[0])}, b = {rd(x[1])}, r = a {sign} b; {flags} "
                f"zf = r==0; sf = r>>31; pf = !__builtin_parity(r&0xff); {store} }}")
    if op in ("and", "or", "xor", "test"):
        c = {"and": "&", "test": "&", "or": "|", "xor": "^"}[op]
        store = "" if op == "test" else wr(x[0], "r")
        wide = "r" if x[0] not in LOW8 else "(uint32_t)(int32_t)(int8_t)r"
        return f"{{ uint32_t r = {rd(x[0])} {c} {rd(x[1])}; {logic(wide)} {store} }}"
    if op == "shl":
        n = int(x[1], 0)
        return (f"{{ uint32_t a = {rd(x[0])}, r = a << {n}; {logic('r')} cf = (a >> {32 - n}) & 1; "
                f"{wr(x[0], 'r')} }}")
    if op == "imul" and len(x) in (2, 3):
        s1, s2 = (x[0], x[1]) if len(x) == 2 else (x[1], x[2])
        return (f"{{ int64_t p = (int64_t)(int32_t){rd(s1)} * (int32_t){rd(s2)}; "
                f"cf = of = p != (int32_t)p; {wr(x[0], '(uint32_t)p')} }}")
    if op == "cdq":
        return "edx = (uint32_t)((int32_t)eax >> 31);"
    if op == "idiv":
        return (f"{{ int32_t d = (int32_t){rd(x[0])}; "
                f"if (edx == (uint32_t)((int32_t)eax >> 31)) {{ int32_t n = (int32_t)eax; "
                f"eax = (uint32_t)(n / d); edx = (uint32_t)(n % d); }} else {{ "
                f"int64_t n = (int64_t)(((uint64_t)edx << 32) | eax); eax = (uint32_t)(n / d); "
                f"edx = (uint32_t)(n % d); }} }}")
    if op == "movss":
        if x[0].startswith("xmm"):
            return f"{x[0]} = {frd(x[1])};"
        return f"STF({ea(x[0])}, {x[1]});"
    if op in ("addss", "subss", "mulss", "divss"):
        fn = {"addss": "fadd", "subss": "fsub", "mulss": "fmul", "divss": "fdiv"}[op]
        return f"{x[0]} = {fn}({x[0]}, {frd(x[1])});"
    if op == "cvtsi2ss":
        return f"{x[0]} = (float)(int32_t){rd(x[1])};"
    if op == "xorps" and x[0] == x[1]:
        return f"{x[0]} = 0.0f;"
    if op == "ucomiss":
        return (f"{{ float a = {x[0]}, b = {frd(x[1])}; int u = (a != a) || (b != b); "
                f"zf = u || a == b; cf = u || a < b; pf = u; sf = 0; of = 0; }}")
    if op.startswith("set") and "j" + op[3:] in CC:
        return wr(x[0], CC["j" + op[3:]])
    raise NotImplementedError(op + " " + a)


def translate(name, ins):
    targets = {int(a.split()[0], 16) for _, o, a in ins if o in CC}
    out = [f"static uint32_t t_{name}(uint8_t *mem, const uint32_t *args) {{",
           "  uint32_t eax=0, ecx=0, edx=0, ebx=0, esi=0, edi=0, ebp=0, esp=GBASE+STACKTOP;",
           "  uint32_t zf=0, cf=0, sf=0, of=0, pf=0;",
           "  float " + ", ".join(f"xmm{i}=0" for i in range(8)) + ";",
           "  for (int i = 7; i >= 0; --i) { esp -= 4; ST32(esp, args[i]); }",
           "  esp -= 4; ST32(esp, 0);"]
    for addr, op, a in ins:
        if addr in targets:
            out.append(f"L{addr:x}:;")
        if op == "ret":
            out.append("  return eax;")
        elif op in CC:
            out.append(f"  if ({CC[op]}) goto L{int(a.split()[0], 16):x};")
        else:
            out.append("  " + tr(op, a))
    out.append("}")
    return "\n".join(out)


def rfloat(r):
    k = r.random()
    if k < 0.70:
        v = r.uniform(-100, 100)
    elif k < 0.85:
        v = float(r.randint(-4, 4))
    elif k < 0.90:
        return r.getrandbits(32)  # cualquier patron: NaN, denormales, enormes
    else:
        return r.choice([0, 0x80000000, 0x7F800000, 0xFF800000, 0x7FC00000, 1, 0x7F7FFFFF])
    return struct.unpack("<I", struct.pack("<f", v))[0]


def cases():
    r = random.Random(1234)
    for n in range(NCASES):
        f = n % len(FUNCS)
        words = [rfloat(r) for _ in range(ARENA // 4)]
        args = [rfloat(r) for _ in range(8)]
        s = GBASE + 0x100
        if f == 0:
            words[0x104 // 4], words[0x110 // 4] = GBASE + 0x200, r.randint(0, 100)
            args[:3] = [s, GBASE + 0x10, GBASE + 0x14]
        elif f == 1:
            args[0] = s
        elif f == 3:
            vals = [r.randint(-50, 50), r.randint(-50, 50), r.randint(1, 40), r.randint(1, 40),
                    r.randint(1, 24), r.randint(1, 24), GBASE + 0x200]
            for i, v in enumerate(vals):
                words[0x104 // 4 + i] = v & 0xFFFFFFFF
            args[:5] = [s] + [r.randint(-200, 1200) & 0xFFFFFFFF for _ in range(4)]
        yield struct.pack("<9I", f, *args) + struct.pack(f"<{ARENA // 4}I", *words)


def gen(elf, outdir):
    parts, asm_code = [], []
    for name, start in FUNCS:
        ins, raw = disasm(elf, start)
        parts.append(translate(name, ins))
        asm_code.append(f".p2align 4\no_{name}:\n.byte " + ",".join(str(b) for b in raw))
        print(f"{name}: {len(ins)} instrucciones x86")
    table = ",".join("t_" + n for n, _ in FUNCS)
    open(outdir + "/translated.inc", "w").write(
        "\n\n".join(parts) + f"\n#define NFUNCS {len(FUNCS)}\n"
        f"static uint32_t (*const TFN[])(uint8_t *, const uint32_t *) = {{{table}}};\n")
    reclen = 36 + ARENA
    asm = f""".intel_syntax noprefix
.section .text
.globl _start
_start:
  mov eax,192; mov ebx,{GBASE}; mov ecx,{ARENA}; mov edx,3; mov esi,0x32; mov edi,-1; xor ebp,ebp; int 0x80
  cmp eax,{GBASE}; jne fail
next:
  mov edi,offset rec; mov ebp,{reclen}
rdloop:
  mov eax,3; xor ebx,ebx; mov ecx,edi; mov edx,ebp; int 0x80
  test eax,eax; jle done
  add edi,eax; sub ebp,eax; jnz rdloop
  mov esi,offset rec+36; mov edi,{GBASE}; mov ecx,{ARENA // 4}; cld; rep movsd
  mov ecx,8
pushargs:
  push dword ptr [rec+ecx*4]
  dec ecx; jnz pushargs
  mov eax,dword ptr [rec]; mov eax,dword ptr [table+eax*4]
  call eax
  add esp,32
  mov dword ptr [result],eax
  mov esi,{GBASE}; mov edi,offset result+4; mov ecx,{ARENA // 4}; cld; rep movsd
  mov esi,offset result; mov ebp,{4 + ARENA}
wrloop:
  mov eax,4; mov ebx,1; mov ecx,esi; mov edx,ebp; int 0x80
  test eax,eax; jle fail
  add esi,eax; sub ebp,eax; jnz wrloop
  jmp next
done:
  mov eax,1; xor ebx,ebx; int 0x80
fail:
  mov eax,1; mov ebx,2; int 0x80
{chr(10).join(asm_code)}
.section .data
table: .long {",".join("o_" + n for n, _ in FUNCS)}
.section .bss
rec: .space {reclen}
result: .space {4 + ARENA}
"""
    open(outdir + "/orig.s", "w").write(asm)
    with open(outdir + "/cases.bin", "wb") as f:
        for c in cases():
            f.write(c)


def compare(pa, pb):
    a, b = open(pa, "rb").read(), open(pb, "rb").read()
    rec = 4 + ARENA
    assert len(a) == len(b) == rec * NCASES, (len(a), len(b))
    bad = [0] * len(FUNCS)
    nanonly = [0] * len(FUNCS)
    isnan = lambda v: (v & 0x7F800000) == 0x7F800000 and v & 0x7FFFFF
    kinds = collections.Counter()
    shown = 0
    for n in range(NCASES):
        x, y = a[n * rec:(n + 1) * rec], b[n * rec:(n + 1) * rec]
        if x == y:
            continue
        cs_ = open(pa.rsplit("/", 1)[0] + "/cases.bin", "rb")
        cs_.seek(n * (36 + ARENA))
        inp = struct.unpack(f"<{(36 + ARENA) // 4}I", cs_.read(36 + ARENA))
        for i, (p, q) in enumerate(zip(struct.unpack(f"<{rec // 4}I", x), struct.unpack(f"<{rec // 4}I", y))):
            if p == q:
                continue
            k = ("NaN" if isnan(p) and isnan(q) else
                 "x86 denormal, ARM 0" if (p & 0x7F800000) == 0 and (q & 0x7FFFFFFF) == 0 else
                 "otro")
            kinds[(n % len(FUNCS), k)] += 1
            if k == "otro" and shown < 8:
                shown += 1
                print(f"  caso {n} f{n % 4} palabra {i}: x86 {p:08x} ARM {q:08x}")
    for (f, k), v in sorted(kinds.items()):
        print(f"  {FUNCS[f][0]:11} {k:22} {v} palabras")
    for n in range(NCASES):
        x, y = a[n * rec:(n + 1) * rec], b[n * rec:(n + 1) * rec]
        if x == y:
            continue
        diff = [(p, q) for p, q in zip(struct.unpack(f"<{rec // 4}I", x), struct.unpack(f"<{rec // 4}I", y)) if p != q]
        if all(isnan(p) and isnan(q) for p, q in diff):
            nanonly[n % len(FUNCS)] += 1
        else:
            bad[n % len(FUNCS)] += 1
    for i, (name, _) in enumerate(FUNCS):
        print(f"{name:11} casos {NCASES // len(FUNCS)}  distintos {bad[i]}  solo-signo/carga-NaN {nanonly[i]}")
    # control: las funciones deben haber hecho algo
    cs = open(pa.rsplit("/", 1)[0] + "/cases.bin", "rb").read()
    changed = [0] * len(FUNCS)
    ones = 0
    for n in range(NCASES):
        before = cs[n * (36 + ARENA) + 36:(n + 1) * (36 + ARENA)]
        changed[n % 4] += a[n * rec + 4:(n + 1) * rec] != before
        ones += n % 4 == 2 and a[n * rec:n * rec + 4] == b"\1\0\0\0"
    print("control: casos que modifican memoria", changed, " pointtri verdaderos", ones)


if __name__ == "__main__":
    if sys.argv[1] == "gen":
        gen(sys.argv[2], sys.argv[3])
    else:
        compare(sys.argv[2], sys.argv[3])
