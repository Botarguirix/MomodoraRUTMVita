# libcurl.so.4 sustituta (version CURL_OPENSSL_3) para medir la build de Linux sin red.
# Las funciones que devuelven un manejador dan un puntero a un bloque estatico; el resto, 0 (CURLE_OK) o error.
.text
.macro RET0 name
.globl \name
.type \name,@function
\name: xor eax,eax; ret
.endm
.intel_syntax noprefix
.macro RETH name
.globl \name
.type \name,@function
\name: call 1f
1: pop eax; add eax, offset dummy - 1b; ret
.endm
RET0 curl_global_init
RET0 curl_global_cleanup
RETH curl_easy_init
RET0 curl_easy_cleanup
RET0 curl_easy_setopt
RETH curl_multi_init
RET0 curl_multi_add_handle
RET0 curl_multi_remove_handle
RET0 curl_multi_cleanup
RET0 curl_slist_free_all
RETH curl_slist_append
.globl curl_easy_getinfo
.type curl_easy_getinfo,@function
curl_easy_getinfo: mov eax,1; ret
# curl_multi_perform(multi, int *running): *running = 0
.globl curl_multi_perform
.type curl_multi_perform,@function
curl_multi_perform: mov eax,[esp+8]; test eax,eax; jz 2f; mov dword ptr [eax],0
2: xor eax,eax; ret
.data
dummy: .space 256
