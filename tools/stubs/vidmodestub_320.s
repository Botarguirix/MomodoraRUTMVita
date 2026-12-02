# libXxf86vm.so.1 sustituta: Xvfb no tiene la extension VidMode; se anuncia un unico modo de 320x720.
# XF86VidModeModeInfo (36 bytes): dotclock u32, hdisplay..hskew u16 x5, vdisplay..vtotal u16 x4, pad, flags u32, privsize, private
.intel_syntax noprefix
.text
.globl XF86VidModeQueryVersion
.type XF86VidModeQueryVersion,@function
XF86VidModeQueryVersion:          # (dpy, int *major, int *minor)
  mov eax,[esp+8]; mov dword ptr [eax],2
  mov eax,[esp+12]; mov dword ptr [eax],2
  mov eax,1; ret

.globl XF86VidModeSwitchToMode
.type XF86VidModeSwitchToMode,@function
XF86VidModeSwitchToMode: mov eax,1; ret
.globl XF86VidModeSetViewPort
.type XF86VidModeSetViewPort,@function
XF86VidModeSetViewPort: mov eax,1; ret

.globl XF86VidModeGetAllModeLines
.type XF86VidModeGetAllModeLines,@function
XF86VidModeGetAllModeLines:       # (dpy, screen, int *count, XF86VidModeModeInfo ***modes)
  push ebx
  call 1f
1: pop ebx
  add ebx, offset _GLOBAL_OFFSET_TABLE_ + (. - 1b)
  sub esp,8
  mov dword ptr [esp],48          # 2 punteros (lista terminada) + 1 ModeInfo, en un solo bloque: XFree() lo libera entero
  call malloc@PLT
  add esp,8
  test eax,eax; jz 2f
  lea ecx,[eax+8]
  mov [eax],ecx
  mov dword ptr [eax+4],0
  mov dword ptr [ecx],12587       # dotclock (kHz)
  mov word ptr [ecx+4],320
  mov word ptr [ecx+6],328
  mov word ptr [ecx+8],360
  mov word ptr [ecx+10],400
  mov word ptr [ecx+12],0
  mov word ptr [ecx+14],240
  mov word ptr [ecx+16],241
  mov word ptr [ecx+18],244
  mov word ptr [ecx+20],262
  mov word ptr [ecx+22],0
  mov dword ptr [ecx+24],0
  mov dword ptr [ecx+28],0
  mov dword ptr [ecx+32],0
  mov ecx,[esp+16]; mov dword ptr [ecx],1
  mov ecx,[esp+20]; mov [ecx],eax
  mov eax,1
  pop ebx; ret
2: pop ebx; xor eax,eax; ret
