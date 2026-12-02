/* Prueba minima de la ruta mixta: capa YYC minima + arnes para eventos gml_* traducidos desde el ejecutable de Mac.
   Memoria del invitado = imagen Mach-O cargada en sus direcciones (0..32 MiB) + monton propio.
   Compilar (MSYS2 UCRT64): gcc -O1 -I. -Iwork/mixta/prueba tools/mixta/yyc_capa.c -o work/mixta/prueba/capa.exe -lm
   Uso: capa.exe RUTA_AL_EJECUTABLE_DE_MAC */
#include "xlrt_mac.h"
#include <math.h>
#include <stdio.h>
#include <stdlib.h>

uint8_t *gmem;
jmp_buf gfault;
uint32_t gfault_addr;
static void falta(const char *n) { fprintf(stderr, "  FALTA en la capa: %s\n", n); FAULT(20); }
#define IMPL(n) void IMP_##n(CPU *c)
#include "xl.inc"

/* ------------------------------------------------------------------ llamadas: argumentos y retornos (ABI i386 de Mac) */
#define ARG(i) LD32(c->r[4] + 4 + 4 * (i))
static void ret32(CPU *c, uint32_t v) { c->r[0] = v; c->r[4] += 4; }
static void ret_sret(CPU *c, uint32_t p) { c->r[0] = p; c->r[4] += 8; }   /* el llamado retira el puntero oculto */
static void ret_d(CPU *c, double d) { F87 t = {d, 0, 0, 1}; st_push(c, t); c->r[4] += 4; }
static int nllamadas;

/* ------------------------------------------------------------------ monton del invitado */
static uint32_t heap = ARENA;
static uint32_t galloc(uint32_t n) {
    uint32_t p = (heap + 15) & ~15u; heap = p + n;
    if (heap > ARENA + ARENA_SIZE) falta("monton lleno");
    memset(gmem + p, 0, n); return p;
}

/* ------------------------------------------------------------------ RValue (16 bytes: valor, flags, tipo) */
enum { K_REAL = 0, K_STRING = 1, K_ARRAY = 2, K_PTR = 3, K_VEC3 = 4, K_UNDEF = 5, K_OBJ = 6, K_INT32 = 7,
       K_INT64 = 10, K_BOOL = 13 };
static uint32_t rv_kind(uint32_t p) { return LD32(p + 12) & 0xffffffu; }
static double rv_real(uint32_t p) {
    switch (rv_kind(p)) {
    case K_REAL: case K_BOOL: return QD(LD64(p));
    case K_INT32: return (double)(int32_t)LD32(p);
    case K_INT64: return (double)(int64_t)LD64(p);
    default: fprintf(stderr, "  aviso: valor no numerico (tipo %u) leido como real\n", rv_kind(p)); return 0;
    }
}
static void rv_free(uint32_t p) {
    uint32_t k = rv_kind(p);
    if (k == K_STRING || k == K_ARRAY) falta("cadenas/arrays (aun no en la capa)");
    ST32(p + 12, K_UNDEF);
}
static void rv_set_real(uint32_t p, double d) { rv_free(p); ST64(p, DQ(d)); ST32(p + 8, 0); ST32(p + 12, K_REAL); }
static void rv_copy(uint32_t d, uint32_t s) {
    if (d == s) return;
    uint32_t k = rv_kind(s);
    if (k == K_STRING || k == K_ARRAY) falta("copia de cadenas/arrays");
    rv_free(d); memcpy(gmem + d, gmem + s, 16);
}

/* ------------------------------------------------------------------ instancias: tabla virtual y variables */
#define NVARS 2048
#define MAGIC_GETREF 0x01fe0000u
static const char *BUILTIN[] = {"x", "y", "xstart", "ystart", "xprevious", "yprevious", "image_index", "image_speed",
                                "image_angle", "image_xscale", "image_yscale", "image_alpha", "image_blend",
                                "sprite_index", "depth", "visible", "hspeed", "vspeed", "speed", "direction", 0};
#define NB 20
/* instancia del invitado: +0 vtable, +4 variables (NVARS RValue), +8 integradas (NB double), +12 destruida, +16 id */
static uint32_t vtable;
static uint32_t new_inst(int id) {
    uint32_t i = galloc(32), vars = galloc(NVARS * 16), bi = galloc(NB * 8);
    for (int k = 0; k < NVARS; k++) ST32(vars + 16 * k + 12, K_UNDEF);
    ST32(i, vtable); ST32(i + 4, vars); ST32(i + 8, bi); ST32(i + 16, (uint32_t)id);
    return i;
}
static uint32_t var_ref(uint32_t inst, uint32_t id) {
    if (id >= NVARS) falta("id de variable fuera de rango");
    return LD32(inst + 4) + 16 * id;
}
static void getref(CPU *c) { nllamadas++; ret32(c, var_ref(ARG(0), ARG(1))); }   /* YYObjectBase::InternalGetYYVarRef */

void CALLI(CPU *c, uint32_t t) {
    for (int i = 0; i < XL_N; i++) if (XL_ADDR[i] == t) { XL_FN[i](c); return; }
    if (t == MAGIC_GETREF) { getref(c); return; }
    gfault_addr = t; FAULT(12);
}

/* ------------------------------------------------------------------ funciones integradas por la via "legacy" */
static const char *LEGACY[] = {"sin", "cos", "abs", 0};
static uint32_t gfunc_id_base = 0x1000;

/* ------------------------------------------------------------------ las 12 funciones del motor */
IMPL(E__Z11REAL_RValuePK6RValue) { nllamadas++; ret_d(c, rv_real(ARG(0))); }
IMPL(E__Z16FREE_RValue__PreP6RValue) { nllamadas++; rv_free(ARG(0)); ret32(c, 0); }
IMPL(E__ZN8YYRValueaSERKS_) { nllamadas++; rv_copy(ARG(0), ARG(1)); ret32(c, ARG(0)); }
IMPL(E__ZN8YYRValuepLEi) { nllamadas++; uint32_t t = ARG(0); rv_set_real(t, rv_real(t) + (double)(int32_t)ARG(1)); ret32(c, t); }
IMPL(E__ZN8YYRValuemIERKS_) { nllamadas++; uint32_t t = ARG(0); rv_set_real(t, rv_real(t) - rv_real(ARG(1))); ret32(c, t); }
static void binop(CPU *c, char op) {
    nllamadas++;
    uint32_t r = ARG(0); double a = rv_real(ARG(1)), b = rv_real(ARG(2)), v;
    if (op == '/' && b == 0) fprintf(stderr, "  aviso: division por cero (GameMaker daria error)\n");
    v = op == '+' ? a + b : op == '*' ? a * b : a / b;
    ST64(r, DQ(v)); ST32(r + 8, 0); ST32(r + 12, K_REAL);
    ret_sret(c, r);
}
IMPL(E__ZplRK8YYRValueS1_) { binop(c, '+'); }
IMPL(E__ZmlRK8YYRValueS1_) { binop(c, '*'); }
IMPL(E__ZdvRK8YYRValueS1_) { binop(c, '/'); }
IMPL(E__Z24Variable_SetValue_DirectP12YYObjectBaseiiP6RValue) {
    nllamadas++;
    uint32_t inst = ARG(0), id = ARG(1), src = ARG(3);
    if (id >= NB) falta("variable integrada no soportada");
    ST64(LD32(inst + 8) + 8 * id, DQ(rv_real(src)));
    ret32(c, 1);
}
IMPL(E__Z22YYGML_instance_destroyP9CInstanceS0_iPP8YYRValue) { nllamadas++; ST32(ARG(0) + 12, 1); ret32(c, 0); }
IMPL(E__Z24YYGML_CallLegacyFunctionP9CInstanceS0_R8YYRValueiiPPS1_) {
    nllamadas++;
    uint32_t res = ARG(2), argc = ARG(3), id = ARG(4) - gfunc_id_base, args = ARG(5);
    double a0 = argc ? rv_real(LD32(args)) : 0, v;
    switch (id) {
    case 0: v = sin(a0); break;
    case 1: v = cos(a0); break;
    case 2: v = fabs(a0); break;
    default: falta("funcion integrada no soportada"); v = 0;
    }
    rv_set_real(res, v);
    ret32(c, res);
}
IMPL(E___cxa_atexit) { nllamadas++; ret32(c, 0); }

/* ------------------------------------------------------------------ carga del Mach-O y arranque */
static void cargar(const char *path) {
    FILE *f = fopen(path, "rb");
    if (!f) { perror(path); exit(2); }
    fseek(f, 0, SEEK_END); long n = ftell(f); fseek(f, 0, SEEK_SET);
    uint8_t *b = malloc(n);
    if (fread(b, 1, n, f) != (size_t)n) exit(2);
    fclose(f);
    gmem = calloc(1, WSIZE);
    uint32_t ncmds, o = 28; memcpy(&ncmds, b + 16, 4);
    for (uint32_t k = 0; k < ncmds; k++) {
        uint32_t cmd, sz; memcpy(&cmd, b + o, 4); memcpy(&sz, b + o + 4, 4);
        if (cmd == 1) {
            uint32_t va, vs, fo, fs; memcpy(&va, b + o + 24, 4); memcpy(&vs, b + o + 28, 4);
            memcpy(&fo, b + o + 32, 4); memcpy(&fs, b + o + 36, 4);
            if (va + vs <= ARENA && fs) memcpy(gmem + va, b + fo, fs);
        }
        o += sz;
    }
    free(b);
}
static const char *gstr(uint32_t a) { return (const char *)gmem + a; }
static int run(void (*fn)(CPU *), uint32_t self, uint32_t other) {
    static CPU c;
    memset(&c, 0, sizeof c); c.fcw = 0x037f; c.budget = BUDGET_START;
    int st = setjmp(gfault);
    if (!st) {
        uint32_t esp = STACKTOP;
        esp -= 4; ST32(esp, other); esp -= 4; ST32(esp, self); esp -= 4; ST32(esp, 0xDEAD0000u);
        c.r[4] = esp;
        fn(&c);
        if (c.r[4] != STACKTOP - 8) { fprintf(stderr, "  pila descuadrada: %x\n", c.r[4]); return 99; }
        if (c.top != 0) { fprintf(stderr, "  pila x87 descuadrada\n"); return 98; }
    } else fprintf(stderr, "  FALLO %d en %08x\n", st, gfault_addr);
    return st;
}
static void (*raiz(const char *nombre))(CPU *) {
    for (int i = 0; XL_ROOTS[i].name; i++) if (!strcmp(XL_ROOTS[i].name, nombre)) return XL_ROOTS[i].fn;
    fprintf(stderr, "no esta en xl.inc: %s\n", nombre); exit(3);
}

/* ------------------------------------------------------------------ casos */
static double bi(uint32_t inst, const char *name) {
    for (int k = 0; BUILTIN[k]; k++) if (!strcmp(BUILTIN[k], name)) return QD(LD64(LD32(inst + 8) + 8 * k));
    return NAN;
}
static double v(uint32_t inst, uint32_t id) { return rv_real(var_ref(inst, id)); }
static void setv(uint32_t inst, uint32_t id, double d) { rv_set_real(var_ref(inst, id), d); }
static int fallos, comprobaciones;
static void igual(const char *que, double got, double exp) {
    comprobaciones++;
    int ok = DQ(got) == DQ(exp);
    if (!ok) fallos++;
    printf("    %-22s %-24.17g esperado %-24.17g %s\n", que, got, exp, ok ? "OK" : "<<< DISTINTO");
}

int main(int argc, char **argv) {
    if (argc < 2) { fprintf(stderr, "uso: capa.exe EJECUTABLE_MAC\n"); return 2; }
    cargar(argv[1]);
    /* resolucion de nombres como en el arranque del motor */
    int nb = 0, nf = 0;
    for (int i = 0; i < XL_NGVAR; i++) {
        const char *n = gstr(LD32(XL_GVAR[i])); uint32_t id = 100000 + i;
        for (int k = 0; BUILTIN[k]; k++) if (!strcmp(BUILTIN[k], n)) { id = k; nb++; }
        ST32(XL_GVAR[i] + 4, id);
    }
    for (int i = 0; i < XL_NGFUNC; i++) {
        const char *n = gstr(LD32(XL_GFUNC[i])); uint32_t id = 0x7fff0000u + i;
        for (int k = 0; LEGACY[k]; k++) if (!strcmp(LEGACY[k], n)) { id = gfunc_id_base + k; nf++; }
        ST32(XL_GFUNC[i] + 4, id);
    }
    double eps = QD(LD64(SYM_g_GMLMathEpsilon));
    printf("g_VAR_ %d (integradas resueltas %d), g_FUNC_ %d (resueltas %d), g_GMLMathEpsilon en el archivo = %g\n",
           XL_NGVAR, nb, XL_NGFUNC, nf, eps);
    if (eps == 0) { eps = 0.00001; ST64(SYM_g_GMLMathEpsilon, DQ(eps)); printf("  (se usa 0.00001, el valor por defecto de GMS 1.4)\n"); }
    vtable = galloc(64);
    ST32(vtable + 8, MAGIC_GETREF);
    uint32_t global = new_inst(0);
    ST32(SYM_g_pGlobal, global);
    /* constructores estaticos de los eventos probados */
    for (int i = 0; XL_ROOTS[i].name; i++)
        if (strstr(XL_ROOTS[i].name, "GLOBAL__sub_I") && run(XL_ROOTS[i].fn, 0, 0)) { printf("constructor fallido\n"); return 1; }

    void (*money)(CPU *) = raiz("__Z25gml_Object_oMoney_Alarm_0P9CInstanceS0_");
    void (*prop)(CPU *) = raiz("__Z29gml_Object_oForestProp_Step_0P9CInstanceS0_");

    printf("\n[1] oMoney_Alarm_0  (GML: variable 0x2cd = 1)\n");
    {
        uint32_t s = new_inst(100001);
        setv(s, 0x2cd, 7.5);
        int st = run(money, s, s);
        printf("    estado %d, llamadas al motor %d\n", st, nllamadas);
        igual("self.var_2cd", v(s, 0x2cd), 1.0);
    }

    /* oForestProp_Step_0: entradas {global.4c, var107, var120, var60, var354, var15, var47} */
    double casos[][7] = {
        {0, 0.5, 10, 15, 3, 20, 2},      /* var107 > 0 -> baja 1 */
        {3, 0.5, 10, 15, 3, 20, 2},      /* global == 3 -> instance_destroy (el evento sigue) */
        {0, -2.25, 0, -40, 7.5, 33, 1},  /* var107 < 0 -> sube 1 */
        {0, 0, 99, 1e3, 0.1, 7, 4},      /* var107 == 0 -> sin cambio */
        {3.000001, 1e-6, 5, 0, 2, 9, 0}, /* fuera del margen del juego (g_GMLMathEpsilon = 1e-10): no es 3 ni 0 */
    };
    for (unsigned k = 0; k < sizeof casos / sizeof casos[0]; k++) {
        double *e = casos[k];
        printf("\n[%u] oForestProp_Step_0  global=%g v107=%g v120=%g v60=%g v354=%g v15=%g v47=%g\n", k + 2,
               e[0], e[1], e[2], e[3], e[4], e[5], e[6]);
        uint32_t s = new_inst(100002 + k);
        setv(global, 0x4c, e[0]);
        setv(s, 0x107, e[1]); setv(s, 0x120, e[2]); setv(s, 0x60, e[3]); setv(s, 0x354, e[4]); setv(s, 0x15, e[5]);
        setv(s, 0x47, e[6]);
        nllamadas = 0;
        int st = run(prop, s, s);
        printf("    estado %d, llamadas al motor %d, traza de pila restaurada %s\n", st, nllamadas,
               LD32(SYM_ZN13SYYStackTrace8s_pStartE) == 0 ? "si" : "NO");
        /* lo esperado, calculado aqui a partir del GML reconstruido */
        double t = e[2] + 1, ang = (e[1] + e[3]) + e[4] * sin(t / e[5]), v107 = e[1];
        if (v107 > eps) v107 -= 1; else if (-eps > v107) v107 += 1;
        int destr = fabs(e[0] + -3.0) <= eps;
        igual("destruida", LD32(s + 12), destr);
        igual("image_index", bi(s, "image_index"), e[6]);
        igual("image_angle", bi(s, "image_angle"), ang);
        igual("self.var_120", v(s, 0x120), t);
        igual("self.var_107", v(s, 0x107), v107);
    }
    printf("\nResultado: %d comprobaciones, %d distintas\n", comprobaciones, fallos);
    return fallos != 0;
}
