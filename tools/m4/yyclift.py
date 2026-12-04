"""Condensa un desensamblado anotado (dis.py) de una funcion YYC en pseudocodigo. Uso: lift.py DIS.txt"""
import re, sys
lines = [l.rstrip('\n') for l in open(sys.argv[1])]
ins = []
for l in lines:
    m = re.match(r'  ([0-9a-f]+) (\S+) ?(.*?)(?:   ;(.*))?$', l)
    if m: ins.append((int(m.group(1), 16), m.group(2), m.group(3), (m.group(4) or '').strip()))
targets = set()
for a, op, args, note in ins:
    if op.startswith('j'):
        m = re.match(r'([0-9a-f]+)$', args.strip())
        if m: targets.add(int(m.group(1), 16))
reg, slot, esp = {}, {}, {}
def val(x):
    x = x.strip()
    if x in reg: return reg[x]
    m = re.match(r'DWORD PTR \[ebp([+-]0x[0-9a-f]+)\]$', x)
    if m:
        k = int(m.group(1), 16)
        if k in slot: return slot[k]
        if k == 8: return 'SELF'
        if k == 0xc: return 'OTHER'
        if k == 0x10: return 'RES'
        if k == 0x14: return 'ARGC'
        if k == 0x18: return 'ARGV'
        return 'L%x' % (-k) if k < 0 else 'P%x' % k
    m = re.match(r'DWORD PTR \[esp(?:\+0x([0-9a-f]+))?\]$', x)
    if m: return esp.get(int(m.group(1) or '0', 16), '?')
    if re.match(r'0x[0-9a-f]+$|\d+$', x): return x
    return '{' + x + '}'
out = []
skip_free = 0
i = 0
while i < len(ins):
    a, op, args, note = ins[i]
    if a in targets:
        reg = {k: '~' + v for k, v in reg.items() if k in ('ebx', 'esi', 'edi')}; out.append('L_%x:' % a)
    # bloque FREE: mov r,0xffffff ; add r,X ; test r,0xfffffc ; jne ; (lea/mov [esp]) ; call FREE
    if op == 'test' and args.endswith(',0xfffffc'):
        i += 1
        if i < len(ins) and ins[i][1] == 'jne': i += 1
        continue
    if op == 'mov' and re.match(r'e[a-z]{2},0xffffff$', args): i += 1; continue
    if op == 'add' and i + 1 < len(ins) and ins[i + 1][1] == 'test' and ins[i + 1][2].endswith(',0xfffffc'): i += 1; continue
    if op == 'call' and 'FREE_RValue' in note: i += 1; continue
    if op in ('push', 'pop') and not out: i += 1; continue
    p = [s.strip() for s in re.split(r',(?![^\[]*\])', args)] if args else []
    if op == 'mov' and len(p) == 2:
        d, s = p
        m = re.match(r'DWORD PTR \[ebp-0x48\]$', d)
        if m: out.append('  --- linea %s' % s); i += 1; continue
        v = val(s)
        if note and ('->' in note or "'" in note or '_gs_' in note or 'dbl' in note):
            v = note.split('] ', 1)[-1]
            v = v.replace('-> ', '')
        if re.match(r'e[a-ds][xip]$|e[sd]i$', d):
            m2 = re.match(r'DWORD PTR \[(e[a-z]{2})\+0x4\]$', s)
            if m2 and m2.group(1) in reg: v = 'id(' + reg[m2.group(1)] + ')'
            m3 = re.match(r'DWORD PTR \[(e[a-z]{2})\+0x8\]$', s)
            if m3 and m3.group(1) in reg and reg[m3.group(1)].startswith('*'): v = 'VFN'
            m4 = re.match(r'DWORD PTR \[(e[a-z]{2})\]$', s)
            if m4 and m4.group(1) in reg: v = '*' + reg[m4.group(1)]
            reg[d] = v; i += 1; continue
        m = re.match(r'DWORD PTR \[esp(?:\+0x([0-9a-f]+))?\]$', d)
        if m: esp[int(m.group(1) or '0', 16)] = v; i += 1; continue
        m = re.match(r'DWORD PTR \[ebp([+-]0x[0-9a-f]+)\]$', d)
        if m and int(m.group(1), 16) < 0:
            k = int(m.group(1), 16)
            if re.match(r'0x[0-9a-f]+$', s): slot[k] = s; out.append('  L%x = %s' % (-k, s))
            else: slot[k] = v
            i += 1; continue
        out.append('  STORE %s = %s' % (d.replace('DWORD PTR ', ''), v)); i += 1; continue
    if op == 'lea' and len(p) == 2:
        m = re.match(r'\[ebp-0x([0-9a-f]+)\]$', p[1])
        v = ('&L' + m.group(1)) if m else (note.split('] ', 1)[-1] if note else p[1])
        if re.match(r'DWORD PTR', p[0]): pass
        reg[p[0]] = v; i += 1; continue
    if op == 'call':
        if args.strip() in reg or args.strip().startswith('e'):
            # virtual: obj en [esp], indice en [esp+4]
            out.append('  eax = &%s[%s]' % (esp.get(0, '?'), esp.get(4, '?')))
            reg = {k: v for k, v in reg.items() if k in ('ebx', 'esi', 'edi')}; reg['eax'] = '&%s[%s]' % (esp.get(0, '?'), esp.get(4, '?'))
            esp = {}; i += 1; continue
        name = note or args
        name = re.sub(r'^__Z\d+|P9CInstance.*|PK6RValue|P12YYObjectBase.*|R8YYRValue.*|RK8YYRValue.*|RK6RValue.*|P6RValue.*|ffi$|iiiP.*', '', name)
        nargs = max(esp.keys()) // 4 + 1 if esp else 0
        av = ', '.join(esp.get(4 * k, '?') for k in range(nargs))
        if 'REAL_RValue' in note and i + 1 < len(ins) and ins[i + 1][1] == 'fstp':
            m = re.match(r'QWORD PTR \[ebp-0x([0-9a-f]+)\]', ins[i + 1][2])
            out.append('  D%s = REAL(%s)' % (m.group(1) if m else '?', av)); i += 2
            reg = {k: v for k, v in reg.items() if k in ('ebx', 'esi', 'edi')}; esp = {}; continue
        extra = ''
        if 'CallLegacy' in note:
            m = re.match(r'&L([0-9a-f]+)$', esp.get(0x14, ''))
            if m:
                b = -int(m.group(1), 16); n = int(esp.get(0xc, '0'), 16)
                extra = '  ARGS[' + ', '.join(str(slot.get(b + 4 * k, '?')) for k in range(n)) + ']'
        out.append('  eax = %s(%s)%s' % (name, av, extra))
        reg = {k: v for k, v in reg.items() if k in ('ebx', 'esi', 'edi')}; reg['eax'] = name + '()'
        esp = {}; i += 1; continue
    if op == 'sub' and args.startswith('esp,0x4'): i += 1; continue
    s = '  %s %s' % (op, args)
    if note: s += '   ; ' + note
    out.append(s); i += 1
print('\n'.join(out))
