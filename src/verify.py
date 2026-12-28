#!/usr/bin/env python3
"""Stage2 ROM shape check against the hardware-proven FUZIX ROM."""
import struct, sys, hashlib
p = sys.argv[1]
d = open(p, 'rb').read()
assert d[0x100:0x108] == b'SEGA SSF', d[0x100:0x110]
sp, entry = struct.unpack_from('>II', d, 0)
assert sp == 0x00FFE000, hex(sp)
assert entry == 0x1D4, hex(entry)
expect = bytes.fromhex('474d2058585858585858582d585800004a20202020202020202020202020202000000000001fffff00380000003fffff5241e02000200000003fffff000000000000000020204520202020202020202020202020')
assert d[0x180:0x1D4] == expect, d[0x180:0x1D4].hex()
assert b'STAGE2' in d[0x120:0x180]
assert b'HELLO MD-BROWSER-STAGE2-FIX6' in d
assert b'about:home' in d
assert b'BRIDGE V12' in d
assert b'mai.co.jp (click me)' in d
# fix4: Misaki Japanese font embedded (>64 KB ROM) and
# the about:home Shift_JIS sample is present.
assert len(d) > 65536, len(d)
assert "日本語表示テスト".encode("cp932") in d
assert b"\x02https://mai.co.jp/\x03" in d  # clickable link
assert b"\x05\x10\x08" in d  # embedded about image 16x8 tiles
print(f"{p}: {len(d)} bytes entry=0x{entry:x} sp=0x{sp:x} "
      f"sha256={hashlib.sha256(d).hexdigest()}")

# fix5 dual link: EXT serial registers + F-key modes in ROM
for addr in (0xA1001B, 0xA1001D, 0xA1001F, 0xA130E3):
    assert addr.to_bytes(4, "big") in d, hex(addr)
assert b"LINK EXT ONLY" in d and b"LINK ED ONLY" in d
