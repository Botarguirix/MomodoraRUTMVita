"""Pulsa teclas en un servidor X (Xvfb) con XTest.
Uso: python3 -I xkey.py :99 Return:200 Down:100 z:150 ...   (tecla:ms_pulsada; 'w500' = esperar 500 ms)"""
import ctypes, sys, time

x = ctypes.CDLL("libX11.so.6")
t = ctypes.CDLL("libXtst.so.6")
x.XOpenDisplay.restype = ctypes.c_void_p
x.XStringToKeysym.restype = ctypes.c_ulong
x.XKeysymToKeycode.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
t.XTestFakeKeyEvent.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_int, ctypes.c_ulong]
x.XFlush.argtypes = [ctypes.c_void_p]

d = x.XOpenDisplay(sys.argv[1].encode())
if not d:
    sys.exit("no hay display")
for a in sys.argv[2:]:
    if a.startswith("w") and a[1:].isdigit():
        time.sleep(int(a[1:]) / 1000)
        continue
    k, _, ms = a.partition(":")
    code = x.XKeysymToKeycode(d, x.XStringToKeysym(k.encode()))
    t.XTestFakeKeyEvent(d, code, 1, 0)
    x.XFlush(d)
    time.sleep(int(ms or 150) / 1000)
    t.XTestFakeKeyEvent(d, code, 0, 0)
    x.XFlush(d)
    time.sleep(0.1)
print("ok")
