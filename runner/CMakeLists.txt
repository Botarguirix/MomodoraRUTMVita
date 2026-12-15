cmake_minimum_required(VERSION 3.16)
project(ValdisStoryVita C CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
if(NOT CMAKE_BUILD_TYPE)
    set(CMAKE_BUILD_TYPE Release)
endif()

# Codigo nativo (AOT) generado con vsaot a partir de TU game.vsd: build/aot_gen. Opcional; sin el, todo se interpreta.
option(VS_AOT "Compilar los scripts del juego a codigo nativo (build/aot_gen)" ON)
set(VS_AOT_DIR "${CMAKE_SOURCE_DIR}/../build/aot_gen" CACHE PATH "Carpeta con el codigo AOT generado por vsaot")
set(AOT_DIR ${VS_AOT_DIR})
# Solo herramientas de PC (vsconv, vsaot, vsdinfo), sin el runner de PC ni SDL2: lo usa tools/build_aot_vpk.sh
option(VS_TOOLS_ONLY "Compilar solo las herramientas de PC" OFF)
set(AOT_SRC "")
if(VS_AOT AND EXISTS ${AOT_DIR}/aot_table.cpp)
    file(GLOB AOT_SRC ${AOT_DIR}/aot_*.cpp)
    set_source_files_properties(${AOT_SRC} PROPERTIES COMPILE_OPTIONS "-fno-exceptions;-Wno-unused-label;-Wno-unused-variable;-Wno-unused-but-set-variable")
    # Vita: el codigo AOT es enorme (34 MB) y la cache de instrucciones de la Cortex-A9 es de 32 KB: scripts como
    # nme_v_demon_script ocupaban 107 KB con -O3 y se ejecutan en cada trampa/enemigo y frame. -Os reduce su tamano.
    # 2026-11-19: con -Os el codigo baja de 36 a 21 MB. El cuelgue al probarlo resulto ser el bloqueo de archivos del
    # agente (con -O3 tambien se colgaba hasta reiniciar la Vita), asi que falta medirlo bien. Por defecto -O3.
    option(VS_AOT_OS "AOT con -Os en la Vita (pendiente de medir)" OFF)
    if(VITA AND VS_AOT_OS)
        set_property(SOURCE ${AOT_SRC} APPEND PROPERTY COMPILE_OPTIONS "-Os")
    endif()
    message(STATUS "AOT: ${AOT_DIR}")
endif()

set(CORE_SRC
    src/vsd.cpp src/vm.cpp src/runtime.cpp
    src/fn_core.cpp src/fn_draw.cpp src/fn_audio.cpp src/particles.cpp
    src/gfx.cpp src/audio.cpp src/bgio.cpp
    src/convert.cpp src/convert_vsd.cpp src/stbimpl.cpp src/debugtour.cpp src/lang.cpp src/bossrush.cpp src/logros.cpp src/modos.cpp src/vaot.cpp
    src/yyc.cpp src/fn_momo.cpp)
# Momodora (ruta mixta): logica YYC traducida desde el ejecutable de Mac (tools/mixta/xlall.py -> work/mixta/gen/libgml.a)
set(MOMO_GML_LIB "${CMAKE_SOURCE_DIR}/../work/mixta/gen/libgml.a" CACHE FILEPATH "Biblioteca con la logica traducida")
set(MOMO_XLRT_DIR "${CMAKE_SOURCE_DIR}/../tools/mixta")

# vsdinfo: herramienta de volcado (sin dependencias)
if(NOT VITA)
    add_executable(vsdinfo src/vsd.cpp tools/vsdinfo.cpp)
    add_executable(vsaot src/vsd.cpp tools/vsaot.cpp)
    target_include_directories(vsaot PRIVATE src)
    add_executable(vsconv src/convert.cpp src/convert_vsd.cpp src/stbimpl.cpp tools/vsconv.cpp)
    target_include_directories(vsconv PRIVATE src)
    target_link_libraries(vsconv PRIVATE z)
    target_include_directories(vsdinfo PRIVATE src)
endif()

if(VITA)
    include("$ENV{VITASDK}/share/vita.cmake" REQUIRED)
    set(VITA_APP_NAME "Momodora RUtM")
    set(VITA_TITLEID "MOMO00003")
    set(VITA_VERSION "01.20")
    # Momodora: logica traducida (work/mixta/gen) compilada para ARM. -Os (tamano) y sin vectorizar: NEON siempre es FZ
    # MOMO_GML_PREBUILT=ruta/libmomogml.a: usar la logica traducida ya compilada (tarda ~16 min en compilarse entera)
    if(MOMO_GML_PREBUILT)
        add_library(momogml STATIC IMPORTED)
        set_target_properties(momogml PROPERTIES IMPORTED_LOCATION "${MOMO_GML_PREBUILT}")
    else()
    file(GLOB MOMO_GML_SRC "${CMAKE_SOURCE_DIR}/../work/mixta/gen/xl_*.c")
    add_library(momogml STATIC ${MOMO_GML_SRC})
    target_include_directories(momogml PRIVATE ${MOMO_XLRT_DIR} "${CMAKE_SOURCE_DIR}/../work/mixta/gen")
    target_compile_options(momogml PRIVATE -O2 -marm -DXL_NOCHECK -w -fno-tree-vectorize -fno-strict-aliasing)   # -marm: en Thumb las funciones enormes dan "conditional branch out of range"
    endif()
    add_executable(vsvita ${CORE_SRC} ${AOT_SRC} src/main_vita.cpp)
    if(AOT_SRC)
        target_compile_definitions(vsvita PRIVATE VS_HAVE_AOT)
        target_include_directories(vsvita PRIVATE ${AOT_DIR})
    endif()
    target_include_directories(vsvita PRIVATE src ${MOMO_XLRT_DIR})
    # el runtime registra las funciones con constructores estaticos: no descartar objetos
    target_compile_options(vsvita PRIVATE -O3 -Wall -Wno-unused-function -fno-fast-math -fno-exceptions -fno-unwind-tables -fno-asynchronous-unwind-tables)   # sin tablas de desenrollado: vita-elf-create (SDK 2026-08) se cae con mas de ~4958 entradas .ARM.exidx
    # modo pruebas sin golpes: playerHit/playerHurt pasan por yyc.cpp (__wrap_), que con el modo dios no hacen nada
    # vita-elf-create pone ~4 KB de datos suyos entre el codigo y los datos (alineados a 64 KB): si el codigo acaba justo antes de ese
    # limite no caben, y falla o se cae (0xC0000005) segun el tamano del programa. El script de enlazado del SDK deja reservar el hueco.
    target_link_options(vsvita PRIVATE -Wl,--defsym=__sce_headroom=0x2000)
    target_link_options(vsvita PRIVATE -Wl,--wrap=F_beb00 -Wl,--wrap=F_bc6e3 -Wl,--wrap=F_ca757 -Wl,--wrap=F_1ea98f -Wl,--wrap=F_85928 -Wl,--wrap=F_11259 -Wl,--wrap=F_15014 -Wl,--wrap=F_bd409 -Wl,--wrap=F_39ccd -Wl,--wrap=F_3cd83 -Wl,--wrap=F_3dc09 -Wl,--wrap=F_39894 -Wl,--wrap=F_3ea8f -Wl,--wrap=F_6aa7ad -Wl,--wrap=F_6a86c6 -Wl,--wrap=F_21a629 -Wl,--wrap=F_2139c2 -Wl,--wrap=F_23ecd1 -Wl,--wrap=F_13c27 -Wl,--wrap=F_4b1c)
    target_link_libraries(vsvita PRIVATE momogml
        vitaGL vitashark SceShaccCgExt mathneon taihen_stub SceShaccCg_stub
        vorbisfile vorbis ogg z
        SceKernelDmacMgr_stub SceCommonDialog_stub SceGxm_stub SceDisplay_stub SceSysmodule_stub SceAppMgr_stub
        SceCtrl_stub SceTouch_stub ScePvf_stub SceAudio_stub ScePower_stub SceRtc_stub SceLibKernel_stub SceIofilemgr_stub
        pthread m c)
    vita_create_self(eboot.bin vsvita UNSAFE)
    # Icono y LiveArea: con arte del juego (tools/make_livearea_personal.py, carpeta ignorada por git) si existe; si no, sin LiveArea
    set(SCE_ART ${CMAKE_SOURCE_DIR}/vita/sce_sys_personal)
    set(FICHA)
    if(EXISTS ${SCE_ART}/controles.png AND EXISTS ${SCE_ART}/controles_txt.png)   # ficha de controles del menu del juego (960x544)
        set(FICHA FILE ${SCE_ART}/controles.png controles.png FILE ${SCE_ART}/controles_txt.png controles_txt.png)
    endif()
    # Letras libres (SIL OFL 1.1) con su licencia: app0:fuentes (MENU MODS -> Fuente)
    set(FUENTES_VPK "")
    file(GLOB FUENTES_TTF ${CMAKE_SOURCE_DIR}/vita/fuentes/*.ttf)
    foreach(f ${FUENTES_TTF})
        get_filename_component(n ${f} NAME)
        list(APPEND FUENTES_VPK FILE ${f} "fuentes/${n}")
    endforeach()
    list(APPEND FUENTES_VPK FILE ${CMAKE_SOURCE_DIR}/vita/fuentes/LICENCIAS_OFL.txt fuentes/LICENCIAS_OFL.txt)
    if(EXISTS ${SCE_ART}/icon0.png)
        vita_create_vpk(vsvita.vpk ${VITA_TITLEID} eboot.bin VERSION ${VITA_VERSION} NAME ${VITA_APP_NAME}
            FILE ${SCE_ART}/icon0.png sce_sys/icon0.png
            FILE ${SCE_ART}/pic0.png sce_sys/pic0.png
            FILE ${SCE_ART}/livearea/contents/bg.png sce_sys/livearea/contents/bg.png
            FILE ${SCE_ART}/livearea/contents/startup.png sce_sys/livearea/contents/startup.png
            FILE ${CMAKE_SOURCE_DIR}/vita/sce_sys/livearea/contents/template.xml sce_sys/livearea/contents/template.xml ${FICHA} ${FUENTES_VPK})
    else()
        vita_create_vpk(vsvita.vpk ${VITA_TITLEID} eboot.bin VERSION ${VITA_VERSION} NAME ${VITA_APP_NAME} ${FUENTES_VPK})
    endif()
    # Copia con el nombre publico: MomodoraRUTMVita-<version>.vpk (vsvita.vpk se queda para los scripts)
    set(VS_VERSION_TEXTO "1.2.0")
    add_custom_target(vpk_con_nombre ALL
        COMMAND ${CMAKE_COMMAND} -E copy ${CMAKE_CURRENT_BINARY_DIR}/vsvita.vpk ${CMAKE_CURRENT_BINARY_DIR}/MomodoraRUTMVita-${VS_VERSION_TEXTO}.vpk
        DEPENDS vsvita.vpk)
elseif(NOT VS_TOOLS_ONLY)
    find_package(SDL2 REQUIRED)
    find_package(OpenGL REQUIRED)
    add_executable(vsrunner ${CORE_SRC} ${AOT_SRC} src/main_pc.cpp)
    if(AOT_SRC)
        target_compile_definitions(vsrunner PRIVATE VS_HAVE_AOT)
    endif()
    target_include_directories(vsrunner PRIVATE src ${SDL2_INCLUDE_DIRS} ${MOMO_XLRT_DIR})
    target_compile_options(vsrunner PRIVATE -O2 -Wall -Wno-unused-function -fno-fast-math)
    target_link_libraries(vsrunner PRIVATE ${SDL2_LIBRARIES} OpenGL::GL vorbisfile vorbis ogg z ${MOMO_GML_LIB})
    target_link_options(vsrunner PRIVATE -Wl,--wrap=F_beb00 -Wl,--wrap=F_bc6e3 -Wl,--wrap=F_ca757 -Wl,--wrap=F_1ea98f -Wl,--wrap=F_85928 -Wl,--wrap=F_11259 -Wl,--wrap=F_15014 -Wl,--wrap=F_bd409 -Wl,--wrap=F_39ccd -Wl,--wrap=F_3cd83 -Wl,--wrap=F_3dc09 -Wl,--wrap=F_39894 -Wl,--wrap=F_3ea8f -Wl,--wrap=F_6aa7ad -Wl,--wrap=F_6a86c6 -Wl,--wrap=F_21a629 -Wl,--wrap=F_2139c2 -Wl,--wrap=F_23ecd1 -Wl,--wrap=F_4b1c -Wl,--wrap=F_a4b5 -Wl,--wrap=F_130e6 -Wl,--wrap=F_13c27 -Wl,--wrap=F_14ddb -Wl,--wrap=F_b0593 -Wl,--wrap=F_40ae1 -Wl,--wrap=F_1bb956 -Wl,--wrap=F_406f4 -Wl,--wrap=F_b2c30 -Wl,--wrap=F_2b7c2 -Wl,--wrap=F_2c13c -Wl,--wrap=F_260560 -Wl,--wrap=F_b57f6 -Wl,--wrap=F_1bce04 -Wl,--wrap=F_412d0 -Wl,--wrap=F_50cc3 -Wl,--wrap=F_c1ad2 -Wl,--wrap=F_39327)   # modo pruebas sin golpes (yyc.cpp)
    if(WIN32)
        target_link_libraries(vsrunner PRIVATE winmm)
    endif()
    if(WIN32)
        target_link_options(vsrunner PRIVATE -mconsole)
    endif()
endif()
