TC      ?=
PREFIX  ?= m68k-elf-
CC       = $(if $(TC),$(TC)/,)$(PREFIX)gcc
LD       = $(if $(TC),$(TC)/,)$(PREFIX)ld
OBJCOPY  = $(if $(TC),$(TC)/,)$(PREFIX)objcopy
LIBGCC   = $(shell $(CC) -m68000 -print-libgcc-file-name)
CFLAGS   = -m68000 -ffreestanding -nostdlib -fno-builtin -Os -Wall -Wextra -std=c99

# stage2 ROM is >64 KB (Misaki Japanese font in ROM), so
# there is no 64k-padded variant any more.
all: md-browser-stage2-fix6.rom

boot.o: boot.s
	$(CC) $(CFLAGS) -c -o $@ $<
main.o: main.c font8x8.h jpfont.h about_img.h
	$(CC) $(CFLAGS) -c -o $@ $<
md-browser-stage2-fix6.elf: boot.o main.o linker.ld
	$(LD) -T linker.ld -o $@ boot.o main.o $(LIBGCC)
md-browser-stage2-fix6.rom: md-browser-stage2-fix6.elf verify.py
	$(OBJCOPY) -O binary $< $@
	python3 verify.py $@
clean:
	rm -f *.o *.elf md-browser-stage2-fix6.rom
.PHONY: all clean
