/* MD browser stage2 fix5: dual link (EverDrive X7
 * USB UART + IO Port EXT serial 4800 bps).
 * Auto-detect: HELLO is sent alternately on both
 * transports every 2 s until a bridge answers; the
 * answering transport is then locked (screen shows
 * LINK:ED Vn / LINK:EXT Vn).  Saturn keyboard
 * F1=auto, F2=EverDrive only, F3=EXT only.
 * EXT serial registers: TxData $A1001B, RxData
 * $A1001D, S-Ctrl $A1001F = $30 (4800 bps, SIN+SOUT;
 * TL pin6=Tx, TR pin9=Rx, 5V TTL, 8N1, no flow
 * control).  S-Ctrl must be read before every Tx/Rx
 * (undocumented hardware quirk, plutiedev).
 * Bridge V12: --port COM9 (EverDrive, 115200) or
 * --port COMx --ext (EXT cable, 4800, chunk 128);
 * --no-images recommended on EXT (480 B/s).
 * Hardware-unverified (ED path is fix2 code moved
 * behind the transport switch; EXT path is new).
 *
 * stage2 fix2: flicker fix.
 * Hardware (mai.co.jp, DONE 20775B) showed layout +
 * images working but the screen flickered.  Cause:
 * draw_screen() ran a FULL page render every 30
 * frames even when idle (and every frame during a
 * fetch), and each render reset the Japanese glyph
 * cache and re-uploaded every glyph tile, every
 * visible image tile and the image palette, mostly
 * during active display; image rows were also
 * blanked before being rewritten.  Fix:
 *  - idle/fetch: only header/footer (chrome) is
 *    redrawn, at most every 30 frames; the page is
 *    rendered only when it actually changes
 *    (fetch done, scroll, about:home).  During a
 *    fetch the old page stays up, status shows RECV.
 *  - Japanese glyph cache persists across renders
 *    (reset only when >850/1024 slots are used);
 *    image rows are cached per page (reset on a new
 *    page, or deferred when the tile area wraps).
 *  - full/chrome draws wait for VBlank (RX drained
 *    while waiting); image rows are written in one
 *    pass without pre-blanking.
 * Bridge is unchanged V8.
 *
 * Stage2: layout + image display.
 * Bridge V7 does HTML layout server-side (WILD role):
 * 38-cell pre-wrapped lines, heading/bold/link
 * attributes, centre/right alignment, lists, and
 * images converted to VDP tiles with one joint
 * 15-colour palette per page.  ROM renders lines and
 * image rows, records visible link rectangles, and
 * A-button / Alt+Enter clicks follow links; B button
 * / Alt+Left goes back (history stack).
 * Japanese display confirmed on hardware in fix5
 * (mai.co.jp DONE 794B, readable) before this stage.
 *
 * Stage 1 fix5.
 * fix5 (2026-12-26): Shift combinations did not work
 * on hardware (plain keys and the dedicated ':' key
 * did).  Cause: kbd_poll treated every packet with
 * Make=0 as a Break.  Per the Saturn keyboard packet
 * format (plutiedev), nibble 8 is Make|1|1|Break;
 * an idle packet has Make=0 AND Break=0 ("nothing
 * has changed") while the scancode nibbles still
 * carry the last key.  Draining up to 8 packets per
 * frame therefore turned the packet right after a
 * Shift make into a fake Shift break, clearing
 * shift_down (and alt_down / arrow_down) in the
 * same frame, before the shifted key was pressed.
 * Fix: only packets with Make or Break set are key
 * events; an idle packet ends the drain.  Packet
 * header nibbles ($3,$4) are also validated now.
 * Bridge is unchanged V6 (Japanese, from fix4).
 *
 * fix4 (2026-12-26): Japanese display.  Hardware photo
 * showed mai.co.jp fetched (DONE 602B) but every
 * Japanese character rendered as '.': the bridge
 * replaced non-ASCII with '.' and the ROM had no
 * Japanese font.  Fix, following the FudeBrowZer/WILD
 * split (server converts, client displays):
 *  - bridge V6 converts HTML to Shift_JIS text
 *    (charset sniffing: header, <meta>, UTF-8 /
 *    Shift_JIS / EUC-JP / ISO-2022-JP fallback);
 *  - ROM embeds Misaki Gothic 8x8 (JIS X 0208
 *    ku 1-84 + halfwidth kana, jpfont.h, generated
 *    by gen_jpfont.py) and uploads glyphs for the
 *    visible page into dynamic VDP tiles 128..1151
 *    through a hash cache reset on every render
 *    (visible cells max 38x20=760 < 1024 slots, so a
 *    tile is never overwritten within one frame).
 * ROM is now >64 KB; no 64k-padded variant.
 *
 * fix1 (2026-12-26): photo showed FETCHING (WAIT HDR)
 * while the PC ran the OLD bridge in monitor mode
 * (HELLO/GET echoed as hex, never answered).  Referencing
 * MSX FudeBrowZer (fb.bin: "FudeBrowZer vr. 1.2",
 * about: pages, WILD server does conversion):
 *  - about:home local page shown at boot, no bridge needed
 *  - bridge file is md_pico_bridge.py again (same command
 *    as before, V4, always answers HELLO/GET)
 *  - HTML->text conversion moves to the bridge (WILD role);
 *    MD only displays text lines
 *  - HDR wait shortened to 6s with explicit diagnosis and
 *    automatic GET retry (max 3) instead of 20s silence.
 *
 * Stage 0 closed 2026-12-26: fix9 displayed, pad mouse
 * worked (CLICK L:4), MD->PC banner arrived, and one
 * PC->MD byte arrived (RX TOTAL:1, STAT OR:4007,
 * RDSEEN:1).  The bridge in those photos was still v1
 * (old help text), so the v2 DTR/RTS change was not yet
 * tested; stage 1 therefore uses a distinct bridge file
 * name (md_pico_bridge_v3.py) and a HELLO handshake so
 * a stale bridge is visible on screen, plus CRC16 +
 * ACK/NAK chunk retransmission for PC->MD.
 *
 * Stage 1 scope: URL entry (Saturn keyboard port 2),
 * GET via the Windows bridge (Pico W role), HTML tag
 * stripping on the MD, 38-column text display with
 * scrolling.  Pad port 1 = mouse (D-pad, A=L B=M C=R,
 * Start=GO); Alt+arrows/Alt+Enter also work.  Links
 * and images are later stages.
 */
#include <stdint.h>
#include "font8x8.h"
#include "jpfont.h"
#include "about_img.h"

#define VDP_DATA (*(volatile uint16_t *)0xC00000)
#define VDP_CTRL (*(volatile uint16_t *)0xC00004)
#define ED_USB_DATA (*(volatile uint8_t *)0xA130E3)
#define ED_IO_STAT (*(volatile uint16_t *)0xA130E4)
#define ED_WRREADY 0x0002
#define ED_RDREADY 0x0004

#define IO_CTRL_EXT (*(volatile uint8_t *)0xA1000D)
#define IO_DATA_EXT (*(volatile uint8_t *)0xA10007)
#define IO_TX_EXT (*(volatile uint8_t *)0xA1001B)
#define IO_RX_EXT (*(volatile uint8_t *)0xA1001D)
#define IO_SCTRL_EXT (*(volatile uint8_t *)0xA1001F)
#define EXT_TFUL 0x01
#define EXT_RRDY 0x02
#define EXT_RERR 0x04
#define IO_CTRL1 (*(volatile uint8_t *)0xA10009)
#define IO_DATA1 (*(volatile uint8_t *)0xA10003)
#define IO_CTRL2 (*(volatile uint8_t *)0xA1000B)
#define IO_DATA2 (*(volatile uint8_t *)0xA10005)

#define PLANE_A 0xC000
#define SPRITE_TABLE 0xF000	/* VDP reg 5 = 0x78, FUZIX value */
#define CURSOR_TILE 96		/* first tile after the font */
#define CURSOR_CLICK_TILE 97	/* red: left (A / Alt+Enter) */
#define CURSOR_MID_TILE 98	/* green: middle (B) */
#define CURSOR_RIGHT_TILE 99	/* blue: right (C) */
#define PLANE_W 64
#define COLS 40

/* ------------------------------------------------------------------ */
/* VDP text (register table / palette / font upload follow the        */
/* AROS+nugget loaders)                                               */
/* ------------------------------------------------------------------ */
/* FUZIX VDPRegisters table, except reg0 HInt off,
 * reg1 display+DMA (VInt enabled at end of vdp_init),
 * reg10 HInt freq 0.  fix1-fix6 used a different table
 * (window plane F000, sprite D800, window Y 0xFF). */
static const uint8_t vdp_regs[24] = {
	0x04, 0x44, 0x30, 0x00, 0x07, 0x78, 0x00, 0x00,
	0x00, 0x00, 0x00, 0x00, 0x81, 0x3F, 0x00, 0x02,
	0x01, 0x00, 0x00, 0xFF, 0xFF, 0x00, 0x00, 0x80
};

static void vdp_vram_addr(uint32_t addr)
{
	*(volatile uint32_t *)&VDP_CTRL =
		0x40000000 | ((addr & 0x3FFF) << 16) | ((addr & 0xC000) >> 14);
}

static void vdp_init(void)
{
	int i, g, y, x;

	for (i = 0; i < 24; i++)
		VDP_CTRL = 0x8000 | (i << 8) | vdp_regs[i];

	vdp_vram_addr(0);
	for (i = 0; i < 0x8000; i++)
		VDP_DATA = 0;

	/* All 4 palettes (auto-increment 2): 0 text/cursor,
	 * 1 image (joint palette uploaded per render),
	 * 2 heading/bold (yellow on dark blue),
	 * 3 link (cyan on black).  Glyph tiles use colour
	 * index 2 as foreground, 1 as background. */
	*(volatile uint32_t *)&VDP_CTRL = 0xC0000000;
	{
		static const uint16_t palettes[64] = {
			0x0000,0x0000,0x0EEE,0x000E,0x00E0,0x0E00,
			0,0,0,0,0,0,0,0,0,0,
			0x0000,0x0222,0x0444,0x0666,0x0888,0x0AAA,
			0x0CCC,0x0EEE,0,0,0,0,0,0,0,0,
			0x0000,0x0800,0x00EE,0,0,0,0,0,
			0,0,0,0,0,0,0,0,
			0x0000,0x0000,0x0EE0,0,0,0,0,0,
			0,0,0,0,0,0,0,0
		};
		for (i = 0; i < 64; i++)
			VDP_DATA = palettes[i];
	}

	/* VSRAM vertical scroll = 0 (planes A and B).
	 * A VRAM clear does not touch VSRAM; leftover
	 * scroll from the EverDrive menu can push the
	 * text plane off screen. */
	*(volatile uint32_t *)&VDP_CTRL = 0x40000010;
	VDP_DATA = 0;
	VDP_DATA = 0;

	vdp_vram_addr(0);
	for (g = 0; g < 96; g++) {
		for (y = 0; y < 8; y++) {
			uint8_t bits = md_font8x8[g * 8 + y];
			uint32_t row = 0;
			for (x = 0; x < 8; x++) {
				row <<= 4;
				row |= (bits & 0x80) ? 2 : 1;
				bits <<= 1;
			}
			*(volatile uint32_t *)&VDP_DATA = row;
		}
	}

	/* Cursor tiles (arrow): '.'=transparent, '#'=black
	 * outline, 'W'=white fill, 'R'=red fill (click). */
	{
		static const char *const arrow[8] = {
			"#.......", "##......", "#W#.....", "#WW#....",
			"#WWW#...", "#WWWW#..", "#WW###..", "#W#.#..."
		};
		int t;
		for (t = 0; t < 4; t++) {
			vdp_vram_addr(CURSOR_TILE * 32 + t * 32);
			for (y = 0; y < 8; y++) {
				uint32_t row = 0;
				for (x = 0; x < 8; x++) {
					char ch = arrow[y][x];
					int px = (ch == '#') ? 1 :
						 (ch == 'W') ? (t ? 2 + t : 2) : 0;
					row = (row << 4) | (uint32_t)px;
				}
				*(volatile uint32_t *)&VDP_DATA = row;
			}
		}
	}

	VDP_CTRL = 0x8164;	/* display on, DMA off (unused) */
}

static void put_at(int row, int col, const char *s)
{
	vdp_vram_addr(PLANE_A + (row * PLANE_W + col) * 2);
	while (*s) {
		char c = *s++;
		if (c < 32 || c > 127)
			c = '?';
		VDP_DATA = (uint16_t)(c - 32);
	}
}

/* Print s padded/truncated to width cells (clears leftovers). */
static void put_field(int row, int col, const char *s, int width)
{
	int n = 0;
	vdp_vram_addr(PLANE_A + (row * PLANE_W + col) * 2);
	while (n < width) {
		char c = *s ? *s++ : ' ';
		if (c < 32 || c > 127)
			c = '?';
		VDP_DATA = (uint16_t)(c - 32);
		n++;
	}
}

/* --- Japanese dynamic tiles (fix4) ---
 * ASCII font occupies tiles 0..95, cursor 96..99.
 * Japanese glyphs are uploaded on demand to tiles
 * JP_TILE_BASE..JP_TILE_BASE+JP_CACHE_SIZE-1
 * (VRAM 0x1000..0x8FFF, below plane A at 0xC000).
 * The cache is reset at the start of every page
 * render and only visible lines allocate, so at most
 * TEXT_COLS*TEXT_ROWS = 760 unique glyphs are live
 * and a tile written to the plane earlier in the same
 * frame is never overwritten by a different glyph. */
#define JP_TILE_BASE 128
#define JP_CACHE_SIZE 1024
static uint16_t jp_cache_key[JP_CACHE_SIZE];
static int jp_cache_count;

static void jp_cache_reset(void)
{
	int i;
	for (i = 0; i < JP_CACHE_SIZE; i++)
		jp_cache_key[i] = 0;
	jp_cache_count = 0;
}

static void jp_upload_tile(int tile, const uint8_t *glyph)
{
	int y, x;
	vdp_vram_addr((uint32_t)tile * 32);
	for (y = 0; y < 8; y++) {
		uint8_t bits = glyph[y];
		uint32_t row = 0;
		for (x = 0; x < 8; x++) {
			row <<= 4;
			row |= (bits & 0x80) ? 2 : 1;
			bits <<= 1;
		}
		*(volatile uint32_t *)&VDP_DATA = row;
	}
}

/* key: (ku<<8)|ten for JIS X 0208, 0x8000|byte for
 * halfwidth kana.  Returns the VDP tile index. */
static int jp_tile(uint16_t key, const uint8_t *glyph)
{
	int slot = (int)(((key * 257) ^ (key >> 4)) &
			 (JP_CACHE_SIZE - 1));
	int tries;
	for (tries = 0; tries < JP_CACHE_SIZE; tries++) {
		if (jp_cache_key[slot] == key)
			return JP_TILE_BASE + slot;
		if (jp_cache_key[slot] == 0) {
			jp_cache_key[slot] = key;
			jp_cache_count++;
			jp_upload_tile(JP_TILE_BASE + slot, glyph);
			return JP_TILE_BASE + slot;
		}
		slot = (slot + 1) & (JP_CACHE_SIZE - 1);
	}
	return '?' - 32;	/* cannot happen: <=760 live */
}

/* Shift_JIS pair -> tile.  Formula verified against
 * JIS ku/ten for every cp932 pair (gen_jpfont.py). */
static int sjis_tile(uint8_t s1, uint8_t s2)
{
	int ku, ten, i;
	const uint8_t *glyph;
	ku = (s1 <= 0x9F) ? (s1 - 0x81) * 2 + 1
			  : (s1 - 0xE0) * 2 + 63;
	if (s2 >= 0x9F) {
		ku++;
		ten = s2 - 0x9E;
	} else if (s2 <= 0x7E) {
		ten = s2 - 0x3F;
	} else {
		ten = s2 - 0x40;
	}
	if (ku < 1 || ku > JP_FONT_KU_MAX || ten < 1 || ten > 94)
		return '?' - 32;
	glyph = jp_font + ((ku - 1) * 94 + (ten - 1)) * 8;
	if (!(ku == 1 && ten == 1)) {	/* fullwidth space */
		for (i = 0; i < 8; i++)
			if (glyph[i])
				break;
		if (i == 8)
			return '?' - 32;	/* undefined slot */
	}
	return jp_tile((uint16_t)((ku << 8) | ten), glyph);
}

static int half_kana_tile(uint8_t b)
{
	return jp_tile((uint16_t)(0x8000 | b),
		       jp_font_half + (b - 0xA1) * 8);
}

static char *u32_dec(char *p, uint32_t v)
{
	char tmp[10];
	int n = 0;
	if (v == 0)
		tmp[n++] = '0';
	while (v) {
		tmp[n++] = (char)('0' + v % 10);
		v /= 10;
	}
	while (n)
		*p++ = tmp[--n];
	*p = 0;
	return p;
}

static char *str_cat(char *p, const char *s)
{
	while (*s)
		*p++ = *s++;
	*p = 0;
	return p;
}

/* ------------------------------------------------------------------ */
/* Saturn keyboard (port 2) + Alt+arrow mouse                         */
/* ------------------------------------------------------------------ */
#define SC_LEFT_ALT   0x11
#define SC_RIGHT_ALT  0x17
#define SC_ENTER      0x19
#define SC_KP_ENTER   0x5A
#define SC_LEFT       0x86
#define SC_UP         0x89
#define SC_DOWN       0x8A
#define SC_RIGHT      0x8D

static int mouse_x = 160, mouse_y = 160;
static int alt_down;
static int arrow_down;		/* bit0 L, bit1 R, bit2 U, bit3 D */
static int click_down;		/* Alt+Enter held */
static uint32_t click_count;	/* left: A + Alt+Enter */
static uint32_t mid_count;	/* middle: B */
static uint32_t right_count;	/* right: C */
static int click_x, click_y;
static char last_btn;		/* 'L' / 'M' / 'R' / 0 */
static int pad_dir;		/* bit0 L, bit1 R, bit2 U, bit3 D */
static int pad_btn;		/* bit0 A, bit1 B, bit2 C, bit3 Start */
static int pad_start_edge;
static int pad_btn_prev;
static int pad_btn_edge;
static int hold_frames;
static int kbd_ok;
static uint8_t last_scancode;
static int shift_down;
static int shift_l, shift_r;
static uint16_t keyq[32];	/* scancode | make<<8 */
static int keyq_head, keyq_tail;
static void keyq_push(int sc, int make)
{
	int next = (keyq_head + 1) & 31;
	if (next == keyq_tail)
		return;
	/* Capture Shift/Alt at event time: handle_key runs
	 * after kbd_poll drains up to 8 packets, so reading
	 * the live modifier state there loses Shift if it
	 * was released in the same frame (Shift+; -> ';'
	 * instead of ':'). */
	keyq[keyq_head] = (uint16_t)(sc | (make ? 0x100 : 0) |
		(shift_down ? 0x200 : 0) | (alt_down ? 0x400 : 0));
	keyq_head = next;
}
static int keyq_pop(void)
{
	int v;
	if (keyq_head == keyq_tail)
		return -1;
	v = keyq[keyq_tail];
	keyq_tail = (keyq_tail + 1) & 31;
	return v;
}

/* Sprite entry written straight to the VRAM sprite
 * table (fix2 used a DMA transfer before the first
 * draw_screen(); if that DMA stalls on real hardware
 * the screen stays at the dark backdrop with no text,
 * matching the reported black screen. Direct writes
 * during VBlank are the conservative path.)
 * One 1x1 sprite, link 0 ends the list. Colour shows
 * the held button: white none, red left, green
 * middle, blue right. */
static void cursor_update(void)
{
	int tile = CURSOR_TILE;

	if (pad_btn & 1)
		tile = CURSOR_CLICK_TILE;
	else if (pad_btn & 2)
		tile = CURSOR_MID_TILE;
	else if (pad_btn & 4)
		tile = CURSOR_RIGHT_TILE;
	else if (click_down)
		tile = CURSOR_CLICK_TILE;

	vdp_vram_addr(SPRITE_TABLE);
	VDP_DATA = (uint16_t)(mouse_y + 128);
	VDP_DATA = 0x0000;	/* 1x1 tile, link 0 = end */
	VDP_DATA = (uint16_t)(0x8000 | tile);
	VDP_DATA = (uint16_t)(mouse_x + 128);
}

/* ------------------------------------------------------------------ */
/* Controller port 1 as mouse: D-pad moves the cursor,                */
/* A = left button, B = middle button, C = right button.              */
/* Standard 3-button pad protocol (also the first two phases          */
/* of a 6-button pad): TH=1 -> ?1CBRLDU, TH=0 -> ?0SA00DU,            */
/* all active low. Polled once per frame, so a 6-button pad           */
/* never advances past phase 2 and its ID sequence times out.         */
/* ------------------------------------------------------------------ */
static void pad_init(void)
{
	IO_CTRL1 = 0x40;	/* TH is an output */
	IO_DATA1 = 0x40;	/* TH high */
}

static void pad_delay(void)
{
	volatile int i;
	for (i = 0; i < 40; i++)
		;
}

static void pad_poll(void)
{
	uint8_t hi, lo;
	int btn, edge;

	IO_DATA1 = 0x40;	/* TH=1: C B Right Left Down Up */
	pad_delay();
	hi = IO_DATA1;
	IO_DATA1 = 0x00;	/* TH=0: Start A 0 0 Down Up */
	pad_delay();
	lo = IO_DATA1;
	IO_DATA1 = 0x40;
	pad_delay();

	pad_dir = 0;
	if (!(hi & 0x04))
		pad_dir |= 1;	/* Left */
	if (!(hi & 0x08))
		pad_dir |= 2;	/* Right */
	if (!(hi & 0x01))
		pad_dir |= 4;	/* Up */
	if (!(hi & 0x02))
		pad_dir |= 8;	/* Down */

	btn = 0;
	if (!(lo & 0x10))
		btn |= 1;	/* A = left */
	if (!(hi & 0x10))
		btn |= 2;	/* B = middle */
	if (!(hi & 0x20))
		btn |= 4;	/* C = right */
	if (!(lo & 0x20))
		btn |= 8;	/* Start = GO */
	pad_btn = btn;

	edge = btn & ~pad_btn_prev;
	pad_btn_edge = edge;
	pad_btn_prev = btn;
	if (edge & 8)
		pad_start_edge = 1;
	if (edge & 1) {
		click_count++;
		last_btn = 'L';
		click_x = mouse_x;
		click_y = mouse_y;
	}
	if (edge & 2) {
		mid_count++;
		last_btn = 'M';
		click_x = mouse_x;
		click_y = mouse_y;
	}
	if (edge & 4) {
		right_count++;
		last_btn = 'R';
		click_x = mouse_x;
		click_y = mouse_y;
	}
}

static void kbd_init(void)
{
	IO_CTRL2 = 0x60;
	IO_DATA2 = 0x60;
}

/* Read one 12-nibble keyboard packet. Returns 1 on success.
 * Z80 is held in reset by boot.s, so no bus arbitration is
 * needed here (platform-megadrive pauses it per access). */
static int kbd_read_packet(uint8_t nib[12])
{
	int i, t;

	IO_DATA2 = 0x20;
	if ((IO_DATA2 & 0x0F) != 0x01) {	/* keyboard ID */
		IO_DATA2 = 0x60;
		return 0;
	}
	for (i = 0; i < 12; i += 2) {
		IO_DATA2 = 0x00;
		for (t = 0; t < 1000 && (IO_DATA2 & 0x10); t++)
			;
		if (t >= 1000)
			goto fail;
		nib[i] = IO_DATA2 & 0x0F;
		IO_DATA2 = 0x20;
		for (t = 0; t < 1000 && !(IO_DATA2 & 0x10); t++)
			;
		if (t >= 1000)
			goto fail;
		nib[i + 1] = IO_DATA2 & 0x0F;
	}
	IO_DATA2 = 0x60;
	return 1;
fail:
	IO_DATA2 = 0x60;
	return 0;
}

/* Drain pending key events and update Alt/arrow/click state.
 * Packet format (plutiedev, Saturn keyboard): nibbles
 * 0,1 = $3,$4 header; nibble 7 = Make|1|1|Break;
 * nibbles 8,9 = scancode.  Make=1: key pressed.
 * Break=1: key released.  Neither: idle packet,
 * nothing changed, and the scancode nibbles may
 * still hold the previous key -- treating that as
 * a Break (fix1-fix4) cleared Shift/Alt/arrow state
 * in the same frame it was set, which is why Shift
 * combinations never worked on hardware while plain
 * keys did.  An idle packet ends the drain: there
 * are no further queued events behind it. */
static void kbd_poll(void)
{
	int n;

	for (n = 0; n < 8; n++) {
		uint8_t nib[12];
		int make, brk, sc;

		if (!kbd_read_packet(nib)) {
			kbd_ok = 0;
			return;
		}
		kbd_ok = 1;
		if (nib[0] != 0x03 || nib[1] != 0x04)
			return;	/* not a keyboard packet */
		make = (nib[7] & 0x08) != 0;
		brk = (nib[7] & 0x01) != 0;
		if (!make && !brk)
			return;	/* idle: no event, keep state */
		sc = (nib[8] << 4) | nib[9];
		if (sc == 0)
			continue;
		last_scancode = (uint8_t)sc;
		if (sc == 0x12)
			shift_l = make;
		if (sc == 0x59)
			shift_r = make;
		shift_down = shift_l || shift_r;
		keyq_push(sc, make);
		switch (sc) {
		case 0x12:	/* left shift (handled above) */
		case 0x59:	/* right shift */
			break;
		case SC_LEFT_ALT:
		case SC_RIGHT_ALT:
			alt_down = make;
			break;
		case SC_LEFT:
			arrow_down = make ? arrow_down | 1
					  : arrow_down & ~1;
			break;
		case SC_RIGHT:
			arrow_down = make ? arrow_down | 2
					  : arrow_down & ~2;
			break;
		case SC_UP:
			arrow_down = make ? arrow_down | 4
					  : arrow_down & ~4;
			break;
		case SC_DOWN:
			arrow_down = make ? arrow_down | 8
					  : arrow_down & ~8;
			break;
		case SC_ENTER:
		case SC_KP_ENTER:
			if (make && alt_down && !click_down) {
				click_down = 1;
				click_count++;
				last_btn = 'L';
				click_x = mouse_x;
				click_y = mouse_y;
			} else if (!make) {
				click_down = 0;
			}
			break;
		default:
			break;
		}
	}
}

/* Move the cursor while Alt+arrow is held (once per frame). */
static void mouse_step(void)
{
	int step;
	int dir = pad_dir | (alt_down ? arrow_down : 0);

	if (!dir) {
		hold_frames = 0;
		return;
	}
	hold_frames++;
	step = (hold_frames < 45) ? 2 : (hold_frames < 120) ? 4 : 6;
	if (dir & 1)
		mouse_x -= step;
	if (dir & 2)
		mouse_x += step;
	if (dir & 4)
		mouse_y -= step;
	if (dir & 8)
		mouse_y += step;
	if (mouse_x < 0)
		mouse_x = 0;
	if (mouse_x > 312)
		mouse_x = 312;
	if (mouse_y < 0)
		mouse_y = 0;
	if (mouse_y > 216)
		mouse_y = 216;
}


/* Saturn scancode -> ASCII.  Base table was the US
 * layout (platform-megadrive keyboard.c / plutiedev),
 * but the Japanese Saturn keyboard is JIS: ':' is a
 * dedicated unshifted key (scancode 0x52, US apostrophe
 * position), ';' shifts to '+', '@' is 0x54, '[' 0x5B,
 * ']' 0x5D, ro-backslash 0x51, yen 0x6A, '^' 0x55 and
 * digit shifts are JIS (2=", 6=&, 7=', 8=(, 9=)).
 * fix3 maps JIS as primary while keeping every URL
 * character reachable: ':' = colon key or Shift+';',
 * '+' = Shift+'^' key, '=' = '^' key, '_' = Shift+'-'
 * or Shift+ro, '~' = Shift+hankaku or Shift+'0',
 * '@' unshifted, backslash = ro/yen key.  Only '^'
 * itself is dropped (percent-encode it in URLs). */
static const uint8_t keymap_plain[0x90] = {
	0,0,0,0,0,0,0,0,
	0,0,0,0,0,0,96,0,
	0,0,0,0,0,113,49,0,
	0,0,122,115,97,119,50,0,
	0,99,120,100,101,52,51,0,
	0,32,118,102,116,114,53,0,
	0,110,98,104,103,121,54,0,
	0,0,109,106,117,55,56,0,
	0,44,107,105,111,48,57,0,
	0,46,47,108,59,112,45,0,
	0,92,58,0,64,61,0,0,
	0,0,0,91,0,93,0,0,
	0,0,0,0,0,0,0,0,
	0,49,92,52,55,0,0,0,
	48,46,50,53,54,56,0,0,
	0,43,51,45,42,57,0,0,
	47,0,0,0,0,0,0,0,
	0,0,0,0,0,0,0,0,
};
static const uint8_t keymap_shift[0x90] = {
	0,0,0,0,0,0,0,0,
	0,0,0,0,0,0,126,0,
	0,0,0,0,0,81,33,0,
	0,0,90,83,65,87,34,0,
	0,67,88,68,69,36,35,0,
	0,32,86,70,84,82,37,0,
	0,78,66,72,71,89,38,0,
	0,0,77,74,85,39,40,0,
	0,60,75,73,79,126,41,0,
	0,62,63,76,58,80,95,0,
	0,95,42,0,96,43,0,0,
	0,0,0,123,0,125,0,0,
	0,0,0,0,0,0,0,0,
	0,49,124,52,55,0,0,0,
	48,46,50,53,54,56,0,0,
	0,43,51,45,42,57,0,0,
	47,0,0,0,0,0,0,0,
	0,0,0,0,0,0,0,0,
};

/* ------------------------------------------------------------------ */
/* Link transports: EverDrive X7 USB UART ($A130E3 data,             */
/* $A130E4 status) and IO Port EXT serial ($A1001B TxData,           */
/* $A1001D RxData, $A1001F S-Ctrl, 4800 bps 8N1).                    */
/* link_mode: 0=auto (probe both), 1=ED, 2=EXT (manual or locked).   */
/* ------------------------------------------------------------------ */
#define LINK_AUTO 0
#define LINK_ED 1
#define LINK_EXT 2
static int link_mode;		/* LINK_AUTO at boot */
static int link_locked;		/* auto-detect has chosen */
static int probe_mode = LINK_ED; /* next HELLO transport */
static uint32_t tx_total, tx_timeout, rx_total;
static uint16_t io_stat_latched, io_stat_or;
static uint8_t ext_stat_latched;
static uint32_t ext_err_total;
static uint8_t last_rx[16];
static int last_rx_pos;

static void note_rx(uint8_t c)
{
	rx_total++;
	last_rx[last_rx_pos & 15] = c;
	last_rx_pos++;
}

static void ext_init(void)
{
	IO_CTRL_EXT = 0x00;	/* all pins input, no ext IRQ */
	IO_DATA_EXT = 0x30;
	/* 4800 bps (bits7-6=00), SIN (bit5, TR pin9=Rx),
	 * SOUT (bit4, TL pin6=Tx), no Rx interrupt. */
	IO_SCTRL_EXT = 0x30;
	ext_stat_latched = IO_SCTRL_EXT;
}

static void ext_disable(void)
{
	IO_SCTRL_EXT = 0x00;	/* back to parallel mode */
}

static void ed_putc(uint8_t c)
{
	uint32_t t;
	for (t = 0; t < 3000; t++) {
		io_stat_latched = ED_IO_STAT;
		if (io_stat_latched & ED_WRREADY)
			break;
	}
	if (t >= 3000) {
		tx_timeout++;
		return;
	}
	ED_USB_DATA = c;
	tx_total++;
}

static void ext_putc(uint8_t c)
{
	uint32_t t;
	/* Must read S-Ctrl before writing TxData; wait
	 * until the transmit buffer is not full.  One
	 * byte at 4800 bps takes ~2.1 ms, so the timeout
	 * is far longer than the EverDrive one. */
	for (t = 0; t < 2000000; t++) {
		ext_stat_latched = IO_SCTRL_EXT;
		if (!(ext_stat_latched & EXT_TFUL))
			break;
	}
	if (t >= 2000000) {
		tx_timeout++;
		return;
	}
	IO_TX_EXT = c;
	tx_total++;
}

static void link_putc_mode(int mode, uint8_t c)
{
	if (mode == LINK_EXT)
		ext_putc(c);
	else
		ed_putc(c);
}

static void link_puts_mode(int mode, const char *str)
{
	if (mode == LINK_ED) {
		/* No EverDrive UART (e.g. BlastEm 0.6.2 web,
		 * where this <512KB ROM gets no SSF mapper and
		 * $A130E4 reads 0x0000): skip the whole probe
		 * instead of timing out per byte, which blocked
		 * the main loop for seconds and starved EXT.
		 * Real X7 reads 0x4003, BlastEm 1.0 0x0002;
		 * both have WRREADY set. */
		io_stat_latched = ED_IO_STAT;
		if (!(io_stat_latched & ED_WRREADY))
			return;
	}
	while (*str)
		link_putc_mode(mode, (uint8_t)*str++);
}

/* Send on the locked/manual transport.  In auto mode
 * before lock there is no single transport, so only
 * HELLO probes (link_puts_mode) may be sent; callers
 * that need the link check link_ready() first. */
static int link_active_mode(void)
{
	if (link_mode != LINK_AUTO)
		return link_mode;
	return link_locked ? probe_mode : LINK_AUTO;
}

static void link_putc(uint8_t c)
{
	int m = link_active_mode();
	if (m != LINK_AUTO)
		link_putc_mode(m, c);
}

static void link_puts(const char *str)
{
	while (*str)
		link_putc((uint8_t)*str++);
}

static int ed_getc_poll(void)
{
	io_stat_latched = ED_IO_STAT;
	io_stat_or |= io_stat_latched;
	if (!(io_stat_latched & ED_RDREADY))
		return -1;
	{
		uint8_t c = ED_USB_DATA;
		note_rx(c);
		return c;
	}
}

static int ext_getc_poll(void)
{
	/* Must read S-Ctrl before RxData.  Bits 2-1 =
	 * 01 means a byte is ready; bit2 = Rx error
	 * (overrun/framing): discard that byte.  The
	 * EXT UART has a single-byte Rx buffer, so the
	 * main loop drains it before anything else. */
	ext_stat_latched = IO_SCTRL_EXT;
	if (ext_stat_latched & EXT_RERR) {
		(void)IO_RX_EXT;
		ext_err_total++;
		return -1;
	}
	if (!(ext_stat_latched & EXT_RRDY))
		return -1;
	{
		uint8_t c = IO_RX_EXT;
		note_rx(c);
		return c;
	}
}

static uint16_t crc16(const uint8_t *p, int n)
{
	uint16_t crc = 0xFFFF;
	int i, b;
	for (i = 0; i < n; i++) {
		crc ^= (uint16_t)p[i] << 8;
		for (b = 0; b < 8; b++)
			crc = (crc & 0x8000) ? (uint16_t)((crc << 1) ^ 0x1021)
					     : (uint16_t)(crc << 1);
	}
	return crc;
}

/* ------------------------------------------------------------------ */
/* Browser state                                                      */
/* ------------------------------------------------------------------ */
#define PAGE_MAX 32768
#define URL_MAX 160
#define TEXT_COLS 38
#define TEXT_ROWS 20

static uint8_t page[PAGE_MAX];
static int page_len;		/* bytes stored */
static int page_trunc;
static char url[URL_MAX] = "about:home";
static int url_len = 10;
static char status_line[48] = "STARTING";
static int link_ok;
static int bridge_ver;
static int scroll_line;
static int total_lines;
static int dirty = 1;
static int status_dirty;
static uint32_t page_gen;
static uint32_t frames;
static int in_vblank;

enum fetch_state { FS_IDLE, FS_WAIT_HDR, FS_WAIT_LINE, FS_CHUNK };
static enum fetch_state fstate;
static char line_buf[160];
static int line_len;
static int hdr_status;
static uint32_t hdr_len;
static int chunk_seq, chunk_len, chunk_got;
static uint16_t chunk_crc;
static uint8_t chunk_buf[512];
static int retry_count;
static uint32_t last_rx_frame;
static uint32_t hello_frame;

static void set_status(const char *s)
{
	int i = 0;
	while (s[i] && i < 47) {
		status_line[i] = s[i];
		i++;
	}
	status_line[i] = 0;
	status_dirty = 1;
}

static void poll_vblank(void)
{
	int vb = (VDP_CTRL & 0x0008) != 0;
	if (vb && !in_vblank)
		frames++;
	in_vblank = vb;
}

/* --- Layout + image rendering (stage2) ---
 * Bridge V7 pre-wraps lines to 38 cells and sends
 * structured markers (see bridge docstring):
 *   0x01 attr ('0'/'H'/'B'), 0x02 url 0x03 text 0x04
 *   clickable link, 0x05 w h palette tiles 0x06 alt
 *   image block occupying h lines.
 * Palettes: 0 text/cursor, 1 image (joint palette
 * uploaded per render), 2 heading/bold, 3 link.
 * Image tiles live at 1152..1535 (VRAM 0x9000..
 * 0xBFFF, below plane A), allocated per render for
 * visible image rows only.  Visible link rectangles
 * are recorded for mouse clicks. */
#define IMG_TILE_BASE 1152
#define IMG_TILE_MAX 1536
static int img_tile_next = IMG_TILE_BASE;
static int img_palette_done;
static int img_cache_reset_pending;
#define IMG_ROW_CACHE 64
struct img_row_entry { uint32_t key; uint16_t base; uint8_t w; };
static struct img_row_entry img_row_cache[IMG_ROW_CACHE];
static int prev_visible_rows;

static void img_cache_clear(void)
{
	int i;
	for (i = 0; i < IMG_ROW_CACHE; i++)
		img_row_cache[i].key = 0;
	img_tile_next = IMG_TILE_BASE;
	img_palette_done = 0;
	img_cache_reset_pending = 0;
}

struct link_rect {
	uint8_t row, col, len, url_len;
	uint16_t url_off;
};
static struct link_rect link_rects[64];
static int link_rect_count;

static void record_link(int screen_row, int col, int len,
			int url_off, int url_len)
{
	struct link_rect *r;
	if (len <= 0 || link_rect_count >= 64)
		return;
	r = &link_rects[link_rect_count++];
	r->row = (uint8_t)screen_row;
	r->col = (uint8_t)col;
	r->len = (uint8_t)len;
	r->url_off = (uint16_t)url_off;
	r->url_len = (uint8_t)(url_len > 200 ? 200 : url_len);
}

static void upload_img_palette(const uint8_t *pal)
{
	int i;
	*(volatile uint32_t *)&VDP_CTRL = 0xC0200000;
	for (i = 0; i < 16; i++)
		VDP_DATA = (uint16_t)((pal[i * 2] << 8) | pal[i * 2 + 1]);
	img_palette_done = 1;
}

static int render_page(int draw)
{
	int i = 0, col = 0, line = 0;
	uint16_t rowtiles[TEXT_COLS];
	uint16_t attr_pal = 0;
	int link_off = -1, link_len = 0, link_start = -1;

	if (draw) {
		/* Caches persist across renders (fix2
		 * flicker fix): only reset when nearly
		 * full / wrapped, so a scroll redraw
		 * uploads just the newly visible glyphs
		 * and image rows. */
		if (jp_cache_count > 850)
			jp_cache_reset();
		if (img_cache_reset_pending)
			img_cache_clear();
		link_rect_count = 0;
	}

#define LINE_VISIBLE() (draw && line >= scroll_line && \
			line < scroll_line + TEXT_ROWS)
#define EMIT_LINE() do { \
		if (LINE_VISIBLE()) { \
			int _k; \
			vdp_vram_addr(PLANE_A + \
				((4 + (line - scroll_line)) * \
				 PLANE_W + 1) * 2); \
			for (_k = 0; _k < TEXT_COLS; _k++) \
				VDP_DATA = _k < col ? rowtiles[_k] : 0; \
			if (link_off >= 0 && link_start >= 0 && \
			    col > link_start) \
				record_link(4 + (line - scroll_line), \
					1 + link_start, \
					col - link_start, \
					link_off, link_len); \
		} \
		line++; col = 0; \
		link_start = link_off >= 0 ? 0 : -1; \
	} while (0)
#define EMIT_TILE(t) do { \
		if (col >= TEXT_COLS) EMIT_LINE(); \
		rowtiles[col++] = (uint16_t)((t) | attr_pal | \
			(link_off >= 0 ? 0x6000 : 0)); \
	} while (0)

	while (i < page_len) {
		uint8_t c = page[i];
		if (c == 0x01 && i + 1 < page_len) {
			uint8_t a = page[i + 1];
			attr_pal = (a == 'H' || a == 'B') ? 0x4000 : 0;
			i += 2;
			continue;
		}
		if (c == 0x02) {
			int j = i + 1;
			while (j < page_len && page[j] != 0x03 &&
			       page[j] != '\n')
				j++;
			if (j < page_len && page[j] == 0x03) {
				link_off = i + 1;
				link_len = j - (i + 1);
				link_start = col;
				i = j + 1;
			} else
				i = j;
			continue;
		}
		if (c == 0x04) {
			if (LINE_VISIBLE() && link_off >= 0 &&
			    link_start >= 0 && col > link_start)
				record_link(4 + (line - scroll_line),
					    1 + link_start,
					    col - link_start,
					    link_off, link_len);
			link_off = -1;
			link_start = -1;
			i++;
			continue;
		}
		if (c == 0x05) {
			int w, h, r, total, data_off;
			if (col > 0)
				EMIT_LINE();
			if (i + 2 >= page_len)
				break;
			w = page[i + 1];
			h = page[i + 2];
			total = 3 + 32 + w * h * 32;
			if (w == 0 || w > 36 || h == 0 || h > 20 ||
			    i + total > page_len)
				break;	/* partial record: receiving */
			data_off = i + 3 + 32;
			for (r = 0; r < h; r++) {
				if (LINE_VISIBLE()) {
					int srow = 4 + (line - scroll_line);
					int scol = 1 + (TEXT_COLS - w) / 2;
					int tx, b, base = -1;
					uint32_t key = ((page_gen & 0xFF) << 24) |
						((uint32_t)i << 5) |
						(uint32_t)r;
					struct img_row_entry *e =
						&img_row_cache[(key * 2654435761u) >>
							       26 & (IMG_ROW_CACHE - 1)];
					if (!img_palette_done)
						upload_img_palette(
							page + i + 3);
					if (e->key == key && e->w == w)
						base = e->base;
					else if (img_tile_next + w <=
						 IMG_TILE_MAX) {
						base = img_tile_next;
						for (tx = 0; tx < w; tx++) {
							const uint8_t *td =
								page + data_off +
								(r * w + tx) * 32;
							vdp_vram_addr(
								(uint32_t)img_tile_next * 32);
							for (b = 0; b < 32; b += 2)
								VDP_DATA =
									(uint16_t)((td[b] << 8) | td[b + 1]);
							img_tile_next++;
						}
						e->key = key;
						e->base = (uint16_t)base;
						e->w = (uint8_t)w;
					} else
						img_cache_reset_pending = 1;
					if (base >= 0) {
						/* one pass, no
						 * pre-blanking */
						vdp_vram_addr(PLANE_A +
							(srow * PLANE_W + 1) * 2);
						for (tx = 0; tx < TEXT_COLS; tx++)
							VDP_DATA = (tx >= scol - 1 &&
							    tx < scol - 1 + w) ?
							    (uint16_t)(0x2000 |
								(base + tx - (scol - 1))) : 0;
					} else {
						put_field(srow, 1, "", TEXT_COLS);
						put_at(srow, scol, "[IMG]");
					}
					if (link_off >= 0)
						record_link(srow, scol, w,
							    link_off,
							    link_len);
				}
				line++;
			}
			col = 0;
			link_start = link_off >= 0 ? 0 : -1;
			i += total;
			if (i < page_len && page[i] == 0x06) {
				i++;
				while (i < page_len && page[i] != '\n')
					i++;
				if (i < page_len)
					i++;	/* alt line end */
			}
			continue;
		}
		i++;
		if (c == '\n') {
			EMIT_LINE();
			continue;
		}
		if (c == '\r' || c < 32)
			continue;
		if (c >= 0xA1 && c <= 0xDF) {
			if (col >= TEXT_COLS) EMIT_LINE();
			rowtiles[col++] = (uint16_t)(
				(LINE_VISIBLE() ? half_kana_tile(c) : 0) |
				attr_pal | (link_off >= 0 ? 0x6000 : 0));
			continue;
		}
		if (((c >= 0x81 && c <= 0x9F) ||
		     (c >= 0xE0 && c <= 0xFC)) && i < page_len) {
			uint8_t s2 = page[i];
			if ((s2 >= 0x40 && s2 <= 0x7E) ||
			    (s2 >= 0x80 && s2 <= 0xFC)) {
				i++;
				if (col >= TEXT_COLS) EMIT_LINE();
				rowtiles[col++] = (uint16_t)(
					(LINE_VISIBLE() ?
					 sjis_tile(c, s2) : 0) |
					attr_pal |
					(link_off >= 0 ? 0x6000 : 0));
				continue;
			}
		}
		if (c >= 0x80) {
			if ((c & 0xC0) != 0x80)
				EMIT_TILE('?' - 32);
			continue;
		}
		EMIT_TILE(c - 32);
	}
	if (col > 0)
		EMIT_LINE();
	if (draw) {
		int r, vis = line - scroll_line;
		if (vis > TEXT_ROWS)
			vis = TEXT_ROWS;
		if (vis < 0)
			vis = 0;
		for (r = vis; r < prev_visible_rows; r++)
			put_field(4 + r, 1, "", TEXT_COLS);
		prev_visible_rows = vis;
	}
	return line;
#undef EMIT_TILE
#undef EMIT_LINE
#undef LINE_VISIBLE
}


static void draw_screen(int full)
{
	char buf[56];
	char *p;


	put_at(0, 1, "MD BROWSER STAGE2 FIX6");
	{
		char lbuf[16]; char *lp = str_cat(lbuf, "LINK:");
		int m = link_active_mode();
		if (m == LINK_ED) lp = str_cat(lp, "ED");
		else if (m == LINK_EXT) lp = str_cat(lp, "EXT");
		else lp = str_cat(lp, "--");
		if (bridge_ver > 0) { *lp++ = ' '; *lp++ = 'V'; lp = u32_dec(lp, (uint32_t)bridge_ver); if (bridge_ver < 7) lp = str_cat(lp, " OLD!"); }
		*lp = 0;
		put_field(0, 24, lbuf, 13);
	}

	/* URL, tail-visible */
	{
		int start = url_len > 34 ? url_len - 34 : 0;
		put_at(1, 1, "URL:");
		put_field(1, 5, url + start, 34);
	}
	put_field(2, 1, status_line, 31);
	put_at(2, 33, "[GO]");
	put_field(3, 1, "--------------------------------------",
		  TEXT_COLS);

	if (full)
		total_lines = render_page(1);

	p = str_cat(buf, "LINE ");
	p = u32_dec(p, (uint32_t)(scroll_line + 1));
	*p++ = '/';
	*p = 0;
	p = u32_dec(p, (uint32_t)(total_lines > 0 ? total_lines : 1));
	p = str_cat(p, " A=LINK B=BACK ENTER=GO ESC=CLR");
	put_field(24, 1, buf, TEXT_COLS);

	p = str_cat(buf, "X:");
	p = u32_dec(p, (uint32_t)mouse_x);
	p = str_cat(p, " Y:");
	p = u32_dec(p, (uint32_t)mouse_y);
	p = str_cat(p, " L:");
	p = u32_dec(p, click_count);
	p = str_cat(p, " M:");
	p = u32_dec(p, mid_count);
	p = str_cat(p, " R:");
	p = u32_dec(p, right_count);
	p = str_cat(p, " SC:");
	{
		static const char hex[] = "0123456789ABCDEF";
		*p++ = hex[last_scancode >> 4];
		*p++ = hex[last_scancode & 15];
		*p = 0;
	}
	p = str_cat(p, shift_down ? " SH:1" : " SH:0");
	put_field(25, 1, buf, TEXT_COLS);

	p = str_cat(buf, "RX:");
	p = u32_dec(p, rx_total);
	p = str_cat(p, " TX:");
	p = u32_dec(p, tx_total);
	p = str_cat(p, " ED:");
	{
		static const char hex[] = "0123456789ABCDEF";
		uint16_t st = io_stat_or;
		*p++ = hex[(st >> 12) & 15]; *p++ = hex[(st >> 8) & 15];
		*p++ = hex[(st >> 4) & 15]; *p++ = hex[st & 15];
		*p = 0;
	}
	p = str_cat(p, " EXT:");
	{
		static const char hex[] = "0123456789ABCDEF";
		*p++ = hex[ext_stat_latched >> 4];
		*p++ = hex[ext_stat_latched & 15];
		*p = 0;
	}
	p = str_cat(p, " E:");
	u32_dec(p, ext_err_total);
	put_field(26, 1, buf, TEXT_COLS);
	dirty = 0;
	status_dirty = 0;
}

/* --- fetch protocol (bridge v3) --- */
static int starts_with(const char *s, const char *pre)
{
	while (*pre) {
		if (*s++ != *pre++)
			return 0;
	}
	return 1;
}

static int parse_int(const char **pp)
{
	int v = 0, any = 0;
	const char *p = *pp;
	while (*p == ' ')
		p++;
	while (*p >= '0' && *p <= '9') {
		v = v * 10 + (*p++ - '0');
		any = 1;
	}
	*pp = p;
	return any ? v : -1;
}

static int parse_hex4(const char *p)
{
	int v = 0, i;
	for (i = 0; i < 4; i++) {
		char c = p[i];
		v <<= 4;
		if (c >= '0' && c <= '9') v |= c - '0';
		else if (c >= 'A' && c <= 'F') v |= c - 'A' + 10;
		else if (c >= 'a' && c <= 'f') v |= c - 'a' + 10;
		else return -1;
	}
	return v;
}

/* Verify trailing " *XXXX" CRC16 of the part before it. */
static int line_crc_ok(char *line)
{
	int n = 0, crc;
	while (line[n])
		n++;
	if (n < 7 || line[n - 6] != ' ' || line[n - 5] != '*')
		return 0;
	crc = parse_hex4(line + n - 4);
	if (crc < 0)
		return 0;
	return crc16((const uint8_t *)line, n - 6) == (uint16_t)crc;
}


/* about:home, like FudeBrowZer fb.bin (about: pages are
 * local, no server needed).  Plain text: bridge converts
 * HTML to text (WILD role), MD displays lines. */
static const char about_home[] =
	"\x01H" "MD BROWSER - about:home\n"
	"\x01" "0"
	"\x93\xFA\x96\x7B\x8C\xEA\x95\x5C\x8E\xA6"
	"\x83\x65\x83\x58\x83\x67"
	"  layout + image (stage2)\n"
	"\n"
	"This page is local; image below\n"
	"is embedded in the ROM.\n"
	"\n";
static const char about_home2[] =
	"\n"
	"1. On Windows run bridge V12:\n"
	"   EverDrive X7 USB:\n"
	"     python md_pico_bridge.py --port COM9\n"
	"   IO Port EXT serial cable (4800):\n"
	"     python md_pico_bridge.py --port COMx\n"
	"       --ext --no-images\n"
	"\n"
	"2. LINK:ED V12 / LINK:EXT V12 at top\n"
	"   means that transport answered.\n"
	"   Auto-detect probes both; keyboard\n"
	"   F1=auto F2=EverDrive F3=EXT.\n"
	"   EXT is 4800bps: pages are slow,\n"
	"   images off recommended.\n"
	"\n"
	"3. Type a URL, or click a link:\n"
	"   "
	"\x02" "https://mai.co.jp/" "\x03"
	"mai.co.jp (click me)"
	"\x04" "\n"
	"   "
	"\x02" "https://example.com/" "\x03"
	"example.com"
	"\x04" "\n"
	"\n"
	"Mouse: CONTROL 1 D-pad, A=left\n"
	"(follow link), B=middle (back),\n"
	"C=right. Alt+arrows/Alt+Enter\n"
	"also work. Scroll: Up/Down,\n"
	"PgUp/PgDn, click page top/bottom.\n"
	"Keyboard is JIS: colon key is ':',\n"
	"Shift combinations work (fix5).\n";

static int url_is_about(void)
{
	return url_len >= 6 && url[0]=='a' && url[1]=='b' &&
	       url[2]=='o' && url[3]=='u' && url[4]=='t' &&
	       url[5]==':';
}

static void show_about(void)
{
	int i = 0;
	page_gen++;
	img_cache_clear();
	page_len = 0;
	page_trunc = 0;
	scroll_line = 0;
	while (about_home[i] && page_len < PAGE_MAX)
		page[page_len++] = (uint8_t)about_home[i++];
	for (i = 0; i < (int)sizeof(about_img) &&
	     page_len < PAGE_MAX; i++)
		page[page_len++] = about_img[i];
	{
		const char *alt = "about image (embedded)\n";
		while (*alt && page_len < PAGE_MAX)
			page[page_len++] = (uint8_t)*alt++;
	}
	i = 0;
	while (about_home2[i] && page_len < PAGE_MAX)
		page[page_len++] = (uint8_t)about_home2[i++];
	set_status("about:home (LOCAL PAGE)");
	dirty = 1;
}

static int fetch_tries;

static void start_fetch(void)
{
	if (fstate != FS_IDLE)
		return;
	if (url_is_about()) {
		show_about();
		return;
	}
	if (link_active_mode() == LINK_AUTO) {
		set_status("NO LINK YET: WAIT LINK:ED/EXT");
		return;
	}
	if (bridge_ver > 0 && bridge_ver < 7) {
		set_status("OLD BRIDGE! UPDATE TO V12");
		return;
	}
	page_gen++;
	img_cache_clear();
	page_len = 0;
	page_trunc = 0;
	scroll_line = 0;
	retry_count = 0;
	line_len = 0;
	link_puts("GET ");
	link_puts(url);
	link_putc('\n');
	fstate = FS_WAIT_HDR;
	last_rx_frame = frames;
	set_status("FETCHING... WAIT HDR (BRIDGE V12?)");
}

static void fetch_done(const char *msg)
{
	fstate = FS_IDLE;
	set_status(msg);
	dirty = 1;
}

static void handle_line(char *line, int src_mode)
{
	const char *p;
	if (starts_with(line, "HELLO BRIDGE")) {
		/* Lock onto the transport that answered. */
		if (link_mode == LINK_AUTO && !link_locked) {
			link_locked = 1;
			probe_mode = src_mode;
			if (src_mode == LINK_ED)
				ext_disable();
			status_dirty = 1;
		}
		const char *v = line + 12;
		int ver = 0;
		while (*v && *v != 'V') v++;
		if (*v == 'V') { v++; while (*v >= '0' && *v <= '9') ver = ver * 10 + (*v++ - '0'); }
		if (ver > 0 && ver != bridge_ver) {
			bridge_ver = ver;
			status_dirty = 1;
			if (ver < 7) {
				link_ok = 0;
				if (fstate == FS_IDLE)
					set_status("OLD BRIDGE! UPDATE TO V12");
			} else {
				link_ok = 1;
				if (fstate == FS_IDLE)
					set_status("LINK OK. ENTER OR START = GO");
			}
		}
		return;
	}
	if (fstate == FS_WAIT_HDR && starts_with(line, "HDR ")) {
		if (!line_crc_ok(line)) {
			link_puts("RETRY\n");
			set_status("HDR CRC BAD, RETRY");
			return;
		}
		p = line + 4;
		hdr_status = parse_int(&p);
		hdr_len = (uint32_t)parse_int(&p);
		{
			char buf[48];
			char *q = str_cat(buf, "HDR ");
			q = u32_dec(q, (uint32_t)hdr_status);
			q = str_cat(q, " LEN ");
			u32_dec(q, hdr_len);
			set_status(buf);
		}
		fetch_tries = 0;
		link_puts("ACK HDR\n");
		fstate = FS_WAIT_LINE;
		return;
	}
	if (fstate == FS_WAIT_LINE && starts_with(line, "CHUNK ")) {
		if (!line_crc_ok(line)) {
			link_puts("NAK ");
			link_putc((char)('0' + (chunk_seq % 10)));
			link_putc('\n');
			return;
		}
		p = line + 6;
		chunk_seq = parse_int(&p);
		chunk_len = parse_int(&p);
		/* crc field follows */
		while (*p == ' ')
			p++;
		chunk_crc = (uint16_t)parse_hex4(p);
		if (chunk_len < 0 || chunk_len > (int)sizeof(chunk_buf)) {
			fetch_done("BAD CHUNK LEN");
			return;
		}
		chunk_got = 0;
		fstate = FS_CHUNK;
		return;
	}
	if (fstate == FS_WAIT_LINE && starts_with(line, "END")) {
		char buf[48];
		char *q = str_cat(buf, "DONE ");
		q = u32_dec(q, (uint32_t)page_len);
		q = str_cat(q, "B");
		if (page_trunc)
			q = str_cat(q, " TRUNC");
		q = str_cat(q, " RETRY ");
		u32_dec(q, (uint32_t)retry_count);
		fetch_done(buf);
		return;
	}
}

static void chunk_complete(void)
{
	int i;
	if (crc16(chunk_buf, chunk_len) != chunk_crc) {
		retry_count++;
		link_puts("NAK ");
		{
			char buf[12];
			u32_dec(buf, (uint32_t)chunk_seq);
			link_puts(buf);
		}
		link_putc('\n');
		fstate = FS_WAIT_LINE;
		set_status("CHUNK CRC BAD, NAK");
		return;
	}
	/* unescape + store */
	for (i = 0; i < chunk_len; i++) {
		uint8_t c = chunk_buf[i];
		if (c == 0x1B && i + 1 < chunk_len) {
			uint8_t code = chunk_buf[++i];
			if (code == 0x41) c = '+';
			else if (code == 0x42) c = 0x1B;
			else if (code >= 0x50 && code <= 0x53)
				c = (uint8_t)(code - 0x50);
			else c = code;
		}
		if (page_len < PAGE_MAX)
			page[page_len++] = c;
		else
			page_trunc = 1;
	}
	link_puts("ACK ");
	{
		char buf[12];
		u32_dec(buf, (uint32_t)chunk_seq);
		link_puts(buf);
	}
	link_putc('\n');
	fstate = FS_WAIT_LINE;
	{
		char buf[48];
		char *q = str_cat(buf, "RECV ");
		q = u32_dec(q, (uint32_t)page_len);
		*q++ = '/';
		*q = 0;
		u32_dec(q, hdr_len);
		set_status(buf);
	}
}

static void rx_byte(uint8_t c, int src_mode)
{
	last_rx_frame = frames;
	if (fstate == FS_CHUNK) {
		if (chunk_got < chunk_len)
			chunk_buf[chunk_got++] = c;
		if (chunk_got >= chunk_len)
			chunk_complete();
		return;
	}
	if (c == '\n' || c == '\r') {
		if (line_len > 0) {
			line_buf[line_len] = 0;
			handle_line(line_buf, src_mode);
			line_len = 0;
		}
		return;
	}
	if (c >= 32 && c < 127 && line_len < (int)sizeof(line_buf) - 1)
		line_buf[line_len++] = (char)c;
}

/* --- input --- */
static void scroll_by(int d)
{
	int old = scroll_line;
	scroll_line += d;
	if (scroll_line < 0)
		scroll_line = 0;
	if (total_lines > 0 && scroll_line > total_lines - 1)
		scroll_line = total_lines - 1;
	if (scroll_line != old)
		dirty = 1;
}


/* --- history + link clicks (stage2) --- */
static char history[8][URL_MAX];
static int history_len;

static void push_history(const char *u)
{
	int i;
	if (history_len > 0) {
		const char *top = history[history_len - 1];
		i = 0;
		while (top[i] && top[i] == u[i])
			i++;
		if (top[i] == 0 && u[i] == 0)
			return;	/* same URL */
	}
	if (history_len == 8) {
		int k;
		for (k = 1; k < 8; k++) {
			i = 0;
			while (history[k][i]) {
				history[k - 1][i] = history[k][i];
				i++;
			}
			history[k - 1][i] = 0;
		}
		history_len = 7;
	}
	i = 0;
	while (u[i] && i < URL_MAX - 1) {
		history[history_len][i] = u[i];
		i++;
	}
	history[history_len][i] = 0;
	history_len++;
}

static void go_back(void)
{
	int i;
	if (history_len == 0 || fstate != FS_IDLE) {
		set_status("NO HISTORY");
		return;
	}
	history_len--;
	url_len = 0;
	for (i = 0; history[history_len][i]; i++)
		url[url_len++] = history[history_len][i];
	url[url_len] = 0;
	status_dirty = 1;
	start_fetch();
}

static int try_click_link(void)
{
	int i, k;
	for (i = 0; i < link_rect_count; i++) {
		struct link_rect *r = &link_rects[i];
		if (mouse_x >= r->col * 8 &&
		    mouse_x < (r->col + r->len) * 8 &&
		    mouse_y >= r->row * 8 &&
		    mouse_y < (r->row + 1) * 8) {
			push_history(url);
			url_len = 0;
			for (k = 0; k < r->url_len &&
			     url_len < URL_MAX - 1; k++)
				url[url_len++] =
					(char)page[r->url_off + k];
			url[url_len] = 0;
			status_dirty = 1;
			start_fetch();
			return 1;
		}
	}
	return 0;
}

static void handle_click(void)
{
	if (try_click_link())
		return;
	if (mouse_y < 32 && mouse_x > 248)
		start_fetch();
	else if (mouse_y >= 32 && mouse_y < 96)
		scroll_by(-TEXT_ROWS);
	else if (mouse_y >= 160)
		scroll_by(TEXT_ROWS);
}

static void handle_key(int ev)
{
	int sc = ev & 0xFF, make = ev & 0x100;
	int ev_shift = ev & 0x200, ev_alt = ev & 0x400;
	uint8_t ch;
	if (!make)
		return;
	if (sc == 0x05 || sc == 0x06 || sc == 0x04) {
		/* F1=auto, F2=EverDrive, F3=EXT */
		link_mode = (sc == 0x05) ? LINK_AUTO :
			    (sc == 0x06) ? LINK_ED : LINK_EXT;
		link_locked = 0;
		bridge_ver = 0;
		link_ok = 0;
		line_len = 0;
		if (link_mode == LINK_ED)
			ext_disable();
		else
			ext_init();
		hello_frame = 0;
		set_status(link_mode == LINK_AUTO ?
			   "LINK AUTO: PROBING ED/EXT" :
			   link_mode == LINK_ED ?
			   "LINK ED ONLY (F1=AUTO)" :
			   "LINK EXT ONLY (F1=AUTO)");
		return;
	}
	if (sc == SC_LEFT && ev_alt) { go_back(); return; }
	if (sc == SC_UP && !ev_alt) { scroll_by(-1); return; }
	if (sc == SC_DOWN && !ev_alt) { scroll_by(1); return; }
	if (sc == 0x8B) { scroll_by(-TEXT_ROWS); return; }	/* PgUp */
	if (sc == 0x8C) { scroll_by(TEXT_ROWS); return; }	/* PgDn */
	if (sc == SC_ENTER || sc == SC_KP_ENTER) {
		if (!ev_alt)
			start_fetch();
		return;
	}
	if (sc == 0x66) {	/* backspace */
		if (url_len > 0) {
			url[--url_len] = 0;
			status_dirty = 1;
		}
		return;
	}
	if (sc == 0x76) {	/* ESC: clear to https:// */
		const char *pre = "https://";
		url_len = 0;
		while (*pre)
			url[url_len++] = *pre++;
		url[url_len] = 0;
		status_dirty = 1;
		return;
	}
	if (sc >= 0x90)
		return;
	ch = ev_shift ? keymap_shift[sc] : keymap_plain[sc];
	if (ch >= 32 && ch < 127 && url_is_about()) {
		const char *pre = "https://";
		url_len = 0;
		while (*pre)
			url[url_len++] = *pre++;
		url[url_len] = 0;
	}
	if (ch >= 32 && ch < 127 && url_len < URL_MAX - 1) {
		url[url_len++] = (char)ch;
		url[url_len] = 0;
		status_dirty = 1;
	}
}

/* Drain whichever transports are active: both while
 * auto-probing, only the locked/manual one after. */
static void drain_rx(void)
{
	int c, m = link_active_mode();
	if (m == LINK_AUTO || m == LINK_ED)
		while ((c = ed_getc_poll()) >= 0)
			rx_byte((uint8_t)c, LINK_ED);
	if (m == LINK_AUTO || m == LINK_EXT)
		while ((c = ext_getc_poll()) >= 0)
			rx_byte((uint8_t)c, LINK_EXT);
}

/* Wait for VBlank before VRAM writes, draining RX
 * meanwhile so a fetch never starves.  poll_vblank
 * bookkeeping is kept in sync (frames may advance;
 * the main loop then re-polls input next pass). */
static void wait_vblank_drain(void)
{
	if (VDP_CTRL & 0x0008)
		return;
	while (!(VDP_CTRL & 0x0008))
		drain_rx();
	if (!in_vblank)
		frames++;
	in_vblank = 1;
}

int main(void)
{
	uint32_t last_draw = 0xFFFFFFFF;
	int prev_mx = -1, prev_my = -1;
	int prev_click = 0;
	int prev_alt_click = 0;

	vdp_init();
	show_about();
	pad_init();
	kbd_init();
	ext_init();	/* before first draw: footer shows EXT:30 */
	set_status("HELLO... (BRIDGE V12?)");
	draw_screen(1);
	cursor_update();
	/* EXT first: on the web build the in-page bridge
	 * is on EXT, and an ED probe there must not delay
	 * it.  On real hardware both are probed anyway. */
	link_puts_mode(LINK_EXT,
		       "HELLO MD-BROWSER-STAGE2-FIX6 EXT\n");
	probe_mode = LINK_ED;
	hello_frame = frames;

	for (;;) {
		int ev;

		poll_vblank();

		/* Drain RX first: during fetch this is the
		 * only work that must not starve (the EXT
		 * UART holds a single Rx byte). */
		drain_rx();

		if (!link_ok && frames - hello_frame >= 60) {
			hello_frame = frames;
			line_len = 0;
			if (link_mode != LINK_AUTO) {
				link_puts_mode(link_mode,
				  link_mode == LINK_EXT ?
				  "HELLO MD-BROWSER-STAGE2-FIX6 EXT\n" :
				  "HELLO MD-BROWSER-STAGE2-FIX6 ED\n");
			} else if (!link_locked) {
				/* Alternate ED / EXT probes. */
				link_puts_mode(probe_mode,
				  probe_mode == LINK_EXT ?
				  "HELLO MD-BROWSER-STAGE2-FIX6 EXT\n" :
				  "HELLO MD-BROWSER-STAGE2-FIX6 ED\n");
				probe_mode = (probe_mode == LINK_ED) ?
					     LINK_EXT : LINK_ED;
			}
		}
		/* Fetch timeouts */
		if (fstate == FS_WAIT_HDR &&
		    frames - last_rx_frame > 60 * 6) {
			fstate = FS_IDLE;
			if (++fetch_tries < 3) {
				set_status("NO HDR. RETRY GET...");
				start_fetch();
			} else {
				fetch_tries = 0;
				fetch_done("NO HDR: RUN BRIDGE V12");
			}
		}
		if ((fstate == FS_WAIT_LINE || fstate == FS_CHUNK) &&
		    frames - last_rx_frame > 60 * 5) {
			retry_count++;
			if (retry_count > 8) {
				fetch_done("RX TIMEOUT, GAVE UP");
			} else {
				link_puts("NAK ");
				{
					char buf[12];
					u32_dec(buf,
						(uint32_t)chunk_seq);
					link_puts(buf);
				}
				link_putc('\n');
				fstate = FS_WAIT_LINE;
				line_len = 0;
				last_rx_frame = frames;
				set_status("RX TIMEOUT, NAK SENT");
			}
		}

		if (frames != last_draw) {
			last_draw = frames;
			mouse_step();
			cursor_update();
			pad_poll();
			kbd_poll();
			while ((ev = keyq_pop()) >= 0)
				handle_key(ev);
			if (pad_start_edge) {
				pad_start_edge = 0;
				start_fetch();
			}
			/* A / Alt+Enter click: link first,
			 * then [GO], then page scroll zones.
			 * B button = back. */
			if (((pad_btn & 1) && !prev_click) ||
			    (click_down && !prev_alt_click))
				handle_click();
			prev_click = pad_btn & 1;
			prev_alt_click = click_down;
			if (pad_btn_edge & 2)
				go_back();
			if (mouse_x != prev_mx ||
			    mouse_y != prev_my) {
				prev_mx = mouse_x;
				prev_my = mouse_y;
				status_dirty = 1;
			}
			/* fix2: no periodic full redraw.
			 * Page renders only on change;
			 * chrome (header/footer) at most
			 * every 30 frames when idle, and
			 * on status/mouse changes.  Both
			 * start in VBlank. */
			if (dirty) {
				wait_vblank_drain();
				draw_screen(1);
			} else if (status_dirty ||
				   (frames % 30) == 0) {
				wait_vblank_drain();
				draw_screen(0);
			}
		}
	}
}
