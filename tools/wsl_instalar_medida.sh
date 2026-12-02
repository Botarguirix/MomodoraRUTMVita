#!/bin/bash
# Instala en WSL (Ubuntu) lo necesario para ejecutar la build de Linux de Momodora y contar instrucciones por frame.
# Se lanza con sudo: pide la contraseña del usuario de WSL.
set -e
echo "== Activando la arquitectura i386"
dpkg --add-architecture i386
apt-get update
pick() { for p in "$@"; do apt-cache show "$p" >/dev/null 2>&1 && { echo "$p"; return; }; done; echo "FALTA:$1" >&2; }
PKGS="libc6:i386 libstdc++6:i386 libgcc-s1:i386 zlib1g:i386 libx11-6:i386 libxext6:i386 libxrandr2:i386
 libxxf86vm1:i386 libgl1:i386 libglu1-mesa:i386 libgl1-mesa-dri:i386 libopenal1:i386
 $(pick libcurl4t64:i386 libcurl4:i386) xvfb valgrind xauth"
echo "== Instalando: $PKGS"
apt-get install -y --no-install-recommends $PKGS
echo "== Listo"
ls /usr/libexec/valgrind/ | grep -E "callgrind-x86|memcheck-x86" || echo "AVISO: valgrind sin soporte x86-32"
echo "INSTALACION_OK"
