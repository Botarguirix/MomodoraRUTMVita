"""Desensamblado de una funcion de Mac con las referencias PIC resueltas: g_FUNC_* (integrada de CallLegacyFunction), g_VAR_*
(variables), cadenas, constantes double y casillas de GetYYVarRef (vtable[2]). Para reconstruir el GML de una funcion caliente.
Uso: anotar.py MACDB.pickle EJECUTABLE_MAC NOMBRE"""
import pickle, re, struct, subprocess, sys

D = pickle.load(open(sys.argv[1], "rb")); N = D["names"]; segs = D["segs"]
f = open(sys.argv[2], "rb").read()
def off(va):
    for vm, fo, fs, ms, nm in segs:
        if vm <= va < vm + fs: return va - vm + fo
    return None
def u32(va):
    o = off(va); return struct.unpack_from("<I", f, o)[0] if o is not None else None
def f64(va):
    o = off(va); return struct.unpack_from("<d", f, o)[0] if o is not None else None
def cstr(va):
    o = off(va)
    if o is None: return None
    e = f.find(b"\0", o, o + 200)
    s = f[o:e]
    return s.decode("latin-1") if e > o and all(32 <= c < 127 for c in s) else None
out = subprocess.run(["python", "-I", "tools/mixta/dis.py", sys.argv[1], sys.argv[3]], capture_output=True, text=True).stdout.splitlines()
base = {}; reg_base = None; cur = None
for l in out:
    m = re.match(r"\s+([0-9a-f]+) (.*)$", l)
    if not m: print(l); continue
    addr, ins = int(m.group(1), 16), m.group(2).strip()
    if ins.startswith("nop") or "FREE_RValue" in ins: continue
    pm = re.match(r"pop (\w+)", ins)
    if pm and prev_call: base[pm.group(1)] = addr
    prev_call = ins.startswith("call ") and "call 00" in ins and len(ins.split()) == 2
    note = ""
    for r, b in list(base.items()):
        mm = re.search(r"\[" + r + r"\+0x([0-9a-f]+)\]", ins)
        if mm:
            va = b + int(mm.group(1), 16)
            if ins.startswith("lea"):
                s = cstr(va)
                note = f'"{s}"' if s else f"&{va:x}"
            else:
                p = u32(va)
                nm = N.get(p) if p is not None else None
                if nm: note = nm
                elif ins.startswith(("movsd", "addsd", "subsd", "mulsd", "divsd", "ucomisd")): note = f"double {f64(va)!r}"
                else: note = f"[{va:x}]"
    cm = re.search(r"DWORD PTR \[esp\+0x4\],0x([0-9a-f]+)$", ins)
    if cm: note = f"(arg/casilla {int(cm.group(1), 16)})"
    if ins.startswith(("mov ebx,", "mov edi,", "mov esi,", "mov eax,", "mov ecx,", "mov edx,")) and "[" in ins and not note.startswith("_g_"): pass
    print(f"  {addr:x} {ins}" + (f"   ; {note}" if note else ""))
