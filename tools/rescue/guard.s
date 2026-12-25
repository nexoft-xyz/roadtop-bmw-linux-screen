@ Flash write guard for the recovery U-Boot (vendor U-Boot 2014.04, link base 0xf00040).
@ The driver starts a program or an erase at four places only. Each is a "bl" to a trigger routine:
@   0xf0425c  program, raw          page in r7   -> 0xf03708 (DMA)
@   0xf04780  program, with ECC     page in r7   -> 0xf03708 (DMA)
@   0xf04510  program execute 0x10  page in r7   -> 0xf03784 (PIO)
@   0xf04b34  block erase 0xd8      page in r6   -> 0xf03784 (PIO)
@ These four now call the code below. Reads are not touched.
@ An operation passes only if FIRST <= page < END. Both start as 0: nothing can be written
@ until the script has checked the unit and opened the window.
@ The words live in the copy of U-Boot at its load address (it is never moved or overwritten),
@ so the script knows their address. r0 (device) and lr are passed on unchanged.
        .syntax unified
        .arch armv7-a
        .arm
        .text
start:
g_dma:  mov     r1, r7
        mov     r2, #0                  @ 0 = program through DMA
        b       check
g_exec: mov     r1, r7
        mov     r2, #1                  @ 1 = program execute
        b       check
g_erase:
        mov     r1, r6
        mov     r2, #2                  @ 2 = erase
check:  ldr     ip, words
        ldr     r3, [ip, #0]            @ FIRST page allowed
        cmp     r1, r3
        blo     refuse
        ldr     r3, [ip, #4]            @ END: first page not allowed
        cmp     r1, r3
        bhs     refuse
        ldr     r3, [ip, #8]            @ count of allowed operations
        add     r3, r3, #1
        str     r3, [ip, #8]
        cmp     r2, #0
        beq     start + (0xf03708 - CAVE)
        b       start + (0xf03784 - CAVE)
refuse: ldr     r3, [ip, #12]           @ count of refused operations
        add     r3, r3, #1
        str     r3, [ip, #12]
        str     r1, [ip, #16]           @ last refused page
        str     r2, [ip, #20]           @ last refused kind
        mvn     r0, #0                  @ the driver sees "failed", nothing is started
        bx      lr
words:  .word   WORDS
