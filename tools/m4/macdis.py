"""Desensamblado anotado de una funcion de Mac desde macdb.pickle (salida derivada del juego: solo en work/). Uso: macdis.py PICKLE MACHO DIR_HEX [DIR_HEX...]
Anota [reg+disp] con la base PIC (call/pop): puntero (ptrs/GOT), simbolo, cadena o double."""
import pickle, re, struct, sys
d = pickle.load(open(sys.argv[1], 'rb')); raw = open(sys.argv[2], 'rb').read()
segs = d['segs']
def rd(a, n):
    for va, fo, fs, vs, nm in segs:
        if va <= a < va + fs: return raw[fo + a - va: fo + a - va + n]
    return None
def cstr(a):
    b = rd(a, 80)
    if not b: return None
    z = b.split(b'\0')[0]
    if len(z) >= 2 and all(32 <= c < 127 for c in z): return z.decode()
    return None
def ann(a):
    if a in d['ptrs']: return 'ptr ' + str(d['ptrs'][a])
    if a in d['names']: return d['names'][a]
    if a in d['plt']: return d['plt'][a]
    s = cstr(a)
    if s: return repr(s)
    b = rd(a, 8)
    if b and len(b) == 8:
        w = struct.unpack('<I', b[:4])[0]
        if w in d['names']: return '-> ' + d['names'][w]
        v = struct.unpack('<d', b)[0]; w = struct.unpack('<I', b[:4])[0]
        return 'dbl %r / u32 %#x' % (v, w)
    return ''
for h in sys.argv[3:]:
    f = int(h, 16); ins = d['funcs'][f]
    print('==', d['names'].get(f, '?'), '@', hex(f))
    base = {}
    prev = None
    for (a, n, op, args) in ins:
        note = ''
        if prev and prev[2] == 'call' and op == 'pop':
            base[args.strip()] = a
        for m in re.finditer(r'\[(e[a-ds][xip]|e[sd]i)\+0x([0-9a-f]+)\]', args):
            r, disp = m.group(1), int(m.group(2), 16)
            if r in base: t = base[r] + disp; note += ' [%x] %s' % (t, ann(t))
        if op == 'call':
            m = re.match(r'([0-9a-f]+)$', args.strip())
            if m: t = int(m.group(1), 16); note += ' ' + str(d['names'].get(t) or d['plt'].get(t) or '')
        print('  %x %s %s%s' % (a, op, args, ('   ;' + note) if note else ''))
        prev = (a, n, op, args)
