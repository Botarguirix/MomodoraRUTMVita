"""Traductor estatico x86-32 -> C (prueba 2: llamadas, memoria global, double, x87).

  xlat.py closed DB                      -> estadisticas de funciones traducibles y cerradas
  xlat.py gen DB ELF OUT NROOTS NCASES   -> OUT/xl.inc, OUT/image.bin, OUT/cases.bin, OUT/roots.txt
  xlat.py cmp OUT A.bin B.bin            -> compara registros de salida

Todo lo generado deriva del juego: solo en work/.
"""
import collections, pickle, random, re, struct, sys

WBASE, WEND = 0x08048000, 0x09500000      # ventana de memoria del invitado
WRITABLE = 0x08F59000                     # desde aqui se puede escribir (segmento RW)
ARENA, ARENA_SIZE = 0x09400000, 0x4000
STACKTOP = 0x094FF000
REC_WORDS = 12

R32 = ["eax", "ecx", "edx", "ebx", "esp", "ebp", "esi", "edi"]
R16 = {"ax": "eax", "cx": "ecx", "dx": "edx", "bx": "ebx", "sp": "esp", "bp": "ebp", "si": "esi", "di": "edi"}
R8L = {"al": "eax", "cl": "ecx", "dl": "edx", "bl": "ebx"}
R8H = {"ah": "eax", "ch": "ecx", "dh": "edx", "bh": "ebx"}
SZ = {"BYTE": 8, "WORD": 16, "DWORD": 32, "QWORD": 64, "XMMWORD": 128}
CC = {"o": "of", "no": "!of", "b": "cf", "c": "cf", "nae": "cf", "ae": "!cf", "nb": "!cf", "nc": "!cf",
      "e": "zf", "z": "zf", "ne": "!zf", "nz": "!zf", "be": "(cf|zf)", "na": "(cf|zf)", "a": "!(cf|zf)",
      "nbe": "!(cf|zf)", "s": "sf", "ns": "!sf", "p": "pf", "pe": "pf", "np": "!pf", "po": "!pf",
      "l": "(sf!=of)", "nge": "(sf!=of)", "ge": "(sf==of)", "nl": "(sf==of)", "le": "(zf|(sf!=of))",
      "ng": "(zf|(sf!=of))", "g": "(!zf&&sf==of)", "nle": "(!zf&&sf==of)"}
NOPS = {"nop", "data16", "cld", "fwait", "addr16"}
ALIGNED = {"movaps", "movapd", "movdqa", "andpd", "andnpd", "orpd", "xorpd", "andps", "andnps", "orps", "xorps",
           "por", "pxor", "addpd", "subpd", "punpckldq", "pshufd"}


class Unsupported(Exception):
    pass


def is_addr(s):
    return re.match(r"^[0-9a-f]{6,}$", s.split()[0]) is not None


# ---------------------------------------------------------------- operandos
def split_ops(a):
    outrec, depth, cur = [], 0, ""
    for ch in a:
        if ch == "[":
            depth += 1
        elif ch == "]":
            depth -= 1
        if ch == "," and depth == 0:
            outrec.append(cur.strip())
            cur = ""
        else:
            cur += ch
    if cur.strip():
        outrec.append(cur.strip())
    return outrec


def imm_val(s):
    s = s.strip()
    neg = s.startswith("-")
    v = int(s.lstrip("-"), 0)
    return (-v if neg else v) & 0xFFFFFFFF


def parse(o):
    o = o.strip()
    if o in R32:
        return ("reg", o, 32)
    if o in R16:
        return ("reg16", R16[o], 16)
    if o in R8L:
        return ("reg8", R8L[o], 8)
    if o in R8H:
        return ("reg8h", R8H[o], 8)
    m = re.match(r"^xmm(\d)$", o)
    if m:
        return ("xmm", int(m[1]), 128)
    m = re.match(r"^st(?:\((\d)\))?$", o)
    if m:
        return ("st", int(m[1] or 0), 80)
    if re.match(r"^-?(0x[0-9a-f]+|\d+)$", o):
        return ("imm", imm_val(o), 0)
    m = re.match(r"^(?:(BYTE|WORD|DWORD|QWORD|XMMWORD|TBYTE) PTR )?(?:([a-z]s):)?(.*)$", o)
    size = SZ.get(m[1], 0) if m[1] else 0
    seg, rest = m[2], m[3]
    if seg in ("gs", "fs", "cs") and not (seg == "cs" and False):
        raise Unsupported("segmento " + o)
    if rest.startswith("["):
        inner = rest[1:-1]
    elif re.match(r"^0x[0-9a-f]+$", rest):
        inner = rest
    else:
        raise Unsupported("operando " + o)
    terms = []
    for t in re.findall(r"[+-]?[^+-]+", inner):
        sign = -1 if t.startswith("-") else 1
        t = t.lstrip("+-")
        mm = re.match(r"^(e[a-z]{2}|eiz)\*(\d)$", t)
        if mm:
            if mm[1] != "eiz":
                terms.append(f"{mm[1]}*{mm[2]}u")
        elif t in R32:
            terms.append(t)
        elif t == "eiz":
            pass
        elif re.match(r"^(0x[0-9a-f]+|\d+)$", t):
            terms.append(f"0x{(sign * int(t, 0)) & 0xFFFFFFFF:x}u")
        else:
            raise Unsupported("direccion " + o)
    expr = "(uint32_t)(" + ("+".join(terms) if terms else "0u") + ")"
    return ("mem", expr, size)


def rd(p, size=None):
    k = p[0]
    if k == "reg":
        return p[1]
    if k == "reg16":
        return f"({p[1]}&0xffffu)"
    if k == "reg8":
        return f"({p[1]}&0xffu)"
    if k == "reg8h":
        return f"(({p[1]}>>8)&0xffu)"
    if k == "imm":
        v = p[1]
        if size == 8:
            v &= 0xFF
        elif size == 16:
            v &= 0xFFFF
        return f"0x{v:x}u"
    if k == "mem":
        s = size or p[2]
        return {8: "LD8", 16: "LD16", 32: "LD32"}[s] + f"({p[1]})"
    raise Unsupported("lectura " + str(p))


def wr(p, v):
    k = p[0]
    if k == "reg":
        return f"{p[1]} = (uint32_t)({v});"
    if k == "reg16":
        return f"{p[1]} = ({p[1]}&0xffff0000u)|((uint32_t)({v})&0xffffu);"
    if k == "reg8":
        return f"{p[1]} = ({p[1]}&0xffffff00u)|((uint32_t)({v})&0xffu);"
    if k == "reg8h":
        return f"{p[1]} = ({p[1]}&0xffff00ffu)|(((uint32_t)({v})&0xffu)<<8);"
    if k == "mem":
        return {8: "ST8", 16: "ST16", 32: "ST32"}[p[2]] + f"({p[1]}, {v});"
    raise Unsupported("escritura " + str(p))


def opsize(ps):
    for p in ps:
        if p[0] in ("reg", "reg16", "reg8", "reg8h"):
            return p[2]
    for p in ps:
        if p[0] == "mem" and p[2]:
            return p[2]
    raise Unsupported("tamano")


def szc(size):
    m = {8: "0xffu", 16: "0xffffu", 32: "0xffffffffu"}[size]
    s = {8: "0x80u", 16: "0x8000u", 32: "0x80000000u"}[size]
    return m, s


def flags_szp(r, size):
    m, s = szc(size)
    return f"zf = ({r})==0; sf = (({r})&{s})!=0; pf = !__builtin_parity(({r})&0xffu);"


# ---------------------------------------------------------------- SSE
def x64(p, aligned=False):
    if p[0] == "xmm":
        return f"x{p[1]}.q[0]"
    if p[0] == "mem":
        return f"LD64({p[1]})"
    raise Unsupported("x64 " + str(p))


def x32(p):
    if p[0] == "xmm":
        return f"x{p[1]}.d[0]"
    if p[0] == "mem":
        return f"LD32({p[1]})"
    if p[0] == "reg":
        return p[1]
    raise Unsupported("x32 " + str(p))


def x128(p, op):
    if p[0] == "xmm":
        return f"x{p[1]}"
    if p[0] == "mem":
        return f"LD128A({p[1]})" if op in ALIGNED else f"LD128({p[1]})"
    raise Unsupported("x128")


def sse(op, ps, P):
    d = ps[0]
    if op in ("movsd", "movss", "movq", "movlpd"):
        w = 64 if op in ("movsd", "movq", "movlpd") else 32
        if d[0] == "mem":
            return f"ST{w}({d[1]}, x{ps[1][1]}.{'q' if w == 64 else 'd'}[0]);"
        if ps[1][0] == "mem":
            if op == "movlpd":
                return f"x{d[1]}.q[0] = LD64({ps[1][1]});"
            if w == 64:
                return f"x{d[1]}.q[0] = LD64({ps[1][1]}); x{d[1]}.q[1] = 0;"
            return f"x{d[1]}.q[1] = 0; x{d[1]}.q[0] = LD32({ps[1][1]});"
        if op == "movq":
            return f"x{d[1]}.q[0] = x{ps[1][1]}.q[0]; x{d[1]}.q[1] = 0;"
        if w == 64:
            return f"x{d[1]}.q[0] = x{ps[1][1]}.q[0];"
        return f"x{d[1]}.d[0] = x{ps[1][1]}.d[0];"
    if op in ("movaps", "movapd", "movdqa", "movdqu", "movupd", "movups"):
        if d[0] == "mem":
            return ("ST128A" if op in ALIGNED else "ST128") + f"({d[1]}, x{ps[1][1]});"
        return f"x{d[1]} = {x128(ps[1], op)};"
    if op in ("andpd", "andps", "orpd", "orps", "xorpd", "xorps", "por", "pxor", "andnpd", "andnps"):
        if ps[1][0] == "xmm" and ps[1][1] == d[1] and op in ("xorpd", "xorps", "pxor"):
            return f"x{d[1]}.q[0] = 0; x{d[1]}.q[1] = 0;"
        c = "&" if op.startswith("and") else "^" if "xor" in op else "|"
        neg = "~" if op.startswith("andn") else ""
        return (f"{{ X s = {x128(ps[1], op)}; x{d[1]}.q[0] = ({neg}x{d[1]}.q[0]) {c} s.q[0]; "
                f"x{d[1]}.q[1] = ({neg}x{d[1]}.q[1]) {c} s.q[1]; }}")
    fop = {"add": "add", "sub": "sub", "mul": "mul", "div": "div"}
    if op[:-2] in fop and op[-2:] in ("sd", "ss") and op[:-2] != "":
        f = op[:-2]
        if op.endswith("sd"):
            return f"x{d[1]}.q[0] = DQ(d{f}(QD(x{d[1]}.q[0]), QD({x64(ps[1])})));"
        return f"x{d[1]}.d[0] = FB(f{f}(BF(x{d[1]}.d[0]), BF({x32(ps[1])})));"
    if op in ("addpd", "subpd"):
        f = op[:3]
        return (f"{{ X s = {x128(ps[1], op)}; for (int i = 0; i < 2; i++) "
                f"x{d[1]}.q[i] = DQ(d{f}(QD(x{d[1]}.q[i]), QD(s.q[i]))); }}")
    if op in ("ucomisd", "ucomiss"):
        if op == "ucomisd":
            a, b = f"QD(x{d[1]}.q[0])", f"QD({x64(ps[1])})"
            t = "double"
        else:
            a, b = f"BF(x{d[1]}.d[0])", f"BF({x32(ps[1])})"
            t = "float"
        return (f"{{ {t} a = {a}, b = {b}; int u = (a != a) || (b != b); "
                f"zf = u || a == b; cf = u || a < b; pf = u; sf = 0; of = 0; }}")
    m = re.match(r"^cmp(n?)(eq|lt|le|neq|nlt|nle|ord|unord)(sd|ss)$", op)
    if m:
        pred = {"eq": "a == b", "lt": "a < b", "le": "a <= b", "neq": "!(a == b)", "nlt": "!(a < b)",
                "nle": "!(a <= b)", "ord": "(a == a && b == b)", "unord": "(a != a || b != b)"}[m[1] + m[2]]
        if m[3] == "sd":
            return (f"{{ double a = QD(x{d[1]}.q[0]), b = QD({x64(ps[1])}); "
                    f"x{d[1]}.q[0] = ({pred}) ? ~0ull : 0ull; }}")
        return (f"{{ float a = BF(x{d[1]}.d[0]), b = BF({x32(ps[1])}); "
                f"x{d[1]}.d[0] = ({pred}) ? ~0u : 0u; }}")
    if op == "cvtsi2sd":
        return f"x{d[1]}.q[0] = DQ((double)(int32_t){rd(ps[1], 32)});"
    if op == "cvtsi2ss":
        return f"x{d[1]}.d[0] = FB((float)(int32_t){rd(ps[1], 32)});"
    if op == "cvtsd2ss":
        return f"x{d[1]}.d[0] = FB((float)QD({x64(ps[1])}));"
    if op == "cvtss2sd":
        return f"x{d[1]}.q[0] = DQ((double)BF({x32(ps[1])}));"
    if op == "cvttsd2si":
        return wr(d, f"cvtt_d(QD({x64(ps[1])}))")
    if op == "cvttss2si":
        return wr(d, f"cvtt_f(BF({x32(ps[1])}))")
    if op == "sqrtss":
        return f"x{d[1]}.d[0] = FB(fsqrt86(BF({x32(ps[1])})));"
    if op == "movd":
        if d[0] == "xmm":
            return f"x{d[1]}.q[1] = 0; x{d[1]}.q[0] = {x32(ps[1])};"
        return wr(d, f"x{ps[1][1]}.d[0]")
    if op == "pshufd":
        n = ps[2][1]
        return (f"{{ X s = {x128(ps[1], op)}, t; for (int i = 0; i < 4; i++) "
                f"t.d[i] = s.d[({n}u >> (2*i)) & 3]; x{d[1]} = t; }}")
    if op == "punpckldq":
        return (f"{{ X s = {x128(ps[1], op)}, t; t.d[0] = x{d[1]}.d[0]; t.d[1] = s.d[0]; "
                f"t.d[2] = x{d[1]}.d[1]; t.d[3] = s.d[1]; x{d[1]} = t; }}")
    raise Unsupported("sse " + op)


# ---------------------------------------------------------------- x87
def x87(op, ps):
    if op == "fstp" and ps and ps[0][0] == "st":
        if ps[0][1] == 0:
            return "FPOP();"
        return f"{{ ST(c,{ps[0][1]}) = ST(c,0); FPOP(); }}"
    if op in ("fstp", "fst"):
        p = ps[0]
        pop = " FPOP();" if op == "fstp" else ""
        if p[0] != "mem" or p[2] not in (32, 64):
            raise Unsupported("fst " + str(p))
        return f"F87ST{p[2]}({p[1]});{pop}"
    if op == "fld":
        p = ps[0]
        if p[0] == "st":
            return f"{{ F87 t = ST(c,{p[1]}); FPUSH(t); }}"
        if p[0] == "mem" and p[2] in (32, 64):
            return f"F87LD{p[2]}({p[1]});"
        raise Unsupported("fld")
    if op == "fild":
        p = ps[0]
        if p[2] == 32:
            return f"FPUSHI((int64_t)(int32_t)LD32({p[1]}));"
        if p[2] == 64:
            return f"FPUSHI((int64_t)LD64({p[1]}));"
        raise Unsupported("fild")
    if op == "fistp":
        p = ps[0]
        if p[2] in (32, 64):
            return f"F87IST{p[2]}({p[1]}); FPOP();"
        raise Unsupported("fistp")
    if op == "fldz":
        return "FPUSHI(0);"
    if op == "fld1":
        return "FPUSHI(1);"
    if op == "fldcw":
        return f"c->fcw = (uint16_t)LD16({ps[0][1]});"
    if op == "fnstcw":
        return f"ST16({ps[0][1]}, c->fcw);"
    raise Unsupported("x87 " + op)


# ---------------------------------------------------------------- enteros
def arith(op, ps, a_expr=None):
    size = opsize(ps)
    m, s = szc(size)
    d = ps[0]
    a = rd(d, size)
    b = rd(ps[1], size) if len(ps) > 1 else "1u"
    if op in ("add", "adc", "inc"):
        carry = "+cf" if op == "adc" else ""
        keepcf = op == "inc"
        cfx = "" if keepcf else f"cf = (t >> {size}) & 1;"
        return (f"{{ uint32_t a = {a}, b = {b}; uint64_t t = (uint64_t)a + b{carry}; uint32_t r = (uint32_t)t & {m}; "
                f"{cfx} of = ((a^r)&(b^r)&{s})!=0; {flags_szp('r', size)} {wr(d, 'r')} }}")
    if op in ("sub", "sbb", "cmp", "dec"):
        borrow = "+cf" if op == "sbb" else ""
        cfx = "" if op == "dec" else "cf = (uint64_t)a < (uint64_t)b" + borrow + ";"
        store = "" if op == "cmp" else wr(d, "r")
        return (f"{{ uint32_t a = {a}, b = {b}; uint32_t r = (uint32_t)((uint64_t)a - b{'-cf' if borrow else ''}) & {m}; "
                f"{cfx} of = ((a^b)&(a^r)&{s})!=0; {flags_szp('r', size)} {store} }}")
    if op in ("and", "or", "xor", "test"):
        c = {"and": "&", "test": "&", "or": "|", "xor": "^"}[op]
        store = "" if op == "test" else wr(d, "r")
        return f"{{ uint32_t r = ({a} {c} {b}) & {m}; cf = 0; of = 0; {flags_szp('r', size)} {store} }}"
    if op == "neg":
        return (f"{{ uint32_t a = {a}; uint32_t r = (0u - a) & {m}; cf = a != 0; of = a == {s}; "
                f"{flags_szp('r', size)} {wr(d, 'r')} }}")
    if op == "not":
        return wr(d, f"(~{a}) & {m}")
    raise Unsupported(op)


def shift(op, ps):
    size = opsize(ps)
    m, s = szc(size)
    d = ps[0]
    cnt = "1u" if len(ps) == 1 else ("(ecx&0xffu)" if ps[1][0] == "reg8" and ps[1][1] == "ecx" else rd(ps[1], 8))
    a = rd(d, size)
    if op == "shl":
        body = (f"uint32_t r = (uint32_t)(((uint64_t)a << n) & {m}); cf = (uint32_t)(((uint64_t)a << n) >> {size}) & 1; "
                f"if (n == 1) of = ((r&{s})!=0) ^ cf;")
    elif op == "shr":
        body = f"uint32_t r = (uint32_t)(((uint64_t)a) >> n); cf = (uint32_t)((uint64_t)a >> (n-1)) & 1; if (n == 1) of = (a&{s})!=0;"
    elif op == "sar":
        sx = f"(int64_t)(int32_t)(a << {32 - size}) >> {32 - size}" if size < 32 else "(int64_t)(int32_t)a"
        body = f"int64_t sa = {sx}; uint32_t r = (uint32_t)(sa >> n) & {m}; cf = (uint32_t)(sa >> (n-1)) & 1; if (n == 1) of = 0;"
    elif op in ("rol", "ror") and size == 32:
        if op == "rol":
            body = "uint32_t r = (a << (n&31)) | (a >> ((32-n)&31)); cf = r & 1;"
        else:
            body = "uint32_t r = (a >> (n&31)) | (a << ((32-n)&31)); cf = r >> 31;"
        return f"{{ uint32_t a = {a}, n = {cnt} & 31; if (n) {{ {body} {wr(d, 'r')} }} }}"
    else:
        raise Unsupported(op + str(size))
    return f"{{ uint32_t a = {a}, n = {cnt} & 31; if (n) {{ {body} {flags_szp('r', size)} {wr(d, 'r')} }} }}"


def tr(op, args, ins_addr, nxt, P):
    """Devuelve el C de una instruccion (sin saltos ni llamadas)."""
    ps = [parse(x) for x in split_ops(args)] if args else []
    # "mov ds:0x...,eax": la memoria sin PTR toma el tamano del registro
    regsz = [p[2] for p in ps if p[0] in ("reg", "reg16", "reg8", "reg8h")]
    if regsz and op not in ("movzx", "movsx") and not op.startswith(("cvt", "f")):
        ps = [("mem", p[1], regsz[0]) if p[0] == "mem" and p[2] == 0 else p for p in ps]
    if op in NOPS or (op == "xchg" and args == "ax,ax"):
        return ";"
    if op == "lea" and ps[1][0] == "mem":
        return wr(ps[0], ps[1][1])
    if any(p[0] == "xmm" for p in ps) or op in ("cvttsd2si", "cvttss2si", "cvtsi2sd", "cvtsi2ss", "movd"):
        return sse(op, ps, P)
    if op.startswith("f"):
        return x87(op, ps)
    if op == "mov":
        size = opsize(ps)
        return wr(ps[0], rd(ps[1], size))
    if op in ("movzx", "movsx"):
        ss = ps[1][2] if ps[1][0] != "mem" else ps[1][2]
        v = rd(ps[1], ss)
        if op == "movsx":
            v = f"(uint32_t)(int32_t)(int{ss}_t){v}"
        return wr(ps[0], v)
    if op in ("add", "adc", "sub", "sbb", "cmp", "and", "or", "xor", "test", "neg", "not", "inc", "dec"):
        return arith(op, ps)
    if op in ("shl", "sal", "shr", "sar", "rol", "ror"):
        return shift("shl" if op == "sal" else op, ps)
    if op in ("shld", "shrd"):
        d, s_ = ps[0], ps[1]
        cnt = "(ecx&0xffu)" if ps[2][0] == "reg8" else rd(ps[2], 8)
        if op == "shld":
            body = "uint32_t r = (a << n) | (b >> (32-n)); cf = (a >> (32-n)) & 1;"
        else:
            body = "uint32_t r = (a >> n) | (b << (32-n)); cf = (a >> (n-1)) & 1;"
        return (f"{{ uint32_t a = {rd(d, 32)}, b = {rd(s_, 32)}, n = {cnt} & 31; if (n) {{ {body} "
                f"{flags_szp('r', 32)} {wr(d, 'r')} }} }}")
    if op == "imul":
        if len(ps) == 1:
            return (f"{{ int64_t p = (int64_t)(int32_t)eax * (int32_t){rd(ps[0], 32)}; eax = (uint32_t)p; "
                    f"edx = (uint32_t)((uint64_t)p >> 32); cf = of = p != (int32_t)p; }}")
        s1, s2 = (ps[0], ps[1]) if len(ps) == 2 else (ps[1], ps[2])
        return (f"{{ int64_t p = (int64_t)(int32_t){rd(s1, 32)} * (int32_t){rd(s2, 32)}; "
                f"cf = of = p != (int32_t)p; {wr(ps[0], '(uint32_t)p')} }}")
    if op == "mul" and opsize(ps) == 32:
        return (f"{{ uint64_t p = (uint64_t)eax * {rd(ps[0], 32)}; eax = (uint32_t)p; edx = (uint32_t)(p >> 32); "
                f"cf = of = edx != 0; }}")
    if op == "div" and opsize(ps) == 32:
        return (f"{{ uint32_t dv = {rd(ps[0], 32)}; uint64_t n = ((uint64_t)edx << 32) | eax; "
                f"if (!dv || n / dv > 0xffffffffull) FAULT(8); eax = (uint32_t)(n / dv); edx = (uint32_t)(n % dv); }}")
    if op == "idiv" and opsize(ps) == 32:
        return (f"{{ int64_t dv = (int32_t){rd(ps[0], 32)}; int64_t n = (int64_t)(((uint64_t)edx << 32) | eax); "
                f"if (!dv || (n == INT64_MIN) || n / dv > INT32_MAX || n / dv < INT32_MIN) FAULT(8); "
                f"eax = (uint32_t)(n / dv); edx = (uint32_t)(n % dv); }}")
    if op == "cdq":
        return "edx = (uint32_t)((int32_t)eax >> 31);"
    if op.startswith("set") and op[3:] in CC:
        return wr(ps[0], CC[op[3:]])
    if op.startswith("cmov") and op[4:] in CC:
        return f"if ({CC[op[4:]]}) {{ {wr(ps[0], rd(ps[1], 32))} }}"
    if op == "xchg":
        size = opsize(ps)
        return f"{{ uint32_t a = {rd(ps[0], size)}, b = {rd(ps[1], size)}; {wr(ps[0], 'b')} {wr(ps[1], 'a')} }}"
    if op == "push":
        v = rd(ps[0], 32)
        return f"{{ uint32_t v = {v}; esp -= 4; ST32(esp, v); }}"
    if op == "pop":
        return f"{{ uint32_t v = LD32(esp); esp += 4; {wr(ps[0], 'v')} }}"
    if op == "leave":
        return "esp = ebp; ebp = LD32(esp); esp += 4;"
    if op == "bt":
        return f"cf = ({rd(ps[0], 32)} >> ({rd(ps[1], 32)} & 31)) & 1;"
    if op == "bsr":
        return f"{{ uint32_t v = {rd(ps[1], 32)}; zf = v == 0; if (v) {{ {wr(ps[0], '31 - __builtin_clz(v)')} }} }}"
    if op == "rep stos":
        w = ps[0][2]
        src = {8: "(eax&0xffu)", 32: "eax", 16: "(eax&0xffffu)"}[w]
        st = {8: "ST8", 16: "ST16", 32: "ST32"}[w]
        return f"while (ecx) {{ {st}(edi, {src}); edi += {w // 8}; ecx--; }}"
    if op == "rep movs":
        w = ps[0][2]
        ld, st = {8: ("LD8", "ST8"), 16: ("LD16", "ST16"), 32: ("LD32", "ST32")}[w]
        return f"while (ecx) {{ {st}(edi, {ld}(esi)); edi += {w // 8}; esi += {w // 8}; ecx--; }}"
    if op in ("hlt", "ud2"):
        return "FAULT(11);"
    raise Unsupported(op + " " + args)


# ---------------------------------------------------------------- funciones
IMAGE = None  # bytes de la imagen, para leer tablas de switch


def jump_table(ins, i, idx):
    """'jmp DWORD PTR [r*4+T]' precedido de 'cmp r,N' + 'ja': devuelve destinos o None."""
    m = re.match(r"^DWORD PTR (?:ds:)?\[(e[a-z]{2})\*4\+(0x[0-9a-f]+)\]$", ins[i][3])
    if not m or IMAGE is None:
        return None
    reg, table = m[1], int(m[2], 16)
    for j in range(i - 1, max(-1, i - 12), -1):
        op, x = ins[j][2], ins[j][3]
        mm = re.match(r"^(e[a-z]{2}),(0x[0-9a-f]+)$", x)
        if op == "cmp" and mm and mm[1] == reg:
            n = int(mm[2], 16) + 1
            if n > 4096 or not WBASE <= table < WEND:
                return None
            ts = list(struct.unpack_from(f"<{n}I", IMAGE, table - WBASE))
            return ts if all(t in idx for t in ts) else None
    return None


TRAP_IMPORTS = {"_Unwind_Resume", "__cxa_rethrow", "__cxa_throw", "abort", "__stack_chk_fail"}
NATIVE_IMPORTS = set()  # se rellena si se permiten importadas implementadas en el runtime


class Func:
    def __init__(self, start, ins, funcs, plt):
        self.start, self.ins = start, ins
        self.calls, self.err, self.code = set(), None, None
        self.imports, self.indirect = set(), 0
        idx = {a: i for i, (a, _, _, _) in enumerate(ins)}
        tables = {}
        end = ins[-1][0] + ins[-1][1] if ins else start
        # alcance desde la entrada (los landing pads de excepciones quedan fuera)
        reach, todo, targets = set(), [0], set()
        try:
            while todo:
                i = todo.pop()
                if i in reach or i >= len(ins):
                    if i >= len(ins):
                        raise Unsupported("cae fuera de la funcion")
                    continue
                reach.add(i)
                a, n, op, x = ins[i]
                if op in ("ret", "repz ret", "hlt", "ud2"):
                    continue
                if op == "jmp" and not is_addr(x):
                    ts = jump_table(ins, i, idx)
                    if ts is not None:
                        tables[a] = ts
                        for t in ts:
                            targets.add(t)
                            todo.append(idx[t])
                        continue
                    self.indirect += 1   # salto indirecto = llamada indirecta en cola
                    continue
                if op == "jmp" or (op.startswith("j") and op[1:] in CC):
                    if not is_addr(x):
                        raise Unsupported("salto indirecto")
                    t = int(x.split()[0], 16)
                    if t in idx:
                        targets.add(t)
                        todo.append(idx[t])
                    elif op == "jmp" and t in funcs:
                        self.calls.add(t)
                    else:
                        raise Unsupported("salto fuera %x" % t)
                    if op == "jmp":
                        continue
                if op == "call":
                    if not is_addr(x):
                        self.indirect += 1
                        # puntero global con valor conocido: mov r,ds:A ... call r
                        if x in R32 and IMAGE is not None:
                            for j in range(i - 1, max(-1, i - 16), -1):
                                mm = re.match(r"^(e[a-z]{2}),(?:DWORD PTR )?ds:(0x[0-9a-f]+)$", ins[j][3])
                                if ins[j][2] == "mov" and mm and mm[1] == x:
                                    g = int(mm[2], 16)
                                    if WBASE <= g < WEND - 4:
                                        v = struct.unpack_from("<I", IMAGE, g - WBASE)[0]
                                        if v in funcs:
                                            self.calls.add(v)
                                    break
                                if ins[j][3].startswith(x + ","):
                                    break
                        todo.append(i + 1)
                        continue
                    t = int(x.split()[0], 16)
                    if t in funcs:
                        self.calls.add(t)
                    elif t in plt and plt[t] in TRAP_IMPORTS:
                        continue          # no vuelve: se traduce como fallo
                    elif t in plt and plt[t] in NATIVE_IMPORTS:
                        self.imports.add(plt[t])
                    elif t in plt:
                        raise Unsupported("importada " + plt[t])
                    else:
                        raise Unsupported("llamada a %x" % t)
                todo.append(i + 1)
            self.reach = reach
            self.targets = targets
            outrec = []
            for i, (a, n, op, x) in enumerate(ins):
                if i not in reach:
                    continue
                if a in targets:
                    outrec.append(f"L{a:x}:;")
                nxt = a + n
                if op in ("ret", "repz ret"):
                    extra = int(x, 0) if x else 0
                    outrec.append(f"  esp += {4 + extra}; SAVE(); return;")
                elif op == "jmp" and a in tables:
                    sw = " ".join(f"case {k}: goto L{t:x};" for k, t in enumerate(tables[a]))
                    reg = re.match(r"^DWORD PTR (?:ds:)?\[(e[a-z]{2})", x)[1]
                    outrec.append(f"  switch ({reg}) {{ {sw} default: FAULT(11); }}")
                elif op == "jmp" and not is_addr(x):
                    p = parse(x)
                    outrec.append(f"  {{ uint32_t t = {rd(p, 32)}; SAVE(); CALLI(c, t); return; }}")
                elif op == "call" and not is_addr(x):
                    p = parse(x)
                    outrec.append(f"  {{ uint32_t t = {rd(p, 32)}; esp -= 4; ST32(esp, 0x{nxt:x}u); SAVE(); "
                               f"CALLI(c, t); LOAD(); }}")
                elif op == "call" and int(x.split()[0], 16) in plt:
                    t = int(x.split()[0], 16)
                    nm = plt[t]
                    if nm in TRAP_IMPORTS:
                        outrec.append("  FAULT(6);")
                    else:
                        outrec.append(f"  esp -= 4; ST32(esp, 0x{nxt:x}u); SAVE(); IMP_{nm}(c); LOAD();")
                elif op == "jmp":
                    t = int(x.split()[0], 16)
                    if t in idx:
                        outrec.append(f"  goto L{t:x};" if t <= a else f"  goto L{t:x};")
                        if t <= a:
                            outrec.insert(-1, "  BUDGET();")
                    else:
                        outrec.append(f"  SAVE(); F_{t:x}(c); return;")
                elif op.startswith("j") and op[1:] in CC:
                    t = int(x.split()[0], 16)
                    b = " BUDGET();" if t <= a else ""
                    outrec.append(f"  if ({CC[op[1:]]}) {{{b} goto L{t:x}; }}")
                elif op == "call":
                    t = int(x.split()[0], 16)
                    outrec.append(f"  esp -= 4; ST32(esp, 0x{nxt:x}u); SAVE(); F_{t:x}(c); LOAD();")
                else:
                    try:
                        outrec.append("  " + tr(op, x, a, nxt, None))
                    except Unsupported:
                        raise
                    except Exception as e:
                        raise Unsupported(f"{op} {x} ({type(e).__name__})")
            self.code = outrec
        except Unsupported as e:
            self.err = str(e)

    def emit(self):
        return (f"static void F_{self.start:x}(CPU *c) {{\n  DECL(); LOAD(); BUDGET();\n" + "\n".join(self.code) +
                "\n  FAULT(4);\n}\n")


def load_all(db, elf=None):
    global IMAGE
    D = pickle.load(open(db, "rb"))
    funcs, plt = D["funcs"], D["plt"]
    if elf:
        IMAGE = bytes(build_image(elf))
    F = {s: Func(s, ins, funcs, plt) for s, ins in funcs.items()}
    # cerradas: traducibles y todo lo que llaman tambien
    bad = {s for s, f in F.items() if f.err}
    callers = collections.defaultdict(set)
    for s, f in F.items():
        for t in f.calls:
            callers[t].add(s)
    todo = list(bad)
    while todo:
        t = todo.pop()
        for s in callers[t]:
            if s not in bad:
                bad.add(s)
                todo.append(s)
    return F, bad


def closure(F, root):
    seen, todo = set(), [root]
    while todo:
        s = todo.pop()
        if s not in seen:
            seen.add(s)
            todo.extend(F[s].calls)
    return seen


def closed_stats(db, elf):
    F, bad = load_all(db, elf)
    print("con llamadas/saltos indirectos:", sum(1 for f in F.values() if not f.err and f.indirect))
    errs = collections.Counter(re.sub(r"[0-9a-f]{6,}", "X", f.err.split(" ")[0] + " " + " ".join(f.err.split(" ")[1:2]))
                               for f in F.values() if f.err)
    ins = lambda s: len(F[s].ins)
    total = sum(ins(s) for s in F)
    print(f"funciones {len(F)}; traducibles {sum(1 for f in F.values() if not f.err)} "
          f"({100 * sum(ins(s) for s, f in F.items() if not f.err) / total:.1f}% de instrucciones)")
    print(f"cerradas (con todo lo que llaman) {len(F) - len(bad)}")
    print("motivos:", errs.most_common(15))
    imp = collections.Counter(f.err.split(" ", 1)[1] for f in F.values() if f.err and f.err.startswith("importada"))
    print("importadas que bloquean:", imp.most_common(25))


# ---------------------------------------------------------------- generacion de la prueba
def build_image(elf):
    b = open(elf, "rb").read()
    phoff, = struct.unpack_from("<I", b, 28)
    phentsize, phnum = struct.unpack_from("<HH", b, 42)
    img = bytearray(WEND - WBASE)
    for i in range(phnum):
        t, off, va, pa, fsz, msz, fl, al = struct.unpack_from("<8I", b, phoff + i * phentsize)
        if t == 1:
            img[va - WBASE:va - WBASE + fsz] = b[off:off + fsz]
    return img


NATIVE_S = """# Arnes nativo x86 (Linux, sin libc): carga la imagen en sus direcciones reales y llama a las raices.
.intel_syntax noprefix
.globl _start
.text
_start:
  mov eax,192; mov ebx,{WBASE}; mov ecx,{WSIZE}; mov edx,7; mov esi,0x32; mov edi,-1; xor ebp,ebp; int 0x80
  cmp eax,{WBASE}; jne fail
  mov eax,5; mov ebx,offset imgpath; xor ecx,ecx; xor edx,edx; int 0x80
  test eax,eax; js fail
  mov ebx,eax; mov ecx,{WBASE}; mov edx,{WSIZE}
rdimg:
  mov eax,3; int 0x80
  test eax,eax; jle rdimg_done
  add ecx,eax; sub edx,eax; jnz rdimg
rdimg_done:
  test edx,edx; jnz fail
  mov eax,125; mov ebx,{WBASE}; mov ecx,{WRSIZE}; mov edx,5; int 0x80
  test eax,eax; jnz fail
  cld
  mov esi,{WRITABLE}; mov edi,offset savebuf; mov ecx,{SAVE4}; rep movsd
  mov eax,125; mov ebx,offset savebuf; mov ecx,{SAVE}; mov edx,1; int 0x80
  test eax,eax; jnz fail
  mov eax,186; mov ebx,offset altss; xor ecx,ecx; int 0x80
  mov edi,offset sigs
siglp:
  mov ebx,[edi]; test ebx,ebx; jz next
  mov eax,174; mov ecx,offset sa; xor edx,edx; mov esi,8; int 0x80
  add edi,4; jmp siglp
next:
  mov edi,offset rec_in; mov ebp,{RECIN}
rdlp:
  mov eax,3; xor ebx,ebx; mov ecx,edi; mov edx,ebp; int 0x80
  test eax,eax; jle done
  add edi,eax; sub ebp,eax; jnz rdlp
  cld
  mov esi,offset savebuf; mov edi,{WRITABLE}; mov ecx,{SAVE4}; rep movsd
  mov esi,offset rec_in+36; mov edi,{ARENA}; mov ecx,{ARENA4}; rep movsd
  mov edi,offset outrec; xor eax,eax; mov ecx,12; rep stosd
  mov eax,104; xor ebx,ebx; mov ecx,offset itv_on; xor edx,edx; int 0x80
  mov eax,[rec_in]; mov eax,[roots+eax*4]; mov [target],eax
  mov [saved_esp],esp
  finit; fldcw [cw]; ldmxcsr [mx]
  pxor xmm0,xmm0; pxor xmm1,xmm1; pxor xmm2,xmm2; pxor xmm3,xmm3
  pxor xmm4,xmm4; pxor xmm5,xmm5; pxor xmm6,xmm6; pxor xmm7,xmm7
  mov esp,{STACKTOP}
  mov ecx,8
pushlp:
  push dword ptr [rec_in+ecx*4]
  dec ecx; jnz pushlp
  xor eax,eax; xor ebx,ebx; xor ecx,ecx; xor edx,edx; xor esi,esi; xor edi,edi; xor ebp,ebp
  push offset retpoint
  jmp dword ptr [target]
.globl retpoint
retpoint:
  mov [outrec+4],eax; mov [outrec+8],edx; mov [outrec+12],ebx; mov [outrec+16],esi
  mov [outrec+20],edi; mov [outrec+24],ebp; mov [outrec+28],esp
  mov esp,[saved_esp]
  fnstsw ax; shr eax,11; and eax,7; mov [outrec+32],eax
  jz common
  fstp qword ptr [outrec+36]
  jmp common
handler:
  mov eax,[esp+4]
  mov esp,[saved_esp]
  cld
  mov edi,offset outrec; mov edx,eax; xor eax,eax; mov ecx,12; rep stosd
  mov [outrec],edx
common:
  mov eax,104; xor ebx,ebx; mov ecx,offset itv_off; xor edx,edx; int 0x80
  finit; cld; ldmxcsr [mx]
  mov dword ptr [{STACKTOP}-36],0
  mov esi,{WRITABLE}; mov ecx,{SAVE4}; mov eax,2166136261
hashlp:
  xor eax,[esi]; imul eax,eax,16777619; add esi,4; dec ecx; jnz hashlp
  mov [outrec+44],eax
  mov esi,offset outrec; mov ebp,48
wrlp:
  mov eax,4; mov ebx,1; mov ecx,esi; mov edx,ebp; int 0x80
  test eax,eax; jle fail
  add esi,eax; sub ebp,eax; jnz wrlp
  jmp next
done:
  mov eax,1; xor ebx,ebx; int 0x80
fail:
  mov eax,1; mov ebx,2; int 0x80
.data
imgpath: .asciz "image.bin"
cw: .short 0x037f
.p2align 2
mx: .long 0x1f80
sigs: .long 4,5,7,8,11,14,0
sa: .long handler, 0x48000000, 0, 0, 0
altss: .long altstack, 0, 65536
itv_on: .long 0, 0, 0, 500000
itv_off: .long 0, 0, 0, 0
roots: .long {ROOTS}
.bss
.p2align 4
saved_esp: .space 4
target: .space 4
outrec: .space 48
rec_in: .space {RECIN}
altstack: .space 65536
.p2align 12
savebuf: .space {SAVE}
"""


def gen(db, elf, outrec, nroots, ncases):
    F, bad = load_all(db, elf)
    rnd = random.Random(2026)
    cand = sorted(s for s in F if s not in bad and F[s].calls and len(F[s].ins) >= 20)
    roots = rnd.sample(cand, min(nroots, len(cand)))
    need = set()
    for r in roots:
        need |= closure(F, r)
    code = ["/* generado por xlat.py: deriva del juego, solo local */"]
    code += [f"static void F_{s:x}(CPU *c);" for s in sorted(need)]
    code += [F[s].emit() for s in sorted(need)]
    code.append(f"#define NROOTS {len(roots)}")
    code.append("static void (*const ROOTS[])(CPU *) = {" + ",".join(f"F_{r:x}" for r in roots) + "};")
    code.append("static const uint32_t ROOTADDR[] = {" + ",".join(f"0x{r:x}u" for r in roots) + "};")
    code.append(f"#define XL_N {len(need)}")
    code.append("static const uint32_t XL_ADDR[] = {" + ",".join(f"0x{s:x}u" for s in sorted(need)) + "};")
    code.append("static void (*const XL_FN[])(CPU *) = {" + ",".join(f"F_{s:x}" for s in sorted(need)) + "};")
    open(outrec + "/xl.inc", "w").write("\n".join(code))
    open(outrec + "/native.s", "w").write(NATIVE_S.format(
        WBASE=WBASE, WSIZE=WEND - WBASE, WRITABLE=WRITABLE, WRSIZE=WRITABLE - WBASE, SAVE=WEND - WRITABLE,
        SAVE4=(WEND - WRITABLE) // 4, ARENA=ARENA, ARENA4=ARENA_SIZE // 4, STACKTOP=STACKTOP,
        RECIN=36 + ARENA_SIZE, ROOTS=",".join(f"0x{r:x}" for r in roots)))
    open(outrec + "/image.bin", "wb").write(build_image(elf))
    open(outrec + "/roots.txt", "w").write("\n".join(f"{r:x} {len(closure(F, r))}" for r in roots))
    with open(outrec + "/cases.bin", "wb") as f:
        for n in range(ncases):
            ri = n % len(roots)
            def word(r):
                k = r.random()
                if k < 0.35:
                    return ARENA + 4 * r.randrange(ARENA_SIZE // 4 - 16)
                if k < 0.55:
                    return r.randint(-4, 64) & 0xFFFFFFFF
                if k < 0.70:
                    return struct.unpack("<I", struct.pack("<f", r.uniform(-50, 50)))[0]
                if k < 0.80:
                    return 0
                return r.getrandbits(32)
            args = [word(rnd) for _ in range(8)]
            arena = [word(rnd) for _ in range(ARENA_SIZE // 4)]
            f.write(struct.pack("<9I", ri, *args) + struct.pack(f"<{ARENA_SIZE // 4}I", *arena))
    lines = sum(len(F[s].code) for s in need)
    print(f"raices {len(roots)}; funciones en el cierre {len(need)}; instrucciones {sum(len(F[s].reach) for s in need)}")


def cmp(outrec, pa, pb):
    a, b = open(pa, "rb").read(), open(pb, "rb").read()
    n = len(a) // (4 * REC_WORDS)
    assert len(a) == len(b), (len(a), len(b))
    roots = [l.split() for l in open(outrec + "/roots.txt")]
    st = collections.Counter()
    per = collections.defaultdict(collections.Counter)
    for i in range(n):
        x = struct.unpack_from(f"<{REC_WORDS}I", a, i * 4 * REC_WORDS)
        y = struct.unpack_from(f"<{REC_WORDS}I", b, i * 4 * REC_WORDS)
        r = i % len(roots)
        if x[0] == 0 and y[0] == 0:
            k = "ok iguales" if x == y else "ok DISTINTOS"
        elif x[0] and y[0]:
            k = "ambos fallan" if x[0] == y[0] or 14 in (x[0], y[0]) else f"fallan distinto {x[0]}/{y[0]}"
        elif y[0] == 12:
            k = "destino indirecto fuera del lote"
        else:
            k = f"solo uno falla {x[0]}/{y[0]}"
        st[k] += 1
        per[r][k] += 1
        if k == "ok DISTINTOS" and st[k] <= 5:
            print("  caso", i, "raiz", roots[r][0], [f"{p:08x}/{q:08x}" for p, q in zip(x, y) if p != q])
    print("casos", n, dict(st))
    okroots = sum(1 for r in per if per[r]["ok iguales"] > 0)
    print("raices con algun caso valido e igual:", okroots, "de", len(roots))


if __name__ == "__main__":
    c = sys.argv[1]
    if c == "closed":
        closed_stats(sys.argv[2], sys.argv[3])
    elif c == "gen":
        gen(sys.argv[2], sys.argv[3], sys.argv[4], int(sys.argv[5]), int(sys.argv[6]))
    else:
        cmp(sys.argv[2], sys.argv[3], sys.argv[4])
