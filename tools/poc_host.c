/* Ejecuta en el PC las funciones traducidas sobre cases.bin. */
#include <stdio.h>
#include <fcntl.h>
#include <io.h>
#include "poc_runtime.h"
#include "translated.inc"

int main(void) {
    static uint8_t mem[MEMSIZE];
    uint32_t rec[9];
    _setmode(0, _O_BINARY);
    _setmode(1, _O_BINARY);
    while (fread(rec, 4, 9, stdin) == 9) {
        memset(mem, 0, sizeof mem);
        if (fread(mem, 1, ARENA, stdin) != ARENA) return 2;
        uint32_t r = TFN[rec[0]](mem, rec + 1);
        fwrite(&r, 4, 1, stdout);
        fwrite(mem, 1, ARENA, stdout);
    }
    return 0;
}
