/* Nucleo comun del arnes traducido (PC y Vita): ejecuta un caso y rellena su registro. */
#include "xlrt.h"
#include "xl.inc"

uint8_t *gmem;
jmp_buf gfault;
uint32_t gfault_addr;
static uint8_t *gsave;

static int fncmp(const void *k, const void *e) {
    uint32_t a = *(const uint32_t *)k, b = *(const uint32_t *)e;
    return a < b ? -1 : a > b;
}
#include <stdlib.h>
void CALLI(CPU *c, uint32_t t) {
    const uint32_t *p = bsearch(&t, XL_ADDR, XL_N, sizeof(uint32_t), fncmp);
    if (!p) { gfault_addr = t; FAULT(12); }
    XL_FN[p - XL_ADDR](c);
}

void xl_init(uint8_t *image) {
    gmem = image;
    gsave = malloc(WEND - WRITABLE);
    memcpy(gsave, gmem + (WRITABLE - WBASE), WEND - WRITABLE);
}

/* rec[12]: estado, eax, edx, ebx, esi, edi, ebp, esp, top, st0 lo, st0 hi, hash */
void xl_case(const uint32_t *in, uint32_t *rec) {
    static CPU c;
    memcpy(gmem + (WRITABLE - WBASE), gsave, WEND - WRITABLE);
    memcpy(gmem + (ARENA - WBASE), in + 9, ARENA_SIZE);
    memset(&c, 0, sizeof c);
    c.fcw = 0x037f;
    c.budget = BUDGET_START;
    memset(rec, 0, 12 * 4);
    int st = setjmp(gfault);
    if (!st) {
        uint32_t esp = STACKTOP;
        for (int i = 7; i >= 0; i--) { esp -= 4; ST32(esp, in[1 + i]); }
        esp -= 4; ST32(esp, RETADDR);
        c.r[4] = esp;
        ROOTS[in[0]](&c);
        rec[1] = c.r[0]; rec[2] = c.r[2]; rec[3] = c.r[3]; rec[4] = c.r[6];
        rec[5] = c.r[7]; rec[6] = c.r[5]; rec[7] = c.r[4];
        rec[8] = (uint32_t)c.top;
        if (c.top) { uint64_t q = DQ(st_d(st_get(&c, 0))); rec[9] = (uint32_t)q; rec[10] = (uint32_t)(q >> 32); }
    } else { rec[0] = (uint32_t)st; rec[1] = gfault_addr; }
    memset(gmem + (STACKTOP - 36 - WBASE), 0, 4);
    uint32_t h = 2166136261u;
    for (uint32_t a = WRITABLE; a < WEND; a += 4) { uint32_t w; memcpy(&w, gmem + (a - WBASE), 4); h = (h ^ w) * 16777619u; }
    rec[11] = h;
}
