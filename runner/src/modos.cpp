// Modos de juego del menu MODS (pedido del usuario, 13-12). Solo tocan los enemigos que la sala coloca al entrar; el resto
// del juego (jefes, objetos, blasones, llaves, puertas) queda igual.
//  - Master Quest x2/x3/x4: cada enemigo colocado sale N veces. La primera copia es del mismo tipo y las demas de un tipo al
//    azar, asi aparecen enemigos de otras zonas por todo el mapa.
//  - Randomizer: cada enemigo colocado se cambia por uno al azar de la lista. El azar sale de una semilla guardada en
//    mods.ini, la sala y el id de la instancia: al volver a una sala salen los mismos enemigos.
#include "runtime.h"
#include "debugtour.h"
#include <cstdint>
#include <cmath>
#include <vector>

namespace vs {
void geomTouchObj(int obj); extern uint64_t gGeomEpoch;   // runtime.cpp

namespace {
// enemigos normales colocados en las salas (sin jefes, ataques, trampas, cofres ni adornos)
const char* kEnemigos[] = {"oImp", "oImpShield", "oBakgirl", "oBakman", "oPinaBakman", "oMonkey", "oPurpleGirl", "oPurpleGirl2",
    "oSlugSpider", "oSkeletonEnemySniper", "oSkeletonEnemyPatrol", "oSkeletonEnemyGuard", "oEnemyDog", "oCurseSkull", "oMamaLadybug",
    "oCursedLadybug", "oLanternWander", "oYellowMage", "oCatPheasant", "oFroreEnemy", "oShadowAssassin", "oTomato",
    // estos dependen de donde estan (cuadros, estatuas, drones del escaner): se copian en Master Quest pero no salen al azar
    "oMiniFrida", "oPaintingEnemy", "oStatueEnemy"};
const int kAlAzar = 22;   // los primeros kAlAzar de la lista pueden salir al azar

std::vector<int> gObj;      // id de objeto de cada entrada de kEnemigos (-1 si no existe)
std::vector<char> gEsEnemigo;   // por id de objeto: 1 si esta en la lista
bool gListo = false;

void preparar(Game& g) {
    if (gListo) return; gListo = true;
    gEsEnemigo.assign(g.d.objects.size(), 0);
    for (const char* n : kEnemigos) {
        int o = -1; for (size_t k = 0; k < g.d.objects.size(); k++) if (g.d.objects[k].name == n) { o = (int)k; break; }
        gObj.push_back(o); if (o >= 0) gEsEnemigo[o] = 1;
    }
}
uint64_t mezcla(uint64_t x) { x += 0x9e3779b97f4a7c15ull; x = (x ^ (x >> 30)) * 0xbf58476d1ce4e5b9ull; x = (x ^ (x >> 27)) * 0x94d049bb133111ebull; return x ^ (x >> 31); }
int alAzar(uint64_t h) {
    for (int t = 0; t < 8; t++) { int o = gObj[(size_t)(mezcla(h + t) % kAlAzar)]; if (o >= 0) return o; }
    return -1;
}
bool esEnemigo(int obj) { return obj >= 0 && (size_t)obj < gEsEnemigo.size() && gEsEnemigo[obj]; }
}

// Randomizer: objeto que crea la sala en lugar de obj (o el mismo)
int modosObjeto(Game& g, int obj, int room, int instId) {
    if (!gMods.rnd) return obj;
    preparar(g);
    if (!esEnemigo(obj)) return obj;
    int o = alAzar(mezcla(((uint64_t)(uint32_t)gMods.semilla << 32) ^ ((uint64_t)room << 20) ^ (uint32_t)instId));
    if (o >= 0 && o != obj) logf("[modos] Randomizer: %s -> %s\n", g.d.objects[obj].name.c_str(), g.d.objects[o].name.c_str());
    return o >= 0 ? o : obj;
}

// Master Quest: copias de los enemigos que acaba de colocar la sala (antes de su evento Create). Las copias nuevas se
// anaden a creadas con el codigo de creacion del original solo si son del mismo tipo.
void modosCopias(Game& g, std::vector<std::pair<Instance*, int>>& creadas, int room) {
    if (gMods.mq < 2) return;
    preparar(g);
    static BuiltinFn pm = nullptr; static int solido = -2;
    if (solido == -2) { auto& reg = builtinRegistry(); auto it = reg.find("place_meeting"); pm = it != reg.end() ? it->second : nullptr;
        solido = -1; for (size_t k = 0; k < g.d.objects.size(); k++) if (g.d.objects[k].name == "oSolid") { solido = (int)k; break; } }
    const size_t n0 = creadas.size(); int hechas = 0;
    for (size_t q = 0; q < n0; q++) {
        Instance* i = creadas[q].first;
        if (!i || !i->alive || !esEnemigo(i->obj)) continue;
        for (int k = 1; k < gMods.mq; k++) {
            int o = i->obj, code = creadas[q].second;
            if (k >= 2) { int r = alAzar(mezcla(((uint64_t)(uint32_t)gMods.semilla << 32) ^ ((uint64_t)room << 20) ^ ((uint64_t)k << 52) ^ (uint32_t)i->id)); if (r >= 0 && r != o) { o = r; code = -1; } }
            // a los lados del original, alternando: +16, -16, +32...; si cae dentro de un solido, encima del original
            double dx = 16.0 * ((k + 1) / 2) * (k % 2 ? 1 : -1);
            Instance* c = g.createInstance(i->x + dx, i->y, o, false);
            if (!c) continue;
            c->xscale = i->xscale; c->yscale = i->yscale;
            if (pm && solido >= 0) { Ctx cx{c, c}; Value a[3] = {Value((double)c->x), Value((double)c->y), Value((double)solido)};
                if (pm(g, cx, a, 3).truthy()) { c->x = i->x; c->y = i->y; } }
            gGeomEpoch++; geomTouchObj(c->obj);
            creadas.push_back({c, code}); hechas++;
        }
    }
    if (hechas) logf("[modos] Master Quest x%d: %d enemigos mas en %s\n", gMods.mq, hechas, g.d.rooms[room].name.c_str());
}
}
