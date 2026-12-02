"""Captura la ventana entera del juego (960x720) aunque la pantalla Xvfb sea 320x240: la mueve por novenos y une.
Uso: python3 -I xmosaico.py :99 SALIDA.png [SEGUNDOS_POR_TROZO]"""
import ctypes, struct, sys, time, zlib
x = ctypes.CDLL("libX11.so.6")
x.XOpenDisplay.restype = ctypes.c_void_p
x.XDefaultRootWindow.restype = ctypes.c_ulong; x.XDefaultRootWindow.argtypes = [ctypes.c_void_p]
x.XQueryTree.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.POINTER(ctypes.c_ulong), ctypes.POINTER(ctypes.c_ulong),
                         ctypes.POINTER(ctypes.POINTER(ctypes.c_ulong)), ctypes.POINTER(ctypes.c_uint)]
x.XGetGeometry.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.POINTER(ctypes.c_ulong)] + [ctypes.POINTER(ctypes.c_int)] * 2 + [ctypes.POINTER(ctypes.c_uint)] * 4
x.XMoveWindow.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_int, ctypes.c_int]
x.XFlush.argtypes = [ctypes.c_void_p]; x.XFree.argtypes = [ctypes.c_void_p]
x.XGetImage.restype = ctypes.c_void_p
x.XGetImage.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_int, ctypes.c_int, ctypes.c_uint, ctypes.c_uint, ctypes.c_ulong, ctypes.c_int]


class XImage(ctypes.Structure):
    _fields_ = [("width", ctypes.c_int), ("height", ctypes.c_int), ("xoffset", ctypes.c_int), ("format", ctypes.c_int),
                ("data", ctypes.c_void_p), ("byte_order", ctypes.c_int), ("bitmap_unit", ctypes.c_int),
                ("bitmap_bit_order", ctypes.c_int), ("bitmap_pad", ctypes.c_int), ("depth", ctypes.c_int),
                ("bytes_per_line", ctypes.c_int), ("bits_per_pixel", ctypes.c_int)]


d = x.XOpenDisplay(sys.argv[1].encode()); root = x.XDefaultRootWindow(d)
espera = float(sys.argv[3]) if len(sys.argv) > 3 else 8
r, p, ch, n = ctypes.c_ulong(), ctypes.c_ulong(), ctypes.POINTER(ctypes.c_ulong)(), ctypes.c_uint()
x.XQueryTree(d, root, ctypes.byref(r), ctypes.byref(p), ctypes.byref(ch), ctypes.byref(n))
win, ox, oy = None, 0, 0
for i in range(n.value):
    rr = ctypes.c_ulong(); xx, yy = ctypes.c_int(), ctypes.c_int(); ww, hh, bw, dp = (ctypes.c_uint() for _ in range(4))
    x.XGetGeometry(d, ch[i], ctypes.byref(rr), ctypes.byref(xx), ctypes.byref(yy), ctypes.byref(ww), ctypes.byref(hh), ctypes.byref(bw), ctypes.byref(dp))
    if ww.value == 960 and hh.value == 720:
        win, ox, oy = ch[i], xx.value, yy.value
img = bytearray(960 * 720 * 3)
for j in range(3):
    for i in range(3):
        x.XMoveWindow(d, win, -320 * i, -240 * j); x.XFlush(d); time.sleep(espera)
        pi = x.XGetImage(d, root, 0, 0, 320, 240, 0xFFFFFFFF, 2)
        im = ctypes.cast(pi, ctypes.POINTER(XImage)).contents
        raw = ctypes.string_at(im.data, im.bytes_per_line * 240); bpl = im.bytes_per_line
        x.XFree(im.data); x.XFree(pi)
        for y in range(240):
            for q in range(320):
                o = ((240 * j + y) * 960 + 320 * i + q) * 3
                img[o:o + 3] = bytes((raw[y * bpl + 4 * q + 2], raw[y * bpl + 4 * q + 1], raw[y * bpl + 4 * q]))
x.XMoveWindow(d, win, ox, oy); x.XFlush(d)
rows = b"".join(b"\0" + bytes(img[y * 2880:(y + 1) * 2880]) for y in range(720))
c = lambda k, b: struct.pack(">I", len(b)) + k + b + struct.pack(">I", zlib.crc32(k + b) & 0xFFFFFFFF)
open(sys.argv[2], "wb").write(b"\x89PNG\r\n\x1a\n" + c(b"IHDR", struct.pack(">IIBBBBB", 960, 720, 8, 2, 0, 0, 0)) +
                              c(b"IDAT", zlib.compress(rows, 6)) + c(b"IEND", b""))
print("ok", hex(win))
