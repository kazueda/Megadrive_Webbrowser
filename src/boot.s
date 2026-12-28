/* MD browser stage 1 browser ROM, fix9.
 *
 * fix1-fix6 all stayed on the EverDrive menu's pale grey
 * screen with no USB banner, while the platform-megadrive
 * FUZIX ROM boots on the same cartridge/console (user
 * report 2026-12-26: sd0 message, then panic: killed init
 * on the X7 SD build).  fix6's privilege-violation theory
 * was wrong: the working FUZIX entry itself executes
 * move.w #0x2700,%sr, so entry is in supervisor mode.
 *
 * fix9 therefore clones the proven FUZIX ROM shape as
 * closely as possible instead of guessing one field at a
 * time:
 *   - "SEGA SSF" header, byte-identical to fuzix.rom from
 *     0x180 on (serial GM XXXXXXXX-XX, checksum 0, ROM end
 *     0x001FFFFF, RAM 0x00380000-0x003FFFFF, SRAM "RA"
 *     field), only the title/copyright text differs
 *   - entry point at 0x1D4, inside the header notes area,
 *     exactly where FUZIX CPU_EntryPoint sits
 *   - initial SP 0x00FFE000 (FUZIX vector value)
 *   - entry code starts with FUZIX crt0.S SSF mapper init
 *     verbatim (word writes to $A130F0/$A130E6/$A130F2..FE,
 *     CTRL0 $8000 then $A000, delay loop), then TMSS +
 *     VDP status read, FUZIX VDP register table, VRAM
 *     clear, move.w #0x2700,%sr -- same order as FUZIX
 *   - .rom extension, no 512 KB / 4 MB zero padding
 *     (browser code is ~6 KB; FUZIX ROM is 48,496 B)
 * Backdrop markers red -> green -> blue (each short)
 * are kept after the FUZIX-order init, before main().
 */
	.section .vectors, "a"
	.globl	vectors
vectors:
	.long	0x00FFE000	/* initial SSP (FUZIX value) */
	.long	entry		/* reset entry (0x1D4) */
	.long	halt_stub
	.long	halt_stub
	.long	halt_stub
	.long	halt_stub
	.long	halt_stub
	.long	halt_stub
	.long	halt_stub
	.long	halt_stub
	.long	halt_stub
	.long	halt_stub
	.long	halt_stub
	.long	halt_stub
	.long	halt_stub
	.long	halt_stub
	.rept	8
	.long	halt_stub
	.endr
	.long	rte_stub
	.long	rte_stub
	.long	rte_stub
	.long	rte_stub
	.long	rte_stub
	.long	rte_stub
	.long	rte_stub
	.long	rte_stub
	.rept	16
	.long	halt_stub
	.endr
	.rept	16
	.long	halt_stub
	.endr

	.section .header, "a"
	.ascii	"SEGA SSF        "
	.ascii	"KAZUEDA         "
	.ascii	"MD BROWSER STAGE2                               "
	.ascii	"MD BROWSER STAGE2                               "
	/* 0x180 on: byte-identical to working fuzix.rom */
	.ascii	"GM XXXXXXXX-XX"
	.short	0
	.ascii	"J               "
	.long	0x00000000
	.long	0x001FFFFF
	.long	0x00380000
	.long	0x003FFFFF
	.ascii	"RA"
	.short	0xE020
	.long	0x00200000
	.long	0x003FFFFF
	.long	0x00000000
	.long	0x00000000
	.ascii	"  E             "

	.text
	.globl	entry
entry:
	lea	0x00FFE000, %sp
	/* --- FUZIX crt0.S SSF init, verbatim --- */
	move.w	#0x8000, 0xA130F0
	move.w	#0x0001, 0xA130E6
	move.w	#0x0001, 0xA130F2
	move.w	#0x0002, 0xA130F4
	move.w	#0x0003, 0xA130F6
	move.w	#0x0000, 0xA130F8
	move.w	#0x0001, 0xA130FA
	move.w	#0x0002, 0xA130FC
	move.w	#0x0003, 0xA130FE
	move.w	#0xA000, 0xA130F0
	move.w	#1000, %d0
1:	nop
	subq.w	#1, %d0
	bne.s	1b
	/* --- TMSS, FUZIX VDP_WriteTMSS order --- */
	move.b	0xA10001, %d0
	and.b	#0x0F, %d0
	beq.s	1f
	move.l	#0x53454741, 0xA14000
1:	move.w	0xC00004, %d0
	/* Z80 held in reset (browser polls IO ports itself) */
	move.w	#0x0100, 0xA11100
	move.w	#0x0000, 0xA11200
	/* --- VDP registers: FUZIX VDPRegisters table --- */
	lea	vdp_regs(%pc), %a0
	move.w	#24-1, %d0
	move.w	#0x8000, %d1
1:	move.b	(%a0)+, %d1
	move.w	%d1, 0xC00004
	addi.w	#0x0100, %d1
	dbra	%d0, 1b
	/* --- Clear VRAM, FUZIX VDP_ClearVRAM order --- */
	move.l	#0x40000000, 0xC00004
	move.w	#(0x10000/4)-1, %d0
1:	move.l	#0, 0xC00000
	dbra	%d0, 1b
	/* FUZIX sets SR here; entry is supervisor mode. */
	move.w	#0x2700, %sr
	/* VSRAM vertical scroll = 0 for both planes */
	move.l	#0x40000010, 0xC00004
	move.w	#0x0000, 0xC00000
	move.w	#0x0000, 0xC00000
	/* Palette: 0 black, 1 red, 2 green, 3 blue */
	move.l	#0xC0000000, 0xC00004
	move.w	#0x0000, 0xC00000
	move.w	#0x000E, 0xC00000
	move.w	#0x00E0, 0xC00000
	move.w	#0x0E00, 0xC00000
	move.w	#0x8701, 0xC00004	/* red */
	bsr	marker_hold
	/* Copy .data, clear .bss */
	lea	__data_load, %a0
	lea	__data_start, %a1
	lea	__data_end, %a2
1:	cmp.l	%a2, %a1
	bhs.s	2f
	move.b	(%a0)+, (%a1)+
	bra.s	1b
2:	lea	__bss_start, %a1
	lea	__bss_end, %a2
	moveq	#0, %d0
1:	cmp.l	%a2, %a1
	bhs.s	2f
	move.b	%d0, (%a1)+
	bra.s	1b
2:	move.w	#0x8702, 0xC00004	/* green */
	bsr	marker_hold
	move.w	#0x8703, 0xC00004	/* blue */
	bsr	marker_hold
	jsr	main
1:	bra.s	1b

halt_stub:
	bra.s	halt_stub
rte_stub:
	rte

marker_hold:
	move.l	#90000, %d7
1:	subq.l	#1, %d7
	bne.s	1b
	rts

/* FUZIX platform-megadrive VDPRegisters, verbatim. */
vdp_regs:
	.byte	0x14, 0x74, 0x30, 0x00, 0x07, 0x78, 0x00, 0x00
	.byte	0x00, 0x00, 0x08, 0x00, 0x81, 0x3F, 0x00, 0x02
	.byte	0x01, 0x00, 0x00, 0xFF, 0xFF, 0x00, 0x00, 0x80
	.even
