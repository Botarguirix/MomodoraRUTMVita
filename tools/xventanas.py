"""Lista las ventanas hijas de la raiz con su geometria; opcional: mover la primera grande a X,Y.
Uso: python3 -I xventanas.py :99 [X Y]"""
import ctypes, sys
x = ctypes.CDLL("libX11.so.6")
x.XOpenDisplay.restype = ctypes.c_void_p
x.XDefaultRootWindow.restype = ctypes.c_ulong; x.XDefaultRootWindow.argtypes = [ctypes.c_void_p]
x.XQueryTree.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.POINTER(ctypes.c_ulong), ctypes.POINTER(ctypes.c_ulong),
                         ctypes.POINTER(ctypes.POINTER(ctypes.c_ulong)), ctypes.POINTER(ctypes.c_uint)]
x.XGetGeometry.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.POINTER(ctypes.c_ulong)] + [ctypes.POINTER(ctypes.c_int)] * 2 + [ctypes.POINTER(ctypes.c_uint)] * 4
x.XMoveWindow.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_int, ctypes.c_int]
x.XFlush.argtypes = [ctypes.c_void_p]
d = x.XOpenDisplay(sys.argv[1].encode()); root = x.XDefaultRootWindow(d)
r, p, ch, n = ctypes.c_ulong(), ctypes.c_ulong(), ctypes.POINTER(ctypes.c_ulong)(), ctypes.c_uint()
x.XQueryTree(d, root, ctypes.byref(r), ctypes.byref(p), ctypes.byref(ch), ctypes.byref(n))
for i in range(n.value):
    w = ch[i]; rr = ctypes.c_ulong(); xx, yy = ctypes.c_int(), ctypes.c_int(); ww, hh, bw, dp = (ctypes.c_uint() for _ in range(4))
    x.XGetGeometry(d, w, ctypes.byref(rr), ctypes.byref(xx), ctypes.byref(yy), ctypes.byref(ww), ctypes.byref(hh), ctypes.byref(bw), ctypes.byref(dp))
    print(hex(w), xx.value, yy.value, ww.value, hh.value)
    if len(sys.argv) > 3 and ww.value > 1:
        x.XMoveWindow(d, w, int(sys.argv[2]), int(sys.argv[3])); x.XFlush(d); print("movida")
