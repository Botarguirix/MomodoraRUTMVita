/* Banco de pruebas en la Vita: ejecuta los casos traducidos, compara con la salida del
   original y mide el tiempo. Lee por bloques de ux0:data/momopoc/ y escribe result.txt. */
#include <psp2/kernel/processmgr.h>
#include <psp2/io/fcntl.h>
#include <psp2/power.h>
#include <stdio.h>
#include <stdlib.h>
#include "poc_runtime.h"
#include "translated.inc"

#define DIR "ux0:data/momopoc/"
#define REC (36 + ARENA)
#define OREC (4 + ARENA)
#define BLK 64

static int readall(SceUID f, void *b, int len) {
    int got = 0;
    while (got < len) { int r = sceIoRead(f, (uint8_t *)b + got, len - got); if (r <= 0) break; got += r; }
    return got;
}

int main(void) {
    static uint8_t mem[MEMSIZE], cb[BLK * REC], ob[BLK * OREC];
    static const char *nm[] = {"meshcenter", "matscale", "pointtri", "gridfill"};
    char log[1024];
    int n = 0, ncases = 0, bad[NFUNCS] = {0}, timed[NFUNCS] = {0};
    uint64_t us[NFUNCS] = {0};
    SceUID fv = sceIoOpen(DIR "out_vita.bin", SCE_O_WRONLY | SCE_O_CREAT | SCE_O_TRUNC, 0666);
    uint32_t fpscr;
    __asm__ volatile("vmrs %0, fpscr" : "=r"(fpscr));
    /* Como x86/SSE: denormales completos (FZ=0) y propagacion de NaN (DN=0) */
    { uint32_t v = fpscr & ~0x03000000u; __asm__ volatile("vmsr fpscr, %0" :: "r"(v)); }
    __asm__ volatile("vmrs %0, fpscr" : "=r"(fpscr));
    SceUID fc = sceIoOpen(DIR "cases.bin", SCE_O_RDONLY, 0), fo = sceIoOpen(DIR "out_orig.bin", SCE_O_RDONLY, 0);
    if (fc < 0 || fo < 0) n = snprintf(log, sizeof log, "[error] faltan cases.bin u out_orig.bin\n");
    else {
        for (;;) {
            int k = readall(fc, cb, sizeof cb) / REC;
            if (k <= 0 || readall(fo, ob, k * OREC) != k * OREC) break;
            for (int i = 0; i < k; i++, ncases++) {
                const uint32_t *rec = (const uint32_t *)(cb + i * REC);
                memset(mem, 0, sizeof mem);
                memcpy(mem, cb + i * REC + 36, ARENA);
                uint32_t r = TFN[rec[0]](mem, rec + 1);
                const uint8_t *o = ob + i * OREC;
                if (memcmp(&r, o, 4) || memcmp(mem, o + 4, ARENA)) bad[rec[0]]++;
                sceIoWrite(fv, &r, 4);
                sceIoWrite(fv, mem, ARENA);
                if (ncases < 400) { /* tiempo: 200 repeticiones del caso, sin copias */
                    memcpy(mem, cb + i * REC + 36, ARENA);
                    uint64_t t0 = sceKernelGetProcessTimeWide();
                    for (int j = 0; j < 200; j++) TFN[rec[0]](mem, rec + 1);
                    us[rec[0]] += sceKernelGetProcessTimeWide() - t0;
                    timed[rec[0]] += 200;
                }
            }
        }
        n = snprintf(log, sizeof log, "reloj CPU %d MHz, GPU %d MHz, casos %d, FPSCR 0x%08x\n",
                     scePowerGetArmClockFrequency(), scePowerGetGpuClockFrequency(), ncases, (unsigned)fpscr);
        sceIoClose(fv);
        for (int f = 0; f < NFUNCS; f++)
            n += snprintf(log + n, sizeof log - n,
                          "%-11s distintos %d  %.3f us/llamada [CPU-bound] (traduccion sin optimizar, un nucleo)\n",
                          nm[f], bad[f], timed[f] ? (double)us[f] / timed[f] : 0.0);
    }
    SceUID f = sceIoOpen(DIR "result.txt", SCE_O_WRONLY | SCE_O_CREAT | SCE_O_TRUNC, 0666);
    if (f >= 0) { sceIoWrite(f, log, n); sceIoClose(f); }
    sceKernelExitProcess(0);
    return 0;
}
