"""M4: huella del Momodora ORIGINAL de Linux (32 bits, YYC) siguiendo work/m4/guion.txt, sin tocar su codigo en disco.
Mini depurador con ptrace: puntos de ruptura (int3) en funciones gml_* (direcciones de work/linux_gml.tsv):
  - gml_Object_oPlayer_Step_1 (Begin Step): estado del jugador al entrar, igual que YYC_HUELLA en nuestro runner;
  - gml_Object_oMain_Step_0: una vez por frame; ahi se inyectan con XTest las teclas del frame siguiente;
  - gml_Room_<sala>_Create y los Step de los objetos de las lineas "sin": para decidir cuando empieza la fase 2.
Campos de CInstance (del ejecutable de Mac, GV_X etc.; mismo runner 1.4): x +0x88, y +0x8c (float), sprite_index +0x60 (int),
image_index +0x64, hspeed +0xb4, vspeed +0xb8 (float).
Uso (WSL, dentro de Xvfb :99 ya lanzado por huella_orig.sh): python3 -I huella_orig.py ELF LINUX_GML.tsv GUION SALIDA_DIR FRAMES [CAPTURA_CADA]"""
import ctypes, os, signal, struct, sys, time, zlib

elf, tsv, guion, out, nframes = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4], int(sys.argv[5])
cada = int(sys.argv[6]) if len(sys.argv) > 6 else 0
ADELANTO = int(os.environ.get("M4_ADELANTO", "1"))
LAT_X = int(os.environ.get("M4_LATENCIA_X", "0"))   # 0: el desfase de 2 era el frame de mas en rmInit del runner (corregido)
os.makedirs(out, exist_ok=True)
addr = {}
for ln in open(tsv):
    a, n = ln.split()
    addr[n] = int(a, 16)

# ---- guion (mismo formato que VS_GUION en runner/src/main_pc.cpp)
per, du1, esp1, k1, k2 = 40, 6, 0, 13, 65
sala, sin, ev, objn = "", [], [], "oPlayer"
for ln in open(guion):
    w = ln.split()
    if not w or w[0].startswith("#"): continue
    if w[0] == "fase1": per, du1, esp1, k1, k2 = map(int, w[1:6])
    elif w[0] == "sala": sala = w[1]
    elif w[0] == "sin": sin.append(w[1])
    elif w[0] == "objeto": objn = w[1]
    else: ev.append(tuple(map(int, w[:3])))
VK = {13: "Return", 27: "Escape", 37: "Left", 38: "Up", 39: "Right", 40: "Down"}
keysym = lambda k: VK.get(k, chr(k).lower())

# ---- X: teclas y capturas
x = ctypes.CDLL("libX11.so.6"); xt = ctypes.CDLL("libXtst.so.6")
x.XOpenDisplay.restype = ctypes.c_void_p
x.XDefaultRootWindow.restype = ctypes.c_ulong; x.XDefaultRootWindow.argtypes = [ctypes.c_void_p]
x.XGetImage.restype = ctypes.c_void_p
x.XGetImage.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_int, ctypes.c_int, ctypes.c_uint, ctypes.c_uint, ctypes.c_ulong, ctypes.c_int]
x.XStringToKeysym.restype = ctypes.c_ulong
x.XKeysymToKeycode.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
xt.XTestFakeKeyEvent.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_int, ctypes.c_ulong]
x.XSync.argtypes = [ctypes.c_void_p, ctypes.c_int]; x.XFree.argtypes = [ctypes.c_void_p]
x.XAutoRepeatOff.argtypes = [ctypes.c_void_p]
d = x.XOpenDisplay(os.environ["DISPLAY"].encode())
root = x.XDefaultRootWindow(d)
x.XAutoRepeatOff(d)   # con autorrepeticion, una tecla mantenida llega como pulsaciones repetidas


class XImage(ctypes.Structure):
    _fields_ = [("width", ctypes.c_int), ("height", ctypes.c_int), ("xoffset", ctypes.c_int), ("format", ctypes.c_int),
                ("data", ctypes.c_void_p), ("byte_order", ctypes.c_int), ("bitmap_unit", ctypes.c_int),
                ("bitmap_bit_order", ctypes.c_int), ("bitmap_pad", ctypes.c_int), ("depth", ctypes.c_int),
                ("bytes_per_line", ctypes.c_int), ("bits_per_pixel", ctypes.c_int)]


def captura(nombre, W=320, H=240):
    p = x.XGetImage(d, root, 0, 0, W, H, 0xFFFFFFFF, 2)
    img = ctypes.cast(p, ctypes.POINTER(XImage)).contents
    bpl = img.bytes_per_line; raw = ctypes.string_at(img.data, bpl * H)
    x.XFree(img.data); x.XFree(p)
    rows = b"".join(b"\0" + bytes(c for q in range(W) for c in (raw[y * bpl + 4 * q + 2], raw[y * bpl + 4 * q + 1], raw[y * bpl + 4 * q]))
                    for y in range(H))
    ch = lambda k, b: struct.pack(">I", len(b)) + k + b + struct.pack(">I", zlib.crc32(k + b) & 0xFFFFFFFF)
    open(os.path.join(out, nombre), "wb").write(b"\x89PNG\r\n\x1a\n" + ch(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)) +
                                               ch(b"IDAT", zlib.compress(rows, 6)) + ch(b"IEND", b""))


pulsadas = set()


def tecla(k, abajo):
    if abajo == (k in pulsadas): return
    (pulsadas.add if abajo else pulsadas.discard)(k)
    xt.XTestFakeKeyEvent(d, x.XKeysymToKeycode(d, x.XStringToKeysym(keysym(k).encode())), 1 if abajo else 0, 0)


# ---- ptrace
libc = ctypes.CDLL("libc.so.6", use_errno=True)
libc.ptrace.restype = ctypes.c_long
libc.ptrace.argtypes = [ctypes.c_long, ctypes.c_long, ctypes.c_void_p, ctypes.c_void_p]
TRACEME, PEEK, POKE, CONT, STEP, GETREGS, SETREGS = 0, 1, 4, 7, 9, 12, 13
WALL = 0x40000000


class Regs(ctypes.Structure):
    _fields_ = [(n, ctypes.c_ulong) for n in "r15 r14 r13 r12 rbp rbx r11 r10 r9 r8 rax rcx rdx rsi rdi orig_rax rip cs eflags rsp ss fs_base gs_base ds es fs gs".split()]


pid = os.fork()
if pid == 0:
    libc.ptrace(TRACEME, 0, None, None)
    os.chdir(os.path.dirname(elf))
    os.execv(elf, [elf])
os.waitpid(pid, WALL)   # parado en execve
mem = open(f"/proc/{pid}/mem", "r+b", buffering=0)


def rd(a, n):
    mem.seek(a); return mem.read(n)


def wr(a, b):
    mem.seek(a); mem.write(b)


bps = {}


def bp(nombre):
    a = addr[nombre]
    if a in bps: return
    bps[a] = (nombre, rd(a, 1)); wr(a, b"\xcc")


# M4_OBJ2=gml_Object_X_Step_0: ademas, huella2.txt con x, y, sprite e imagen de cada instancia que corra ese evento (frame a frame)
OBJ2 = os.environ.get("M4_OBJ2", "")
for n in [OBJ2] if OBJ2 else []: bp(n)
for n in ["gml_Object_oPlayer_Step_1", "gml_Object_oMain_Step_0"] + [f"gml_Object_{o}_Step_0" for o in sin] + \
         [n for n in addr if n.startswith("gml_Room_") and n.endswith("_Create")]:
    if n in addr: bp(n)
# M4_TRAZA=desde,hasta: registra en trazador.log todos los eventos gml_Object_* que corren en esos frames
traza = tuple(map(int, os.environ["M4_TRAZA"].split(","))) if os.environ.get("M4_TRAZA") else None
if traza:
    for n in addr:
        if n.startswith("gml_Object_"): bp(n)
regs = Regs()

frame = -1; f0 = -1; p0 = -1; salaAct = "?"; vistos = set(); vistosAnt = set(); hn = 0
hu = open(os.path.join(out, "huella.txt"), "w"); va = open(os.path.join(out, "vars.txt"), "w"); NSLOTS = int(os.environ.get("M4_CASILLAS", "1111"))
lg = open(os.path.join(out, "trazador.log"), "w")
h2 = open(os.path.join(out, "huella2.txt"), "w")
t0 = time.time()
sig = 0
while True:
    libc.ptrace(CONT, pid, None, ctypes.c_void_p(sig)); sig = 0
    _, st = os.waitpid(pid, WALL)
    if os.WIFEXITED(st) or os.WIFSIGNALED(st):
        lg.write(f"fin del proceso {st}\n"); break
    s = os.WSTOPSIG(st)
    if s != signal.SIGTRAP: sig = s; continue
    libc.ptrace(GETREGS, pid, None, ctypes.byref(regs))
    a = regs.rip - 1
    if a not in bps: continue
    nombre, orig = bps[a]
    esp = regs.rsp & 0xffffffff
    if traza and traza[0] <= frame <= traza[1]: lg.write(f"[traza] f {frame} {nombre}\n")
    if nombre == "gml_Object_oPlayer_Step_1":
        vistosAnt, vistos = vistos, set()   # objetos de "sin" que corrieron su Step en el frame anterior
        if p0 < 0 and frame >= 0:
            libre = not (vistosAnt & set(sin))
            if libre and (salaAct == sala if sala else True):
                p0 = frame + 1   # este Begin Step es del frame siguiente al ultimo oMain_Step contado
                for k in list(pulsadas): tecla(k, False)
                x.XSync(d, 0); lg.write(f"fase 2 desde el frame {p0} (fase 1 desde {f0})\n"); lg.flush()
        if hn == 0: lg.write(f"primer Begin Step de oPlayer en el frame {frame}\n")
        self = struct.unpack("<I", rd(esp + 4, 4))[0]
        b = rd(self + 0x60, 0x60)
        spr = struct.unpack_from("<i", b, 0)[0]; img = struct.unpack_from("<f", b, 4)[0]
        xx, yy = struct.unpack("<ff", rd(self + 0x88, 8)); hs, vs = struct.unpack("<ff", rd(self + 0xb4, 8))
        hu.write(f"{hn} x {xx:.9g} y {yy:.9g} spr {spr} img {img:.9g} hsp {hs:.9g} vsp {vs:.9g} sala {salaAct} id {struct.unpack('<i', rd(self + 0x4c, 4))[0]} f {frame}\n")
        arr = struct.unpack("<I", rd(self + 4, 4))[0]   # YYObjectBase::m_yyvars: RValue[casillas] (GetYYVarRef)
        o = [str(hn)]
        casillas = []   # (casilla, RValue de 16 bytes)
        if arr:
            raw = rd(arr, NSLOTS * 16); casillas = [(k, raw[16 * k:16 * k + 16]) for k in range(NSLOTS)]
        else:   # sin array: CHashMap en +0x34 {tam, usados, mascara, umbral, elementos*}, elemento {casilla, RValue*, hash}
            mp = struct.unpack("<I", rd(self + 0x34, 4))[0]
            if mp:
                tam, _, _, _, el = struct.unpack("<5I", rd(mp, 20))
                raw = rd(el, 12 * tam)
                for q in range(tam):
                    k, rv, h = struct.unpack_from("<3I", raw, 12 * q)
                    if h and rv: casillas.append((k, rd(rv, 16)))
                casillas.sort()
        if casillas:
            for k, r16 in casillas:
                v8 = r16[:8]; kd = struct.unpack_from("<I", r16, 12)[0] & 0xffffff
                if kd == 0: o.append(f"{k}={struct.unpack('<d', v8)[0]:.17g}")
                elif kd in (7, 13): o.append(f"{k}={struct.unpack_from('<i', v8)[0]}")
                elif kd == 10: o.append(f"{k}={struct.unpack('<q', v8)[0]}")
                elif kd == 1:
                    r = struct.unpack_from("<I", v8)[0]; t = ""
                    if r:
                        cp = struct.unpack("<I", rd(r, 4))[0]
                        if cp: t = rd(cp, 24).split(b"\0")[0].decode("latin-1")
                    o.append(f"{k}=s:" + "".join("_" if c == " " or ord(c) < 32 else c for c in t))
                elif kd == 2: o.append(f"{k}=A")
        va.write(" ".join(o) + "\n"); hn += 1
    elif OBJ2 and nombre == OBJ2:
        self = struct.unpack("<I", rd(esp + 4, 4))[0]
        b = rd(self + 0x60, 8); spr = struct.unpack_from("<i", b, 0)[0]; img = struct.unpack_from("<f", b, 4)[0]
        xx, yy = struct.unpack("<ff", rd(self + 0x88, 8))
        h2.write(f"f {frame} x {xx:.9g} y {yy:.9g} spr {spr} img {img:.9g}\n")
    elif nombre == "gml_Object_oMain_Step_0":
        frame += 1
        if f0 < 0: f0 = frame
        # teclas para el frame siguiente
        g = frame + 1
        g1 = g + LAT_X   # fase 1: solo la latencia de XTest (2 frames, medida en M4)
        if p0 < 0 and g1 - f0 >= esp1:
            t = g1 - f0 - esp1; n = t % per; k = k1 if t < per else k2
            if n == 0: tecla(k, True)
            elif n == du1: tecla(k, False)
        if p0 >= 0:
            r = g - p0 + ADELANTO   # el trazador detecta la fase 2 un frame tarde (ve el Step del frame anterior); XTest no anade latencia (M4)
            for fr, k, du in ev:
                if r == fr: tecla(k, True)
                elif r == fr + du: tecla(k, False)
        x.XSync(d, 0)
        if cada and frame % cada == 0: captura(f"o{frame:05d}.png")
        if frame % 600 == 0: lg.write(f"frame {frame} sala {salaAct} {time.time() - t0:.0f} s\n"); lg.flush()
        if frame >= nframes: break
    elif nombre.startswith("gml_Room_"):
        salaAct = nombre[len("gml_Room_"):-len("_Create")]; lg.write(f"sala {salaAct} en el frame {frame}\n"); lg.flush()
    elif nombre.endswith("_Step_0"):
        vistos.add(nombre[len("gml_Object_"):-len("_Step_0")])
    # ejecutar la instruccion original y volver a poner el int3
    wr(a, orig); regs.rip = a; libc.ptrace(SETREGS, pid, None, ctypes.byref(regs))
    libc.ptrace(STEP, pid, None, None); os.waitpid(pid, WALL)
    wr(a, b"\xcc")
hu.close(); va.close(); lg.close(); h2.close()
try: os.kill(pid, signal.SIGKILL)
except OSError: pass
