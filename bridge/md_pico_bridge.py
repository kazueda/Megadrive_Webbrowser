#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MD browser: Pico W role emulated by a Windows Python script.  BRIDGE V12.

V12 (2026-12-27): dual link with stage2 fix5 ROM.
The ROM auto-detects EverDrive X7 USB UART vs IO
Port EXT serial (4800 bps) by alternating HELLO
probes and locks onto whichever answers (screen
LINK:ED V12 / LINK:EXT V12; F1/F2/F3 override).
Bridge side: EverDrive as before
  py bridge\md_pico_bridge.py --port COM9
EXT cable (USB-TTL adapter on the EXT port):
  py bridge\md_pico_bridge.py --port COMx --ext --no-images
--ext sets 4800 bps + chunk 128 and warns about
transfer time (~480 B/s; a 20 KB page with images
takes ~45 s, text-only a few seconds).  --no-images
skips image conversion (alt-text placeholders).
HELLO reply now carries the transport token the ROM
probed with (HELLO BRIDGE V12 ED/EXT).  A mistyped
--port (e.g. CPM9) now lists ports and suggests the
near match instead of a traceback.

V10 (2026-12-26): stage2 fix4, bridge only (ROM is
stage2 fix2 unchanged; it shows LINK:V10).
Hardware follow-up: www.baboo.net images and menu
still did not display with V9.  Fetching the real
page showed V9's diagnosis was incomplete: Baboo
wraps its ENTIRE body in one <form>...</form>
(the search form opens right after <body> and
closes just before </body>), and _LayoutParser
skipped <form> contents wholesale, so every image,
menu link and category inside was dropped (still
DONE 31B, title only, reproduced against the live
page; V9's synthetic regression had closed the
form before the menu).  V10 does not skip <form>:
its contents render normally, only the form
controls themselves are hidden (text/submit inputs
show as placeholders).  <area> image-map entries
(Baboo's NEW/BBS/INFO/TAREKOMI title menu) now
render as clickable text links under the image.

V9 (2026-12-26): stage2 fix3, bridge only (ROM is
stage2 fix2 unchanged; it shows LINK:V9).
Hardware: www.baboo.net returned DONE 31B, title
only.  Cause: _LayoutParser counted void elements
(<input>, <embed>) in its skip depth.  Baboo's
search <form> contains <input> elements with no end
tags, so skip never returned to zero and the whole
body after the title was dropped (31 bytes exactly:
title line + blank).  Void skip tags no longer
change the depth.  Also: a trailing unmatched ']'
in the typed URL (Invalid IPv6 URL on hardware) is
stripped, baboo.boo.net is corrected to
www.baboo.net, and duplicate GETs while a fetch is
in flight (MD retry during slow DNS) no longer run
two senders at once (SerialTimeoutException /
interleaved chunks on hardware); the duplicate is
ignored and the in-flight response satisfies the
MD, a different URL is queued as latest-only.

V8 (2026-12-26): stage2 fix1.  Hardware photo:
about:home embedded image OK, but mai.co.jp showed
DONE 794B with <url> inline links = the OLD V6
bridge was still running (text only, no layout or
images), and the stage2 ROM silently accepted it.
V8 + fix1 ROM: ROM parses HELLO BRIDGE Vn, shows
LINK:V8 / LINK:V6 OLD! and refuses to fetch with
V6 or older.  V8 also checks Pillow at startup and
puts a PILLOW MISSING banner at the top of any
page with images when Pillow is absent.

V7 (2026-12-26): page layout + image display
(stage2 ROM).  Hardware confirmed Japanese text
(mai.co.jp DONE 794B, readable) but layout was
plain wrapped text and images were absent.  V7
converts HTML to a structured page server-side
(WILD role): title/headings, paragraphs, lists,
blockquote/table layout, centre/right alignment,
clickable links (absolute URLs), and images
fetched, resized and jointly quantised to one
15-colour MD palette as VDP tiles (max 32x14
tiles per image, 24 KB tile budget per page).
Image decoding needs Pillow on Windows:
  py -m pip install pillow
Without it images degrade to [image: alt]
placeholders and text layout still works.
Help/HELLO say V7; overwrite the old file and
keep the same command, as in V4-V6.

V6 (2026-12-26): Japanese display (stage1 fix4).
Hardware photo showed mai.co.jp fetched (DONE 602B)
but Japanese rendered as '.' because html_to_text
replaced every non-ASCII character with '.'.  V6
converts HTML to Shift_JIS text instead (the ROM
embeds the Misaki Gothic 8x8 font and displays it),
with charset detection: BOM, <meta charset>, HTTP
header, then UTF-8 / Shift_JIS / EUC-JP /
ISO-2022-JP guessing.  Characters outside JIS
X 0208 ku 1-84 become '?'.  Fetch failures are sent
as the page body (FETCH FAILED + reason) instead of
DONE 0B.  Help/HELLO say V6; overwrite the old file
and keep the same command, as in V4/V5.

V5 (2026-12-26): hardware photo showed the bridge
answering (HELLO/GET reached it, V4 confirmed) but
fetch failing: example.com SSL CERTIFICATE_VERIFY_
FAILED (unable to get local issuer certificate --
the Windows Python CA store) and mai.cc.jp DNS
failure (typo for mai.co.jp); MD showed DONE 0B.
V5 tries certifi's CA bundle when available, falls
back to an unverified retry ONLY on certificate
verify failure (with a loud log line; --strict-ssl
disables the fallback), auto-corrects mai.cc.jp ->
mai.co.jp, adds https:// when missing, and sends
the fetch error as the page body so the MD shows
the reason instead of DONE 0B.

V4 (2026-12-26, stage1 fix1): the stage1 photo showed
WAIT HDR while the OLD bridge (this same file name) ran
in monitor mode and only hex-echoed HELLO/GET.  So V4
keeps the familiar file name md_pico_bridge.py (overwrite
the old one; same command as always), defaults to service
mode, and answers HELLO/GET/ACK lines in EVERY mode.
Referencing MSX FudeBrowZer (fb.bin) + WILD: conversion
is server-side here too -- HTML becomes plain text lines
(links shown as <url>) before sending; the MD only
displays.  about:home is answered locally, like fb.

The PC connects directly to the Mega EverDrive X7 USB port and speaks
the same byte stream the Pico W would speak to the Mega Drive ROM.

Two layers are implemented:

1. Stage-0 probe console (compatible with md-browser-stage0.bin):
     m monitor / e echo / r RX-measure / t TX-blast / s stop
     x send test string / 0,1,2,3 MD mode ECHO/TXBLAST/RXCOUNT/TXPACE
     g fetch a URL typed on the PC and send the body to the MD
     q quit

2. Fetch service for the future browser ROM (PLAN.md section 2.4):
   Line commands received from the MD:
     PING                 -> PONG
     STATUS               -> STATUS ONLINE WINDOWS
     SCAN                 -> SCAN WINDOWS (PC Wi-Fi is already up)
     JOIN <ssid>          -> OK JOIN WINDOWS
     PASS <...>           -> OK PASS WINDOWS
     GET <url>            -> framed response, see below
   GET response framing (all header lines end with LF):
     HDR <status> <body_len> <content_type> <charset>\n
     then repeated:  CHUNK <escaped_len>\n<escaped bytes>
     finally:        END <body_len>\n
   With ACK enabled (default) the MD must send "ACK\n" after each
   CHUNK before the next chunk is sent.  --no-ack disables this.
   Body bytes are escaped so the EverDrive file-command header
   ('+', 0xD4, ...) and the stage-0 mode bytes 0x00..0x03 can never
   appear raw on the wire:
     0x1B -> 1B 42,  '+' -> 1B 41,  0x00..0x03 -> 1B 50..53
   The MD side reverses this after reading exactly <escaped_len> bytes.

Requirements on Windows:  py -m pip install pyserial
Everything else is the Python standard library (urllib + TLS included).

Examples:
  py bridge\md_pico_bridge.py --list
  py bridge\md_pico_bridge.py --port COM5
  py bridge\md_pico_bridge.py                 (auto-pick if only one port)
  py bridge\md_pico_bridge.py --port COM5 --no-ack --strip
  py bridge\md_pico_bridge.py --self-test     (no hardware needed)
"""

import argparse
import socket
import gzip
import html.parser
import io
import re
import ssl
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

ESC = 0x1B
MOBILE_UA = ("Mozilla/5.0 (Linux; Android 13; Pixel 7) "
             "AppleWebKit/537.36 (KHTML, like Gecko) "
             "Chrome/120.0 Mobile Safari/537.36 MD-Browser-Bridge/1.0")


# ----------------------------------------------------------------------
# Wire escaping
# ----------------------------------------------------------------------
def escape_body(data: bytes) -> bytes:
    out = bytearray()
    for b in data:
        if b == ESC:
            out += b"\x1b\x42"
        elif b == 0x2B:  # '+': first byte of the ED file-command header
            out += b"\x1b\x41"
        elif b <= 3:     # stage-0 mode command bytes
            out += bytes((ESC, 0x50 + b))
        else:
            out.append(b)
    return bytes(out)


def unescape_body(data: bytes) -> bytes:
    out = bytearray()
    i = 0
    while i < len(data):
        b = data[i]
        if b == ESC and i + 1 < len(data):
            code = data[i + 1]
            if code == 0x41:
                out.append(0x2B)
            elif code == 0x42:
                out.append(ESC)
            elif 0x50 <= code <= 0x53:
                out.append(code - 0x50)
            else:
                out.append(code)
            i += 2
        else:
            out.append(b)
            i += 1
    return bytes(out)


def crc16(data: bytes) -> int:
    crc = 0xFFFF
    for b in data:
        crc ^= b << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) & 0xFFFF if crc & 0x8000 \
                else (crc << 1) & 0xFFFF
    return crc


def crc_line(text: str) -> str:
    return "%s *%04X" % (text, crc16(text.encode("ascii")))


# ----------------------------------------------------------------------
# Fetching (the Pico W's Wi-Fi + lwIP + mbedTLS job, done by Windows)
# ----------------------------------------------------------------------
class _Stripper(html.parser.HTMLParser):
    """Drop script/style bodies; keep everything else verbatim-ish."""

    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.out = []
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.skip += 1
            return
        self.out.append(self.get_starttag_text() or ("<%s>" % tag))

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            if self.skip:
                self.skip -= 1
            return
        self.out.append("</%s>" % tag)

    def handle_data(self, data):
        if not self.skip:
            self.out.append(data)

    def handle_entityref(self, name):
        if not self.skip:
            self.out.append("&%s;" % name)

    def handle_charref(self, name):
        if not self.skip:
            self.out.append("&#%s;" % name)

    def handle_comment(self, data):
        pass


class _Textifier(html.parser.HTMLParser):
    """WILD-role conversion: HTML -> plain text lines.

    Like FudeBrowZer/WILD, the server converts and the
    client only displays.  Block tags become newlines,
    links keep their target as <url> (fb link table,
    simplified).  Output is Shift_JIS text (V6): the
    ROM embeds the Misaki Gothic 8x8 Japanese font."""
    BLOCK = {"p","div","br","li","tr","h1","h2","h3","h4",
             "h5","h6","title","table","ul","ol","pre",
             "blockquote","hr","section","article","header",
             "footer","nav","form"}
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out = []
        self.skip = 0
        self.href = None
    def handle_starttag(self, tag, attrs):
        if tag in ("script","style","noscript"):
            self.skip += 1
            return
        if self.skip:
            return
        if tag in self.BLOCK:
            self.out.append("\n")
        if tag == "a":
            self.href = dict(attrs).get("href")
    def handle_endtag(self, tag):
        if tag in ("script","style","noscript"):
            if self.skip:
                self.skip -= 1
            return
        if self.skip:
            return
        if tag == "a" and self.href and \
                not self.href.startswith(("#","javascript:")):
            self.out.append(" <%s>" % self.href)
            self.href = None
        if tag in self.BLOCK:
            self.out.append("\n")
    def handle_data(self, data):
        if not self.skip:
            self.out.append(data)

_CHARSET_ALIASES = {
    "shift_jis": "cp932", "shift-jis": "cp932",
    "x-sjis": "cp932", "sjis": "cp932",
    "windows-31j": "cp932", "cp932": "cp932",
    "euc-jp": "euc_jp", "euc_jp": "euc_jp",
    "iso-2022-jp": "iso2022_jp", "iso2022_jp": "iso2022_jp",
    "utf8": "utf-8", "utf-8": "utf-8",
}

def _normalize_charset(charset):
    if not charset or charset in ("-", ""):
        return None
    cs = charset.strip().strip("\"'").lower()
    return _CHARSET_ALIASES.get(cs, cs)

def _decode_score(text):
    """Lower is better: replacement chars, halfwidth kana
    (typical of EUC-JP misread as Shift_JIS), PUA and
    control characters count against a candidate."""
    bad = 0
    for c in text:
        o = ord(c)
        if o == 0xFFFD:
            bad += 10
        elif 0xFF61 <= o <= 0xFF9F or 0xE000 <= o <= 0xF8FF:
            bad += 3
        elif o < 32 and c not in "\n\t\r":
            bad += 5
    return bad

def decode_page(raw, charset):
    """Decode page bytes to str.  Priority: BOM, <meta
    charset>, HTTP header charset, then guessing
    (ISO-2022-JP escape, UTF-8, Shift_JIS vs EUC-JP
    scored).  Japanese sites often omit or misstate
    the header charset, hence the sniffing."""
    if raw.startswith(b"\xef\xbb\xbf"):
        return raw.decode("utf-8-sig", errors="replace")
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        return raw.decode("utf-16", errors="replace")
    m = re.search(rb"<meta[^>]+charset\s*=\s*[\"']?\s*"
                  rb"([A-Za-z0-9._-]+)", raw[:4096], re.I)
    if m:
        cs = _normalize_charset(m.group(1).decode("ascii"))
        if cs:
            try:
                return raw.decode(cs)
            except (UnicodeDecodeError, LookupError):
                return raw.decode(cs, errors="replace") \
                    if cs != "cp932" else \
                    raw.decode("cp932", errors="replace")
    cs = _normalize_charset(charset)
    if cs and cs not in ("iso-8859-1", "windows-1252",
                         "us-ascii", "ascii"):
        try:
            return raw.decode(cs)
        except (UnicodeDecodeError, LookupError):
            pass  # header lied; guess below
    if b"\x1b$" in raw:
        return raw.decode("iso2022_jp", errors="replace")
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        pass
    candidates = []
    for guess in ("cp932", "euc_jp"):
        text = raw.decode(guess, errors="replace")
        candidates.append((_decode_score(text), text))
    candidates.sort(key=lambda t: t[0])
    return candidates[0][1]

def encode_sjis(text):
    """Encode text as Shift_JIS for the MD ROM (Misaki
    font, JIS X 0208 ku 1-84 + halfwidth kana).
    Anything else becomes '?'."""
    out = bytearray()
    for c in text:
        o = ord(c)
        if c == "\n" or 32 <= o < 127:
            out.append(o)
            continue
        if o == 0x00A0:
            out.append(0x20)
            continue
        try:
            b = c.encode("cp932")
        except UnicodeEncodeError:
            out.append(0x3F)  # '?'
            continue
        if len(b) == 1:
            out.append(b[0] if b[0] >= 0xA1 else 0x3F)
        elif len(b) == 2:
            s1, s2 = b
            ku = (s1 - 0x81) * 2 + 1 if s1 <= 0x9F \
                else (s1 - 0xE0) * 2 + 63
            if s2 >= 0x9F:
                ku += 1
            if 1 <= ku <= 84:
                out += b
            else:
                out.append(0x3F)
        else:
            out.append(0x3F)
    return bytes(out)

def html_to_text(raw, charset):
    """HTML bytes -> Shift_JIS plain-text bytes (V6)."""
    text = decode_page(raw, charset)
    p = _Textifier()
    try:
        p.feed(text)
    except Exception:
        pass
    lines = []
    for ln in "".join(p.out).splitlines():
        ln = re.sub(r"[ \t\xa0]+", " ", ln).strip()
        if ln:
            lines.append(ln)
    return encode_sjis("\n".join(lines) + "\n")


# ----------------------------------------------------------------------
# Layout conversion (V7): HTML -> structured page for the ROM.
#
# The bridge (WILD role) does the layout: wrapping to the
# MD's 38-cell lines, alignment, list/blockquote indents,
# heading/bold/link attributes and image conversion to
# VDP tiles.  The ROM only renders lines and image rows.
#
# Page body format (Shift_JIS text + control markers):
#   0x01 <attr>   attribute for following text:
#                 '0' normal, 'H' heading, 'B' bold
#   0x02 <url> 0x03 <text> 0x04
#                 clickable link (absolute URL)
#   0x05 <w_tiles> <h_tiles> <palette 32B> <tiles w*h*32B>
#        0x06 <alt text> '\n'
#                 image block, occupies h text lines.
#                 Palette is 16 big-endian MD colours;
#                 all images on a page share one jointly
#                 quantised 15-colour palette (index 0
#                 unused), so the ROM uploads palette 1
#                 once per render.
#   '\n'          end of a pre-wrapped 38-cell line
# ----------------------------------------------------------------------
TEXT_COLS = 38
BODY_MAX = 30000          # ROM page buffer is 32 KB
IMG_TILE_BUDGET = 24000   # tile bytes per page
MAX_IMAGES = 6


class _LayoutParser(html.parser.HTMLParser):
    """HTML -> block items: ('block', runs, align,
    indent_first, indent_rest) or
    ('image', src, alt, link_url).  A run is
    [attr, text, link_url_or_None]."""

    def __init__(self, base_url):
        super().__init__(convert_charrefs=True)
        self.base_url = base_url
        self.items = []
        self.runs = []
        self.skip = 0
        self.in_head = 0
        self.in_title = 0
        self.bold = 0
        self.heading = 0
        self.pre = 0
        self.quote = 0
        self.link = None
        self.align = "L"
        self.stack = []       # (tag, align, bold, link)
        self.li_pending = False

    # -- helpers -------------------------------------------------
    def _attr(self):
        if self.heading:
            return "H"
        if self.bold:
            return "B"
        return "0"

    def _add(self, text):
        if not text:
            return
        attr = self._attr()
        if self.runs and self.runs[-1][0] == attr and \
                self.runs[-1][2] == self.link:
            self.runs[-1][1] += text
        else:
            self.runs.append([attr, text, self.link])

    def _flush(self, blank=False):
        runs = self.runs
        self.runs = []
        # Trim leading/trailing spaces of the block.
        while runs and runs[0][1].strip() == "":
            runs.pop(0)
        while runs and runs[-1][1].strip() == "":
            runs.pop()
        if runs:
            runs[0][1] = runs[0][1].lstrip()
            runs[-1][1] = runs[-1][1].rstrip()
            indent = 2 if self.quote else 0
            first = indent
            if self.li_pending:
                runs.insert(0, ["0", "・ ", None])
                first = indent
                indent = indent + 2
                self.li_pending = False
            self.items.append(("block", runs, self.align,
                               first, indent))
        if blank and self.items and self.items[-1] != ("blank",):
            self.items.append(("blank",))

    def _resolve(self, url):
        if not url:
            return None
        url = url.strip()
        if not url or url.startswith(("#", "javascript:",
                                       "mailto:", "tel:")):
            return None
        return urllib.parse.urljoin(self.base_url, url)

    # -- parser callbacks -----------------------------------------
    # Void elements have no end tag: counting them in
    # the skip depth (V8) made skip stick forever after
    # a search form's <input>s, dropping the whole body
    # (baboo.net DONE 31B, title only).  <form> itself
    # is NOT skipped (V10): baboo.net wraps its whole
    # body in one form, so skipping it dropped every
    # image and menu link on the page.
    SKIP_VOID = ("input", "embed", "source", "track")
    SKIP_BOX = ("script", "style", "noscript", "svg",
                "iframe", "object", "canvas",
                "video", "audio",
                "button", "select", "textarea")

    def handle_starttag(self, tag, attrs):
        at = dict(attrs)
        if tag in self.SKIP_VOID:
            # Form controls are hidden, but a text field /
            # submit button shows as a placeholder so a
            # search form still reads as one (V10).
            if tag == "input" and not self.skip and \
                    not self.in_head:
                itype = (at.get("type") or "text").lower()
                if itype in ("text", "search", ""):
                    self._add(" [________] ")
                elif itype in ("submit", "button", "image"):
                    label = (at.get("value") or
                             at.get("alt") or "送信").strip()
                    self._add(" [%s] " % label)
            return
        if tag == "area":
            # Image-map menu (baboo title NEW/BBS/INFO/
            # TAREKOMI): render as clickable text (V10).
            if not self.skip and not self.in_head:
                href = self._resolve(at.get("href"))
                label = (at.get("alt") or "").strip()
                if href and label:
                    saved = self.link
                    self.link = href
                    self._add(" [%s] " % label)
                    self.link = saved
            return
        if tag in self.SKIP_BOX:
            self.skip += 1
            return
        if self.skip:
            return
        if tag == "head":
            self.in_head += 1
            return
        if tag == "title":
            self.in_title += 1
            self.heading += 1
            return
        if self.in_head:
            return
        align = at.get("align", "").lower()
        style = at.get("style", "").lower()
        if "text-align:center" in style.replace(" ", ""):
            align = "center"
        elif "text-align:right" in style.replace(" ", ""):
            align = "right"
        new_align = {"center": "C", "right": "R"}.get(align)

        if tag == "br":
            self._flush()
        elif tag == "hr":
            self._flush(blank=True)
            self.items.append(("block", [["0", "-" * 34, None]],
                               "C", 0, 0))
            self.items.append(("blank",))
        elif tag == "img":
            src = self._resolve(at.get("src") or
                                at.get("data-src") or "")
            alt = (at.get("alt") or "").strip()
            if src:
                self._flush()
                self.items.append(("image", src, alt, self.link))
                if alt and len(alt) > 1 and \
                        not alt.startswith(("-", "[")):
                    self.items.append(
                        ("block", [["0", alt, self.link]],
                         "C", 0, 0))
        elif tag == "a":
            self.stack.append((tag, self.align, self.bold,
                               self.link))
            self.link = self._resolve(at.get("href"))
        elif tag in ("b", "strong"):
            self.stack.append((tag, self.align, self.bold,
                               self.link))
            self.bold += 1
        elif tag == "font":
            self.stack.append((tag, self.align, self.bold,
                               self.link))
            size = (at.get("size") or "").strip()
            if size.startswith("+") or size in ("4", "5", "6", "7"):
                self.bold += 1
        elif tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            self._flush(blank=True)
            self.stack.append((tag, self.align, self.bold,
                               self.link))
            self.heading += 1
            if new_align:
                self.align = new_align
        elif tag == "li":
            self._flush()
            self.stack.append((tag, self.align, self.bold,
                               self.link))
            self.li_pending = True
        elif tag == "blockquote":
            self._flush(blank=True)
            self.stack.append((tag, self.align, self.bold,
                               self.link))
            self.quote += 1
        elif tag == "pre":
            self._flush(blank=True)
            self.stack.append((tag, self.align, self.bold,
                               self.link))
            self.pre += 1
        elif tag in ("p", "div", "section", "article",
                     "header", "footer", "nav", "main",
                     "table", "ul", "ol", "dl", "center",
                     "figure", "figcaption", "address",
                     "form", "map"):
            self._flush(blank=(tag == "p"))
            self.stack.append((tag, self.align, self.bold,
                               self.link))
            if tag == "center":
                self.align = "C"
            elif new_align:
                self.align = new_align
        elif tag == "tr":
            self._flush()
        elif tag in ("td", "th"):
            if self.runs and "".join(r[1] for r in self.runs).strip():
                self._add(" | ")
            if tag == "th":
                self.bold += 1
                self.stack.append((tag, self.align,
                                   self.bold - 1, self.link))

    def handle_endtag(self, tag):
        if tag in self.SKIP_VOID:
            return
        if tag in self.SKIP_BOX:
            if self.skip:
                self.skip -= 1
            return
        if self.skip:
            return
        if tag == "head":
            if self.in_head:
                self.in_head -= 1
            return
        if tag == "title":
            if self.in_title:
                self.in_title -= 1
            if self.heading:
                self.heading -= 1
            self._flush(blank=True)
            return
        if self.in_head:
            return
        if tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            self._flush(blank=True)
            if self.heading:
                self.heading -= 1
        elif tag in ("p", "blockquote", "pre", "table",
                     "ul", "ol"):
            self._flush(blank=True)
            if tag == "blockquote" and self.quote:
                self.quote -= 1
            if tag == "pre" and self.pre:
                self.pre -= 1
        elif tag in ("div", "section", "article", "header",
                     "footer", "nav", "main", "li", "tr",
                     "figure", "figcaption", "center",
                     "form", "map"):
            self._flush()
        # Restore stacked state for container/inline tags.
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i][0] == tag:
                _t, self.align, self.bold, self.link = \
                    self.stack.pop(i)
                break

    def handle_data(self, data):
        if self.skip or (self.in_head and not self.in_title):
            return
        if self.pre:
            for j, part in enumerate(data.split("\n")):
                if j:
                    self._flush()
                if part:
                    self._add(part.replace("\t", "  "))
            return
        text = re.sub(r"\s+", " ", data)
        if text:
            self._add(text)


def _wrap_block(runs, align, indent_first, indent_rest):
    """Wrap runs to TEXT_COLS cells (1 cell per character,
    ASCII and Japanese alike at 8x8).  Returns a list of
    lines; a line is a list of [attr, text, link] runs
    including any alignment padding as a leading run."""
    # Tokenise: ASCII words stay together, Japanese
    # characters break anywhere, spaces are separators.
    tokens = []   # (attr, text, link, is_space)
    for attr, text, link in runs:
        i = 0
        while i < len(text):
            c = text[i]
            if c == " ":
                tokens.append((attr, " ", link, True))
                i += 1
            elif ord(c) < 128:
                j = i
                while j < len(text) and ord(text[j]) < 128 \
                        and text[j] != " ":
                    j += 1
                # Split over-long ASCII words (URLs).
                while j - i > TEXT_COLS:
                    tokens.append((attr, text[i:i + TEXT_COLS],
                                   link, False))
                    i += TEXT_COLS
                tokens.append((attr, text[i:j], link, False))
                i = j
            else:
                tokens.append((attr, c, link, False))
                i += 1
    lines = []
    cur = []
    width = 0
    indent = indent_first
    limit = TEXT_COLS - indent
    for attr, text, link, is_space in tokens:
        w = len(text)
        if is_space and width == 0:
            continue
        if width + w > limit and width > 0:
            lines.append((indent, cur))
            cur = []
            width = 0
            indent = indent_rest
            limit = TEXT_COLS - indent
            if is_space:
                continue
        if is_space and width + w > limit:
            continue
        cur.append([attr, text, link])
        width += w
    if cur or not lines:
        lines.append((indent, cur))
    out = []
    for indent, line_runs in lines:
        # Trim trailing space run.
        while line_runs and line_runs[-1][1].strip() == "":
            line_runs.pop()
        w = sum(len(r[1]) for r in line_runs)
        pad = indent
        if align == "C":
            pad = max(indent, (TEXT_COLS - w) // 2)
        elif align == "R":
            pad = max(indent, TEXT_COLS - w)
        if pad:
            line_runs = [["0", " " * pad, None]] + line_runs
        out.append(line_runs)
    return out


def _encode_line(runs):
    out = bytearray(b"\x01" + (runs[0][0] if runs else "0").encode())
    cur_attr = runs[0][0] if runs else "0"
    cur_link = None
    for attr, text, link in runs:
        if link != cur_link:
            if cur_link is not None:
                out.append(0x04)
            cur_link = link
            if link is not None:
                out.append(0x02)
                out += link.encode("ascii", "replace")[:200]
                out.append(0x03)
        if attr != cur_attr and link is None:
            out.append(0x01)
            out += attr.encode("ascii")
            cur_attr = attr
        out += encode_sjis(text)
    if cur_link is not None:
        out.append(0x04)
    out.append(0x0A)
    return bytes(out)


def _md_color(r, g, b):
    return (((b * 7 + 127) // 255) << 9) | \
           (((g * 7 + 127) // 255) << 5) | \
           (((r * 7 + 127) // 255) << 1)


def _pillow_ok():
    try:
        import PIL.Image  # noqa: F401
        return True
    except ImportError:
        return False


def _convert_images(sources, image_fetcher):
    """Fetch and convert images to VDP tile records.
    Returns {src: record_bytes}.  Needs Pillow on the
    Windows side (py -m pip install pillow); without it
    images degrade to alt-text placeholders."""
    records = {}
    if not sources:
        return records
    try:
        from PIL import Image
    except ImportError:
        print("[bridge] Pillow not installed; images shown "
              "as alt text. Install: py -m pip install pillow")
        return records
    prepared = []   # (src, PIL image sized to tile multiples)
    budget = IMG_TILE_BUDGET
    for src in sources[:MAX_IMAGES]:
        try:
            raw = image_fetcher(src)
            if not raw:
                continue
            im = Image.open(io.BytesIO(raw))
            im.seek(0)                    # first frame
            if im.width <= 2 or im.height <= 2:
                continue                  # tracking pixel
            im = im.convert("RGBA")
            bg = Image.new("RGBA", im.size, (255, 255, 255, 255))
            im = Image.alpha_composite(bg, im).convert("RGB")
            scale = min(256 / im.width, 112 / im.height, 1.0)
            w = max(8, int(im.width * scale))
            h = max(8, int(im.height * scale))
            tw = min(32, (w + 7) // 8)
            th = min(14, (h + 7) // 8)
            if tw * th * 32 > budget:
                print("[bridge] image over tile budget, "
                      "skipped: %s" % src)
                continue
            budget -= tw * th * 32
            im = im.resize((tw * 8, th * 8),
                           Image.LANCZOS)
            prepared.append((src, im, tw, th))
            print("[bridge] image %s -> %dx%d tiles"
                  % (src, tw, th))
        except Exception as e:
            print("[bridge] image failed %s: %s" % (src, e))
    if not prepared:
        return records
    # Joint 15-colour palette for the whole page.
    stack_w = max(im.width for _s, im, _w, _h in prepared)
    stack_h = sum(im.height for _s, im, _w, _h in prepared)
    stack = Image.new("RGB", (stack_w, stack_h), (255, 255, 255))
    y = 0
    for _s, im, _w, _h in prepared:
        stack.paste(im, (0, y))
        y += im.height
    joint = stack.quantize(colors=15,
                           method=Image.MEDIANCUT)
    pal = (joint.getpalette() or [])[:45]
    pal += [0] * (45 - len(pal))
    palette = bytearray(32)
    for i in range(15):
        c = _md_color(pal[i * 3], pal[i * 3 + 1], pal[i * 3 + 2])
        palette[(i + 1) * 2] = c >> 8
        palette[(i + 1) * 2 + 1] = c & 0xFF
    for src, im, tw, th in prepared:
        q = im.quantize(palette=joint,
                        dither=Image.FLOYDSTEINBERG)
        px = q.load()
        tiles = bytearray()
        for ty in range(th):
            for tx in range(tw):
                for row in range(8):
                    for half in (0, 4):
                        byte = 0
                        for k in range(2):
                            x = tx * 8 + half + k * 2
                            hi = (px[x, ty * 8 + row] + 1) & 15
                            lo = (px[x + 1, ty * 8 + row] + 1) & 15
                            byte = (hi << 4) | lo
                            tiles.append(byte)
        records[src] = (bytes((0x05, tw, th)) + bytes(palette) +
                        bytes(tiles) + b"\x06")
    return records


def _encode_items(items, image_records):
    out = bytearray()
    for item in items:
        if len(out) > BODY_MAX - 512:
            out += _encode_line([["B", "（以下省略）", None]])
            break
        if item[0] == "blank":
            if out and not out.endswith(b"\n\n"):
                out.append(0x0A)
        elif item[0] == "block":
            _k, runs, align, first, rest = item
            for line in _wrap_block(runs, align, first, rest):
                out += _encode_line(line)
        elif item[0] == "image":
            _k, src, alt, link = item
            rec = image_records.get(src)
            if rec is None or len(out) + len(rec) > BODY_MAX - 256:
                label = alt or src.rsplit("/", 1)[-1]
                out += _encode_line(
                    [["0", "[画像: %s]" % label, link]])
                continue
            if link:
                out.append(0x02)
                out += link.encode("ascii", "replace")[:200]
                out.append(0x03)
            out += rec
            out += encode_sjis(alt[:60])
            out.append(0x0A)
            if link:
                out.append(0x04)
    return bytes(out)


def html_to_layout(raw, charset, base_url,
                   image_fetcher=None, strict_ssl=False,
                   images=True):
    """HTML bytes -> structured Shift_JIS page (V7)."""
    text = decode_page(raw, charset)
    p = _LayoutParser(base_url)
    try:
        p.feed(text)
    except Exception as e:
        print("[bridge] layout parse error: %s" % e)
    p._flush()
    sources = []
    for item in p.items:
        if item[0] == "image" and item[1] not in sources:
            sources.append(item[1])
    if image_fetcher is None:
        def image_fetcher(src):
            _s, _c, _cs, data, _u = fetch_raw(
                src, timeout=15, max_bytes=3 * 1024 * 1024,
                strict_ssl=strict_ssl)
            return data if _s < 400 else None
    records = (_convert_images(sources, image_fetcher)
               if images else {})
    body = _encode_items(p.items, records)
    if sources and images and not _pillow_ok():
        banner = _encode_line(
            [["H", "PILLOW MISSING: NO IMAGES", None]]) + \
            _encode_line(
            [["0", "py -m pip install pillow", None]])
        body = banner + body
    return body


def text_to_layout(raw, charset):
    """Plain text -> wrapped structured page (V7)."""
    text = decode_page(raw, charset)
    items = []
    for ln in text.splitlines():
        if ln.strip():
            items.append(("block", [["0", ln.rstrip(), None]],
                          "L", 0, 0))
        else:
            items.append(("blank",))
    if not items:
        items.append(("block", [["0", "(empty)", None]], "L", 0, 0))
    return _encode_items(items, {})


def image_to_layout(raw, base_url, images=True):
    """A direct image URL -> one-image page (V7)."""
    items = [("block", [["H", base_url, None]], "L", 0, 0),
             ("blank",),
             ("image", base_url, "", None)]
    records = (_convert_images([base_url], lambda src: raw)
               if images else {})
    return _encode_items(items, records)


# Known host typos seen on hardware (Saturn keyboard entry).
HOST_FIXES = {
    "mai.cc.jp": "mai.co.jp",
    "www.mai.cc.jp": "www.mai.co.jp",
    "baboo.boo.net": "www.baboo.net",
    "www.baboo.boo.net": "www.baboo.net",
}

def normalize_url(url):
    """Return (url, note_or_None).  Adds https:// when the
    scheme is missing and fixes known host typos."""
    url = url.strip()
    note = None
    # Typed URL with a stray trailing ']' (hardware:
    # https://www.baboo.net] -> Invalid IPv6 URL).
    # Strip unmatched trailing brackets only; a real
    # IPv6 literal keeps its matched pair.
    while url.endswith("]") and \
            url.count("]") > url.count("["):
        url = url[:-1]
        note = "stripped stray trailing ]"
    if url.startswith(("about:", "data:")):
        return url, None
    if "://" not in url:
        url = "https://" + url
        note = "added https://"
    parts = urllib.parse.urlsplit(url)
    host = (parts.hostname or "").lower()
    if host in HOST_FIXES:
        fixed = HOST_FIXES[host]
        netloc = fixed + ((":%d" % parts.port) if parts.port else "")
        url = urllib.parse.urlunsplit(
            (parts.scheme, netloc, parts.path or "/",
             parts.query, parts.fragment))
        note = "host typo fixed: %s -> %s" % (host, fixed)
        parts = urllib.parse.urlsplit(url)
    if not parts.path:
        url = urllib.parse.urlunsplit(
            (parts.scheme, parts.netloc, "/",
             parts.query, parts.fragment))
    return url, note


def _ssl_contexts(strict=False):
    """Yield (label, context) to try for https, best first.
    certifi (if installed) fixes the Windows Python
    'unable to get local issuer certificate' failure;
    the unverified context is only reached after a
    certificate-verify failure, never silently."""
    try:
        import certifi
        yield "certifi", ssl.create_default_context(
            cafile=certifi.where())
    except Exception:
        pass
    yield "system", ssl.create_default_context()
    if not strict:
        yield "unverified", ssl._create_unverified_context()


def fetch_raw(url, timeout=30, max_bytes=4 * 1024 * 1024,
              strict_ssl=False):
    """Return (status, content_type, charset, body, final_url)."""
    url, note = normalize_url(url)
    if note:
        print("[bridge] %s -> %s" % (note, url))
    req = urllib.request.Request(url, headers={
        "User-Agent": MOBILE_UA,
        "Accept": "text/html,application/xhtml+xml,text/plain,*/*",
        "Accept-Encoding": "gzip",
    })
    contexts = list(_ssl_contexts(strict_ssl)) \
        if url.lower().startswith("https:") else [("plain", None)]
    last_err = None
    for i, (label, ctx) in enumerate(contexts):
        try:
            with urllib.request.urlopen(req, timeout=timeout,
                                        context=ctx) as resp:
                status = resp.status or 200
                ctype = resp.headers.get_content_type() or "application/octet-stream"
                charset = resp.headers.get_content_charset() or "-"
                final_url = resp.geturl() or url
                raw = resp.read(max_bytes + 1)
                if (resp.headers.get("Content-Encoding") or "").lower() == "gzip":
                    raw = gzip.decompress(raw)
            if label == "unverified":
                print("[bridge] WARNING: fetched %s WITHOUT "
                      "certificate verification (CA store "
                      "broken; try: py -m pip install certifi)"
                      % url)
            break
        except urllib.error.HTTPError as e:
            status = e.code
            ctype = e.headers.get_content_type() if e.headers else "text/html"
            charset = (e.headers.get_content_charset() if e.headers else None) or "-"
            final_url = e.geturl() or url
            raw = e.read(max_bytes + 1)
            if e.headers and (e.headers.get("Content-Encoding") or "").lower() == "gzip":
                try:
                    raw = gzip.decompress(raw)
                except OSError:
                    pass
            break
        except (urllib.error.URLError, ssl.SSLError) as e:
            last_err = e
            reason = getattr(e, "reason", e)
            is_cert = isinstance(reason, ssl.SSLCertVerificationError) \
                or "CERTIFICATE_VERIFY_FAILED" in str(e)
            if is_cert and i + 1 < len(contexts):
                print("[bridge] SSL verify failed with %s CA "
                      "(%s); retrying with %s"
                      % (label, reason, contexts[i + 1][0]))
                continue
            raise
    else:
        raise last_err
    if len(raw) > max_bytes:
        raw = raw[:max_bytes]
    # Header fields must be single tokens.
    ctype = re.sub(r"\s+", "-", ctype)
    charset = re.sub(r"\s+", "-", charset)
    return status, ctype, charset, raw, final_url


def fetch(url, strip=False, timeout=30, max_bytes=4 * 1024 * 1024,
          strict_ssl=False):
    """Legacy wrapper: (status, content_type, charset, body).
    strip=True converts HTML to plain Shift_JIS text (V6);
    the V7 layout path uses fetch_raw + html_to_layout."""
    status, ctype, charset, raw, _final = fetch_raw(
        url, timeout=timeout, max_bytes=max_bytes,
        strict_ssl=strict_ssl)
    if strip and "html" in ctype:
        try:
            raw = html_to_text(raw, charset)
            ctype, charset = "text/plain", "shift_jis"
        except Exception:
            pass
    elif strip and ctype.startswith("text/"):
        try:
            raw = encode_sjis(decode_page(raw, charset))
            ctype, charset = "text/plain", "shift_jis"
        except Exception:
            pass
    return status, ctype, charset, raw


# ----------------------------------------------------------------------
# Transport abstraction (real serial port, or a mock for --self-test)
# ----------------------------------------------------------------------
class SerialTransport:
    """EverDrive X7 FTDI port.

    Bridge v2 (2026-12-26): fix8 banner MD->PC arrived fine
    but PC->MD never raised RDREADY on the MD (RX TOTAL 0,
    IO STAT 4003), and the bridge once died with
    ClearCommError / PermissionError(13) after sending.
    v1 asserted DTR+RTS; on the X7 those FTDI pins may be
    wired into the CPLD, so v2 leaves them deasserted by
    default (--assert-dtr-rts restores v1 behaviour) and
    disables all flow control explicitly.
    """
    def __init__(self, port, baud=115200, assert_dtr_rts=False):
        try:
            import serial  # pyserial
        except ImportError:
            sys.exit("pyserial is not installed. Run:\n"
                     "  py -m pip install pyserial")
        self._serial = serial
        self.port = port
        self.baud = baud
        self.assert_dtr_rts = assert_dtr_rts
        self.ser = None
        self.open()

    def open(self):
        self.ser = self._serial.Serial(
            self.port, self.baud, timeout=0.05, write_timeout=5,
            rtscts=False, dsrdtr=False, xonxoff=False)
        self.ser.dtr = self.assert_dtr_rts
        self.ser.rts = self.assert_dtr_rts
        try:
            self.ser.reset_input_buffer()
            self.ser.reset_output_buffer()
        except Exception:
            pass
        print("[bridge] %s open: baud=%d dtr=%s rts=%s %s"
              % (self.port, self.baud, self.ser.dtr, self.ser.rts,
                 self.modem_status()))

    def modem_status(self):
        try:
            return ("CTS=%s DSR=%s CD=%s RI=%s"
                    % (self.ser.cts, self.ser.dsr,
                       self.ser.cd, self.ser.ri))
        except Exception as e:
            return "modem status n/a (%s)" % e

    def reopen(self):
        try:
            self.ser.close()
        except Exception:
            pass
        time.sleep(1.0)
        self.open()

    def read(self, n=4096):
        try:
            return self.ser.read(n)
        except Exception as e:
            raise IOError("serial read failed: %s" % e)

    def write(self, data):
        self.ser.write(data)
        self.ser.flush()

    def close(self):
        self.ser.close()


class TcpTransport:
    """TCP listen transport for BlastEm's EverDrive X7 UART.

    BlastEm (patched, everdrive_uart.c) is the TCP client; this
    bridge listens, so start the bridge first, then BlastEm.
    One MD at a time; on disconnect, wait for the next connection.
    """
    def __init__(self, spec):
        host, _, port = spec.rpartition(":")
        self.host = host or "127.0.0.1"
        self.port = int(port)
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.sock.bind((self.host, self.port))
        self.sock.listen(1)
        self.conn = None
        print("[bridge] TCP listen %s:%d (BlastEm X7 UART); "
              "start BlastEm now" % (self.host, self.port))
        self._accept()

    def _accept(self):
        self.conn, addr = self.sock.accept()
        self.conn.settimeout(0.05)
        try:
            self.conn.setsockopt(socket.IPPROTO_TCP,
                                 socket.TCP_NODELAY, 1)
        except OSError:
            pass
        print("[bridge] BlastEm connected from %s:%d" % addr)

    def reopen(self):
        try:
            if self.conn:
                self.conn.close()
        except OSError:
            pass
        self.conn = None
        print("[bridge] BlastEm disconnected; waiting for reconnect")
        self._accept()

    def read(self, n=4096):
        try:
            data = self.conn.recv(n)
        except socket.timeout:
            return b""
        except OSError as e:
            raise IOError("tcp read failed: %s" % e)
        if not data:
            raise IOError("tcp connection closed by BlastEm")
        return data

    def write(self, data):
        self.conn.sendall(data)

    def close(self):
        for s in (self.conn, self.sock):
            try:
                if s:
                    s.close()
            except OSError:
                pass

    def modem_status(self):
        return "tcp %s:%d" % (self.host, self.port)


class MockTransport:
    """In-memory loopback used only by --self-test."""

    def __init__(self):
        self.to_md = bytearray()
        self.from_md = bytearray()
        self.lock = threading.Lock()

    def read(self, n=4096):
        with self.lock:
            data = bytes(self.from_md[:n])
            del self.from_md[:n]
        if not data:
            time.sleep(0.01)
        return data

    def write(self, data):
        with self.lock:
            self.to_md += data

    def feed(self, data):          # test side: MD -> bridge
        with self.lock:
            self.from_md += data

    def close(self):
        pass

    def reopen(self):
        pass

    def modem_status(self):
        return "mock"


def list_ports():
    try:
        from serial.tools import list_ports as lp
    except ImportError:
        sys.exit("pyserial is not installed. Run:\n"
                 "  py -m pip install pyserial")
    return list(lp.comports())


# ----------------------------------------------------------------------
# Bridge
# ----------------------------------------------------------------------
class Bridge:
    def __init__(self, transport, ack=True, strip=True, chunk=256,
                 burst=32, pace=0.002, strict_ssl=False,
                 ext=False, no_images=False):
        self.t = transport
        self.ack = ack
        self.strip = strip
        self.chunk = chunk
        self.burst = burst
        self.pace = pace
        self.strict_ssl = strict_ssl
        self.ext = ext
        self.no_images = no_images
        self.ack_result = None
        self.mode = "monitor"      # monitor/echo/rxmeasure/txblast/service
        self.rx_total = 0
        self.tx_total = 0
        self.err_total = 0
        self.rx_expect = -1
        self.tx_seq = 0
        self.line_buf = bytearray()
        self.ack_event = threading.Event()
        self.stop_flag = threading.Event()
        self.tx_lock = threading.Lock()
        self.get_state_lock = threading.Lock()
        self.get_busy_url = None
        self.get_pending_url = None
        self.hex_col = 0
        self._report_rx = 0
        self._report_tx = 0
        self._report_at = time.time() + 1.0

    # -- sending -------------------------------------------------------
    def send(self, data):
        if isinstance(data, str):
            data = data.encode("utf-8", errors="replace")
        # Paced bursts: the X7 RX FIFO depth is unknown and
        # stage 0 PC->MD was marginal, so never blast a
        # whole chunk at 115200 in one write by default.
        with self.tx_lock:
            if self.burst and len(data) > self.burst:
                for i in range(0, len(data), self.burst):
                    self.t.write(data[i:i + self.burst])
                    if self.pace:
                        time.sleep(self.pace)
            else:
                self.t.write(data)
            self.tx_total += len(data)

    def send_line(self, line):
        self.send(line.rstrip("\n") + "\n")

    # -- fetch service -------------------------------------------------
    def handle_get(self, url):
        """Single-flight GET.  The MD re-sends GET when
        HDR is slow (DNS); V8 ran both fetches in
        parallel and their sends interleaved / hit
        SerialTimeoutException.  A duplicate of the
        in-flight URL is ignored (the in-flight reply
        satisfies the MD); a different URL is queued
        latest-only and run when the current finishes."""
        with self.get_state_lock:
            if self.get_busy_url is not None:
                if url == self.get_busy_url:
                    print("[bridge] duplicate GET ignored "
                          "(fetch in flight): %s" % url)
                else:
                    print("[bridge] GET queued: %s" % url)
                    self.get_pending_url = url
                return
            self.get_busy_url = url
        try:
            while True:
                try:
                    self._handle_get_once(url)
                except Exception as e:
                    # e.g. SerialTimeoutException on write:
                    # log and reopen instead of dying with
                    # a thread traceback.
                    print("[bridge] GET send failed: %s" % e)
                    try:
                        self.t.reopen()
                    except Exception as e2:
                        print("[bridge] reopen failed: %s" % e2)
                with self.get_state_lock:
                    url = self.get_pending_url
                    self.get_pending_url = None
                    self.get_busy_url = url
                if url is None:
                    break
        finally:
            with self.get_state_lock:
                self.get_busy_url = None
                self.get_pending_url = None

    def _handle_get_once(self, url):
        print("[bridge] GET %s" % url)
        if url.startswith("about:"):
            body = b"".join((
                _encode_line([["H", "MD BROWSER about:home", None]]),
                _encode_line([["0", "Bridge V12 is answering.", None]]),
                _encode_line([["0", "日本語表示テスト：あいうえお漢字", None]]),
                _encode_line([["0", "Type a URL and press Enter.", None]]),
            ))
            self._send_body(body)
            return
        try:
            status, ctype, charset, raw, final_url = fetch_raw(
                url, max_bytes=512 * 1024,
                strict_ssl=self.strict_ssl)
            if not self.strip:
                body = raw[:32768]
            elif "html" in ctype:
                body = html_to_layout(
                    raw, charset, final_url,
                    strict_ssl=self.strict_ssl,
                    images=not self.no_images)
                ctype, charset = "text/plain", "shift_jis"
            elif ctype.startswith("image/"):
                body = image_to_layout(
                    raw, final_url,
                    images=not self.no_images)
                ctype, charset = "text/plain", "shift_jis"
            elif ctype.startswith("text/"):
                body = text_to_layout(raw, charset)
                ctype, charset = "text/plain", "shift_jis"
            else:
                body = _encode_line(
                    [["H", "UNSUPPORTED: %s" % ctype, None]])
                ctype, charset = "text/plain", "shift_jis"
        except Exception as e:
            print("[bridge] fetch failed: %s" % e)
            status, ctype, charset = 0, "text/plain", "shift_jis"
            body = (_encode_line([["H", "FETCH FAILED", None]]) +
                    _encode_line([["0", str(e), None]]))
        print("[bridge] -> %d %s %s %d bytes"
              % (status, ctype, charset, len(body)))
        self._send_body(body, status, ctype, charset)

    def _send_body(self, body, status=200,
                   ctype="text/plain", charset="ascii"):
        if self.ext:
            print("[bridge] EXT 4800bps: %d bytes, "
                  "about %.0f s transfer"
                  % (len(body), len(body) / 480.0))
        hdr = crc_line("HDR %d %d %s %s"
                       % (status, len(body), ctype, charset))
        # HDR, resent if the MD asks RETRY (line CRC bad).
        for _ in range(8):
            self.send_line(hdr)
            if not self.ack:
                break
            self.ack_event.clear()
            self.ack_result = None
            if not self.ack_event.wait(timeout=2):
                break  # MD proceeds to chunks; do not stall
            if self.ack_result != "RETRY":
                break
        seq = 0
        pos = 0
        while pos < len(body):
            part = escape_body(body[pos:pos + self.chunk])
            head = crc_line("CHUNK %d %d %04X"
                            % (seq, len(part), crc16(part)))
            for attempt in range(9):
                self.send_line(head)
                self.send(part)
                if not self.ack:
                    break
                self.ack_event.clear()
                self.ack_result = None
                if not self.ack_event.wait(timeout=10):
                    print("[bridge] ACK timeout seq %d, resend"
                          % seq)
                    continue
                if self.ack_result == ("ACK", seq):
                    break
                print("[bridge] %s, resend seq %d"
                      % (self.ack_result, seq))
            else:
                print("[bridge] giving up at seq %d" % seq)
                return
            pos += self.chunk
            seq += 1
        self.send_line(crc_line("END %d" % len(body)))
        print("[bridge] GET done, %d chunks" % seq)

    def handle_command_line(self, line):
        text = line.decode("utf-8", errors="replace").strip()
        if not text:
            return
        upper = text.upper()
        if upper.startswith("HELLO"):
            print("[md] %s" % text)
            token = ("EXT" if upper.endswith(" EXT") else
                     "ED" if upper.endswith(" ED") else "")
            if token == "EXT" and not self.ext:
                print("[bridge] *** ROM probed EXT but "
                      "bridge is not --ext (4800bps). "
                      "Restart with --ext. ***")
            if token == "ED" and self.ext:
                print("[bridge] *** ROM probed ED but "
                      "bridge is --ext. Check cable / "
                      "press F3 on the MD keyboard. ***")
            self.send_line("HELLO BRIDGE V12"
                           + (" " + token if token else ""))
        elif upper == "RETRY":
            self.ack_result = "RETRY"
            self.ack_event.set()
        elif upper.startswith("ACK") or upper.startswith("NAK"):
            parts = upper.split()
            try:
                n = int(parts[1])
            except (IndexError, ValueError):
                n = -1
            self.ack_result = (parts[0], n)
            self.ack_event.set()
        elif upper == "PING":
            self.send_line("PONG")
        elif upper == "STATUS":
            self.send_line("STATUS ONLINE WINDOWS")
        elif upper == "SCAN":
            self.send_line("SCAN WINDOWS")
        elif upper.startswith("JOIN"):
            self.send_line("OK JOIN WINDOWS")
        elif upper.startswith("PASS"):
            self.send_line("OK PASS WINDOWS")
        elif upper.startswith("GET "):
            url = text[4:].strip()
            threading.Thread(target=self.handle_get, args=(url,),
                             daemon=True).start()
        else:
            print("[md] %s" % text)

    # -- receiving -----------------------------------------------------
    def feed_rx(self, data):
        for c in data:
            self.rx_total += 1
            if self.mode == "echo":
                self.send(bytes((c,)))
            elif self.mode == "rxmeasure":
                if self.rx_expect >= 0 and c != self.rx_expect:
                    self.err_total += 1
                self.rx_expect = (0x41 + (c - 0x41 + 1) % 26
                                  if 0x41 <= c <= 0x5A else -1)
            elif self.mode == "txblast":
                pass  # discard
            elif self.mode == "service":
                if c in (0x0A, 0x0D):
                    if self.line_buf:
                        self.handle_command_line(bytes(self.line_buf))
                        self.line_buf.clear()
                elif 0x20 <= c < 0x7F:
                    self.line_buf.append(c)
                    if len(self.line_buf) > 2048:
                        self.line_buf.clear()
            else:  # monitor: hex + ASCII, like the Pico console
                if c == 0x0A and self.line_buf:
                    line = bytes(self.line_buf)
                    print("\n[md-line] %s"
                          % line.decode("ascii", errors="replace"))
                    self.line_buf.clear()
                    self.hex_col = 0
                    # V4: answer HELLO/GET even in monitor
                    # mode (old bridge never did -> WAIT HDR)
                    up = line.decode("ascii","replace").upper()
                    if up.startswith(("HELLO","GET ","ACK",
                                      "NAK","RETRY","PING")):
                        self.handle_command_line(line)
                elif 32 <= c < 127:
                    self.line_buf.append(c)
                sys.stdout.write("%02X%c" % (c, c if 32 <= c < 127 else 0x2E))
                self.hex_col += 1
                if self.hex_col >= 16:
                    self.hex_col = 0
                    sys.stdout.write("\n")
                else:
                    sys.stdout.write(" ")
                sys.stdout.flush()

    def rx_thread(self):
        while not self.stop_flag.is_set():
            try:
                data = self.t.read(4096)
            except IOError as e:
                # e.g. ClearCommError PermissionError(13) seen
                # on hardware after sending: reopen, do not die.
                print("\n[bridge] %s -- reopening port" % e)
                try:
                    self.t.reopen()
                except Exception as e2:
                    print("[bridge] reopen failed: %s" % e2)
                    time.sleep(1.0)
            if data:
                self.feed_rx(data)

    # -- console -------------------------------------------------------
    def set_mode(self, mode):
        self.mode = mode
        self.rx_expect = -1
        self.tx_seq = 0
        self.line_buf.clear()
        print("\nmode: %s (rx %d tx %d err %d)"
              % (mode, self.rx_total, self.tx_total, self.err_total))

    def print_help(self):
        if not _pillow_ok():
            print("[bridge] *** Pillow NOT installed: web "
                  "images will NOT display. ***")
            print("[bridge] *** Install: py -m pip install "
                  "pillow  then restart bridge. ***")
        else:
            print("[bridge] Pillow OK (web images enabled)")
        print("""
MD browser Windows bridge V12 (Pico W / WILD role)
  h help        v service mode (MD GET/STATUS/... commands)
  m monitor     e echo back to MD
  r RX measure  t TX blast      s stop (-> monitor)
  x send test string once (paced)   X send single 'A'
  i modem status (CTS/DSR/CD/RI)
  g fetch URL typed here, send body to MD (raw, for stage-0 tests)
  0/1/2/3 MD mode: ECHO/TXBLAST/RXCOUNT/TXPACE
  q quit
V12: dual ED/EXT link (--ext = EXT serial 4800bps, --no-images); V11: TCP listen for BlastEm X7 UART; V10: layout + images (stage2 ROM; needs Pillow for images:
py -m pip install pillow); service default, HELLO/GET in every mode.""")

    def console_key(self, ch):
        if ch in "h?":
            self.print_help()
        elif ch == "v":
            self.set_mode("service")
        elif ch == "m" or ch == "s":
            self.set_mode("monitor")
        elif ch == "e":
            self.set_mode("echo")
        elif ch == "r":
            self.set_mode("rxmeasure")
        elif ch == "t":
            self.set_mode("txblast")
        elif ch == "x":
            # Paced byte-by-byte: the X7 RX FIFO may be very
            # shallow; a 38-byte burst at 115200 could overrun
            # it before the MD polls (fix8 RX stayed 0).
            msg = b"HELLO FROM WINDOWS BRIDGE 0123456789\r\n"
            for b in msg:
                self.send(bytes((b,)))
                time.sleep(0.01)
            print("\nsent test string paced (%d bytes)" % len(msg))
        elif ch == "X":
            self.send(b"A")
            print("\nsent single byte 'A'")
        elif ch == "i":
            print("\n[bridge] %s" % self.t.modem_status())
        elif ch in "0123":
            self.send(bytes((ord(ch) - 0x30,)))
            print("\nsent MD mode command 0x%02X" % (ord(ch) - 0x30))
        elif ch == "g":
            url = input("\nURL> ").strip()
            if url:
                threading.Thread(target=self._fetch_and_send_raw,
                                 args=(url,), daemon=True).start()
        elif ch == "q":
            self.stop_flag.set()

    def _fetch_and_send_raw(self, url):
        print("[bridge] GET %s" % url)
        try:
            status, ctype, charset, body = fetch(url, strip=self.strip, strict_ssl=self.strict_ssl)
        except Exception as e:
            print("[bridge] fetch failed: %s" % e)
            return
        print("[bridge] -> %d %s %s %d bytes; sending raw body to MD"
              % (status, ctype, charset, len(body)))
        # Raw send for stage-0 ECHO/RXCOUNT style tests.  Bytes
        # 0x00..0x03 would be eaten as MD mode commands by the
        # stage-0 ROM, so they are escaped the same way as GET.
        self.send(escape_body(body))
        print("[bridge] sent")

    def run(self):
        threading.Thread(target=self.rx_thread, daemon=True).start()
        self.print_help()
        print("mode: %s" % self.mode)
        try:
            import msvcrt  # Windows console keys
            have_msvcrt = True
        except ImportError:
            have_msvcrt = False
        while not self.stop_flag.is_set():
            if have_msvcrt:
                if msvcrt.kbhit():
                    ch = msvcrt.getwch()
                    if ch in ("\x00", "\xe0"):
                        msvcrt.getwch()  # swallow function-key code
                    elif ch == "\x03":
                        break
                    else:
                        self.console_key(ch)
            else:
                # Non-Windows fallback (development/testing only):
                # read whole lines, first character is the key.
                line = sys.stdin.readline()
                if not line:
                    break
                if line.strip():
                    self.console_key(line.strip()[0])
            if self.mode == "txblast":
                buf = bytes(0x41 + (self.tx_seq + i) % 26
                            for i in range(512))
                self.tx_seq = (self.tx_seq + 512) % 26
                self.send(buf)
            now = time.time()
            if now >= self._report_at:
                self._report_at = now + 1.0
                if self.mode == "rxmeasure":
                    print("RX %d B/s (total %d, err %d)"
                          % (self.rx_total - self._report_rx,
                             self.rx_total, self.err_total))
                elif self.mode == "txblast":
                    print("TX %d B/s queued (total %d)"
                          % (self.tx_total - self._report_tx,
                             self.tx_total))
                self._report_rx = self.rx_total
                self._report_tx = self.tx_total
            time.sleep(0.01)
        self.stop_flag.set()


# ----------------------------------------------------------------------
# Self-test (no hardware, no network beyond a data: URL)
# ----------------------------------------------------------------------
def self_test():
    # Escape round-trip, including the dangerous sequences.
    sample = bytes(range(256)) + b"+\xd4\x00\x01\x02\x03\x1b+"
    esc = escape_body(sample)
    assert b"+\xd4" not in esc, "ED command header leaked"
    assert all(b > 3 for b in esc), "mode byte leaked"
    assert unescape_body(esc) == sample, "escape round-trip failed"
    print("escape: OK (%d -> %d bytes)" % (len(sample), len(esc)))

    # Fetch via data: URL (stdlib only, no network).
    status, ctype, charset, body = fetch(
        "data:text/html;charset=utf-8,<title>T</title>hello")
    assert status == 200 and b"hello" in body, (status, body)
    print("fetch(data:): OK %d %s %s %d bytes"
          % (status, ctype, charset, len(body)))

    # Strip script/style.
    status, ctype, charset, body = fetch(
        "data:text/html,<p>keep</p><script>drop()</script>"
        "<style>.x{}</style>", strip=True)
    assert b"keep" in body and b"drop" not in body and b"<p>" not in body, body
    print("strip: OK %r" % body)

    # URL normalization: mai typo + missing scheme.
    u, note = normalize_url("https://mai.cc.jp")
    assert u == "https://mai.co.jp/" and note, (u, note)
    u, note = normalize_url("example.com/")
    assert u == "https://example.com/" and note, (u, note)
    u, note = normalize_url("https://example.com/")
    assert u == "https://example.com/" and note is None, (u, note)
    u, note = normalize_url("https://www.baboo.net]")
    assert u == "https://www.baboo.net/" and note, (u, note)
    u, note = normalize_url("https://baboo.boo.net")
    assert u == "https://www.baboo.net/" and note, (u, note)
    u, note = normalize_url("http://[::1]/")
    assert u == "http://[::1]/" and note is None, (u, note)
    print("normalize_url: OK (mai/baboo typos, stray ])")

    # Japanese conversion (V6): Shift_JIS / UTF-8 / EUC-JP
    # pages, with and without a declared charset, must all
    # come out as Shift_JIS the ROM can display.
    jp = "日本語表示テスト。浜松駅、あいうえお漢字カタカナ"
    for enc, cs in (("cp932", "shift_jis"), ("utf-8", "utf-8"),
                    ("euc_jp", "euc-jp"), ("cp932", "-"),
                    ("utf-8", "-"), ("euc_jp", "-")):
        raw = ("<html><body><p>%s</p></body></html>" % jp).encode(enc)
        out = html_to_text(raw, cs)
        assert out.decode("cp932").strip() == jp, (enc, cs, out)
    # <meta charset> wins over a missing/wrong header.
    raw = ('<html><head><meta charset="Shift_JIS"></head>'
           "<body>%s</body></html>" % jp).encode("cp932")
    assert html_to_text(raw, "utf-8").decode("cp932").strip() == jp
    raw = ('<html><head><meta http-equiv="Content-Type" '
           'content="text/html; charset=euc-jp"></head>'
           "<body>%s</body></html>" % jp).encode("euc_jp")
    assert html_to_text(raw, "-").decode("cp932").strip() == jp
    # Halfwidth kana survives; non-JIS becomes '?'.
    out = encode_sjis("ｱｲｳ ABC 😀")
    assert out.decode("cp932") == "ｱｲｳ ABC ?", out
    print("japanese: OK (SJIS/UTF-8/EUC-JP/meta -> Shift_JIS)")


    # Layout conversion (V7): headings, centre alignment,
    # list indent, clickable absolute link, image record.
    page_html = ("<html><head><title>題名</title></head><body>"
                 "<h1>見出し</h1><p align=center>中央の文</p>"
                 "<ul><li>項目ひとつ</li></ul>"
                 "<p><a href=\"/next\">次のページ</a></p>"
                 "<p align=center><img src=\"pic.png\" "
                 "alt=\"写真\"></p></body></html>")
    try:
        from PIL import Image as _Im
        _buf = io.BytesIO()
        _Im.new("RGB", (64, 32), (200, 30, 30)).save(
            _buf, "PNG")
        _png = _buf.getvalue()
        _have_pil = True
    except ImportError:
        _png = b""
        _have_pil = False
    out = html_to_layout(page_html.encode("utf-8"), "utf-8",
                         "https://example.com/dir/page.html",
                         image_fetcher=lambda src: _png)
    assert b"\x01H" + "題名".encode("cp932") in out, out[:200]
    assert b"\x01H" + "見出し".encode("cp932") in out
    assert b"\x02https://example.com/next\x03" in out, out
    assert "・ 項目ひとつ".encode("cp932") in out
    # Centre line is padded.
    _lines = out.split(b"\n")
    assert any(ln.startswith(b"\x010" + b" " * 10) and
               "中央の文".encode("cp932") in ln
               for ln in _lines), _lines
    if _have_pil:
        _i = out.index(b"\x05")
        _w, _h = out[_i + 1], out[_i + 2]
        assert (_w, _h) == (8, 4), (_w, _h)
        # palette 32B + tiles w*h*32B + 0x06 + alt
        assert out[_i + 3 + 32 + _w * _h * 32] == 0x06
        assert "写真".encode("cp932") in out
        print("layout+image: OK (%d bytes, image %dx%d tiles)"
              % (len(out), _w, _h))
    else:
        assert "[画像: 写真]".encode("cp932") in out
        print("layout: OK (Pillow absent, alt placeholder)")

    # V9/V10 regression (baboo.net DONE 31B, title only):
    # void <input>s must not stick skip mode, and the
    # whole body inside one <form> must still render.
    # Real baboo.net structure (V10): the WHOLE body
    # sits inside one <form>...</form>, title image
    # carries an image-map menu, categories follow.
    baboo = ("<html><head><title>Baboo! JAPAN : "
             "トップページ</title></head><body>"
             "<form action=\"search.cgi\" method=POST>"
             "<div align=center><table><tr><td>"
             "<img alt=\"メニュー\" src=\"gif/baboo5a.gif\" "
             "usemap=\"#TitleClickableMap\"></div>"
             "<map name=TitleClickableMap>"
             "<area alt=\"NEW\" href=\"new.cgi\" shape=poly>"
             "<area alt=\"BBS\" href=\"bbb/\" shape=poly>"
             "</map>"
             "<input type=text name=WORD size=30>"
             "<input type=hidden name=ROOT value=0>"
             "<input type=submit value=\"検索\">"
             "<a href=\"search.html\">検索オプション</a>"
             "<ul><li><a href=\"japan.cgi?/soft/\">"
             "<b>ソフトウェア</b></a><br>"
             "<a href=\"japan.cgi?/soft/tool/\">ツール</a>, "
             "音楽, ゲーム"
             "<li><a href=\"japan.cgi?/art/\">アート</a></ul>"
             "<embed src=x>"
             "</form></body></html>")
    out = html_to_layout(baboo.encode("cp932"), "shift_jis",
                         "https://www.baboo.net/",
                         image_fetcher=lambda src: b"")
    assert len(out) > 31, out
    assert "ソフトウェア".encode("cp932") in out, out
    assert b"japan.cgi?/soft/" in out, out
    assert "アート".encode("cp932") in out, out
    # Image inside the form is present (placeholder here:
    # fetcher returns no bytes) and map menu is clickable.
    assert "[画像: メニュー]".encode("cp932") in out, out
    assert b"\x02https://www.baboo.net/new.cgi\x03" in out, out
    assert "[NEW]".encode("cp932") in out, out
    assert "[BBS]".encode("cp932") in out, out
    assert "[検索]".encode("cp932") in out, out
    print("baboo whole-body-form regression: OK (%d bytes)"
          % len(out))

    # Service protocol over the mock transport, with ACKs.
    mock = MockTransport()
    bridge = Bridge(mock, ack=True, chunk=16, burst=0, pace=0)
    bridge.mode = "service"
    t = threading.Thread(target=bridge.rx_thread, daemon=True)
    t.start()
    mock.feed(b"HELLO MD-BROWSER-STAGE1\nPING\nSTATUS\n")
    time.sleep(0.3)
    assert b"HELLO BRIDGE V12\n" in mock.to_md, mock.to_md
    assert b"PONG\n" in mock.to_md, mock.to_md
    assert b"STATUS ONLINE WINDOWS\n" in mock.to_md, mock.to_md
    print("service PING/STATUS: OK")

    mock.to_md.clear()
    mock.feed(b"GET data:text/plain,ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789\n")
    deadline = time.time() + 10
    while time.time() < deadline:
        # Answer every CHUNK with an ACK, like the future MD ROM.
        if mock.to_md.count(b"CHUNK ") > mock.to_md.count(b"ACK-SENT"):
            seq = mock.to_md.count(b"ACK-SENT")
            mock.feed(b"ACK %d\n" % seq)
            mock.to_md += b"ACK-SENT"  # local bookkeeping only
        if b"END 39\n" in mock.to_md:
            break
        time.sleep(0.05)
    wire = bytes(mock.to_md).replace(b"ACK-SENT", b"")
    assert wire.startswith(b"HDR 200 39 text/plain"), wire[:80]
    assert crc_line(wire.split(b"\n")[0].decode().rsplit(" *",1)[0]).encode() == wire.split(b"\n")[0]
    # Reassemble the chunked body.
    pos = wire.index(b"\n") + 1
    got = bytearray()
    while True:
        eol = wire.index(b"\n", pos)
        head = wire[pos:eol].decode()
        pos = eol + 1
        if head.startswith("END"):
            break
        assert head.startswith("CHUNK "), head
        fields = head.split()
        n = int(fields[2])
        assert crc16(wire[pos:pos + n]) == int(fields[3], 16)
        got += unescape_body(wire[pos:pos + n])
        pos += n
    assert bytes(got) == b"\x010ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789\n", got
    print("service GET + CHUNK/ACK: OK (%d wire bytes)" % len(wire))

    # V9: duplicate GET while a fetch is in flight is
    # ignored; a different URL queues latest-only.
    bridge.get_busy_url = "https://www.baboo.net"
    before = bytes(mock.to_md)
    bridge.handle_get("https://www.baboo.net")
    assert bytes(mock.to_md) == before
    bridge.handle_get("https://example.com/")
    assert bridge.get_pending_url == "https://example.com/"
    bridge.get_busy_url = None
    bridge.get_pending_url = None
    print("duplicate GET single-flight: OK")
    # V12: EXT HELLO token echoed; no-images layout
    mock2 = MockTransport()
    b2 = Bridge(mock2, ext=True, no_images=True)
    b2.handle_command_line(b"HELLO MD-BROWSER-STAGE2-FIX5 EXT")
    assert b"HELLO BRIDGE V12 EXT\n" in mock2.to_md, mock2.to_md
    body = html_to_layout(
        b"<html><body><p>hi</p>"
        b"<img src='x.png' alt='pic'></body></html>",
        "utf-8", "https://example.com/", images=False,
        image_fetcher=lambda src: b"")
    assert b"\x05" not in body and "pic".encode() in body, body
    print("V12 EXT hello + no-images: OK")
    bridge.stop_flag.set()
    print("SELF-TEST PASS")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="MD browser Pico-W-role bridge for Windows")
    ap.add_argument("--port", help="COM port of the EverDrive X7, e.g. COM5")
    ap.add_argument("--tcp-listen", metavar="[HOST:]PORT",
                    help="listen for patched BlastEm X7 UART instead "
                         "of a COM port, e.g. --tcp-listen 14009")
    ap.add_argument("--baud", type=int, default=None,
                    help="serial baud (default 115200, "
                         "4800 with --ext)")
    ap.add_argument("--list", action="store_true",
                    help="list serial ports and exit")
    ap.add_argument("--service", action="store_true",
                    help="start in service mode (default in V4)")
    ap.add_argument("--monitor", action="store_true",
                    help="start in stage-0 monitor mode instead")
    ap.add_argument("--no-ack", action="store_true",
                    help="do not wait for ACK after each CHUNK")
    ap.add_argument("--assert-dtr-rts", action="store_true",
                    help="assert DTR/RTS (v1 behaviour; default off)")
    ap.add_argument("--strict-ssl", action="store_true",
                    help="never fall back to unverified TLS "
                         "(default: fallback only on CA verify "
                         "failure, with a warning)")
    ap.add_argument("--raw", action="store_true",
                    help="send raw HTML instead of converted text")
    ap.add_argument("--chunk", type=int, default=None,
                    help="GET chunk size in bytes "
                         "(default 256, 128 with --ext)")
    ap.add_argument("--ext", action="store_true",
                    help="IO Port EXT serial cable instead of "
                         "EverDrive X7 USB: 4800 bps, chunk "
                         "128 (ROM shows LINK:EXT V12)")
    ap.add_argument("--no-images", action="store_true",
                    help="skip image conversion (alt text "
                         "only); recommended on EXT")
    ap.add_argument("--burst", type=int, default=None,
                    help="paced burst size to MD (default 32, 0=off)")
    ap.add_argument("--pace-ms", type=float, default=2.0,
                    help="delay between bursts in ms (default 2)")
    ap.add_argument("--self-test", action="store_true",
                    help="run offline self-test and exit")
    args = ap.parse_args(argv)

    # Resolve transport-dependent defaults.
    if args.baud is None:
        args.baud = 4800 if args.ext else 115200
    if args.chunk is None:
        args.chunk = 128 if args.ext else 256
    if args.burst is None:
        # EXT: the 4800 bps UART paces bytes itself.
        args.burst = 0 if args.ext else 32
    if args.ext and args.tcp_listen:
        print("--ext is for a serial EXT cable; "
              "it cannot combine with --tcp-listen")
        return 2
    if args.self_test:
        return self_test()
    if args.list:
        for p in list_ports():
            print("%s\t%s\tVID:PID=%s" % (p.device, p.description, p.hwid))
        return 0

    if args.tcp_listen:
        spec = args.tcp_listen
        if ":" not in spec:
            spec = "127.0.0.1:" + spec
        transport = TcpTransport(spec)
        bridge = Bridge(transport, ack=not args.no_ack,
                        strip=not args.raw, chunk=args.chunk,
                        burst=args.burst, pace=args.pace_ms / 1000.0,
                        strict_ssl=args.strict_ssl,
                        ext=args.ext, no_images=args.no_images)
        bridge.mode = "monitor" if args.monitor else "service"
        try:
            bridge.run()
        except KeyboardInterrupt:
            pass
        finally:
            transport.close()
        return 0

    port = args.port
    if not port:
        ports = list_ports()
        if len(ports) == 1:
            port = ports[0].device
            print("using only serial port: %s (%s)"
                  % (port, ports[0].description))
        else:
            print("serial ports found:")
            for p in ports:
                print("  %s\t%s\t%s" % (p.device, p.description, p.hwid))
            print("specify one with --port COMx")
            return 2

    # Validate the port name against the enumerated
    # list so a typo (CPM9 for COM9) is a suggestion,
    # not a traceback.
    try:
        known = [p.device for p in list_ports()]
    except SystemExit:
        known = []
    if known and port not in known:
        import difflib
        near = difflib.get_close_matches(
            port.upper(), [k.upper() for k in known],
            n=1, cutoff=0.5)
        print("port %s not found. Available: %s"
              % (port, ", ".join(known)))
        if near:
            print("did you mean %s?" % near[0])
        return 2
    if args.ext:
        print("[bridge] EXT mode: 4800 bps 8N1, chunk %d, "
              "images %s" % (args.chunk,
                             "off" if args.no_images else "on"))
    print("opening %s at %d baud..." % (port, args.baud))
    transport = SerialTransport(port, args.baud,
                                assert_dtr_rts=args.assert_dtr_rts)
    bridge = Bridge(transport, ack=not args.no_ack, strip=not args.raw,
                    chunk=args.chunk, burst=args.burst,
                    pace=args.pace_ms / 1000.0,
                    strict_ssl=args.strict_ssl,
                    ext=args.ext, no_images=args.no_images)
    # V4 defaults to service mode for the stage1 ROM;
    # press m for the stage-0 monitor console.
    bridge.mode = "monitor" if args.monitor else "service"
    try:
        bridge.run()
    except KeyboardInterrupt:
        pass
    finally:
        transport.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
