/* fix7: entry at 0x1D4 like FUZIX CPU_EntryPoint;
 * data/bss/stack in 64 KB work RAM at 0xFF0000. */
OUTPUT_FORMAT("elf32-m68k")
ENTRY(entry)
MEMORY
{
	ROM  (rx)  : ORIGIN = 0x00000000, LENGTH = 0x80000
	WRAM (rwx) : ORIGIN = 0x00FF0000, LENGTH = 0x10000
}
SECTIONS
{
	.vectors : { KEEP(*(.vectors)) } > ROM
	.header  : { KEEP(*(.header)) } > ROM
	. = 0x1D4;
	.text    : { *(.text*) *(.rodata*) } > ROM
	.data : AT(LOADADDR(.text) + SIZEOF(.text))
	{
		__data_start = .;
		*(.data*)
		__data_end = .;
	} > WRAM
	__data_load = LOADADDR(.data);
	.bss (NOLOAD) :
	{
		__bss_start = .;
		*(.bss*) *(COMMON)
		__bss_end = .;
	} > WRAM
	/DISCARD/ : { *(.comment) *(.note*) *(.eh_frame*) }
}
