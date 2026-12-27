#!/usr/bin/env python3
"""Patch a kernel module so the kernel can load it without symbol exports.

Why: Samsung does not export some of its symbols (security_*, sidtab_*,
avc_*, avtab_*, commit_creds, ...). ksud solves this by resolving the
undefined symbols from /proc/kallsyms before calling init_module. This
script does the same, but offline:

  * every UNDEF symbol gets its address from kallsyms and becomes SHN_ABS;
  * the __versions section is emptied so the kernel does not check CRCs
    (ours come from the GKI kdir, not from this kernel).

After that a plain `insmod` can load it.
"""
import struct
import sys

SHN_ABS = 0xFFF1
SHT_SYMTAB = 2
SHT_STRTAB = 3


def load_kallsyms(path):
    table = {}
    with open(path, "r", errors="ignore") as f:
        for line in f:
            parts = line.split()
            if len(parts) < 3:
                continue
            addr, _typ, name = parts[0], parts[1], parts[2]
            if name in table:
                continue          # first hit = global symbol
            try:
                table[name] = int(addr, 16)
            except ValueError:
                pass
    return table


def patch(ko_path, kallsyms_path, out_path):
    data = bytearray(open(ko_path, "rb").read())
    if data[:4] != b"\x7fELF" or data[4] != 2:
        sys.exit("not an ELF64 file")

    e_shoff = struct.unpack_from("<Q", data, 0x28)[0]
    e_shentsize = struct.unpack_from("<H", data, 0x3A)[0]
    e_shnum = struct.unpack_from("<H", data, 0x3C)[0]
    e_shstrndx = struct.unpack_from("<H", data, 0x3E)[0]

    def sh(i):
        off = e_shoff + i * e_shentsize
        name, typ, flags, addr, offset, size, link, info, align, entsize = \
            struct.unpack_from("<IIQQQQIIQQ", data, off)
        return dict(idx=i, off=off, name=name, type=typ, addr=addr,
                    offset=offset, size=size, link=link, info=info,
                    entsize=entsize)

    sections = [sh(i) for i in range(e_shnum)]
    shstr = sections[e_shstrndx]
    shstrtab = data[shstr["offset"]:shstr["offset"] + shstr["size"]]

    def sec_name(s):
        end = shstrtab.find(b"\0", s["name"])
        return shstrtab[s["name"]:end].decode(errors="ignore")

    syms = load_kallsyms(kallsyms_path)

    resolved = miss = 0
    for s in sections:
        name = sec_name(s)
        if s["type"] == SHT_SYMTAB:
            strtab = sections[s["link"]]
            strings = data[strtab["offset"]:strtab["offset"] + strtab["size"]]
            n = s["size"] // 24
            for i in range(n):
                off = s["offset"] + i * 24
                st_name, st_info, st_other, st_shndx, st_value, st_size = \
                    struct.unpack_from("<IBBHQQ", data, off)
                if st_shndx != 0:          # not undefined
                    continue
                end = strings.find(b"\0", st_name)
                symname = strings[st_name:end].decode(errors="ignore")
                if not symname:
                    continue
                addr = syms.get(symname)
                if not addr:
                    print(f"  MISSING in kallsyms: {symname}")
                    miss += 1
                    continue
                struct.pack_into("<IBBHQQ", data, off,
                                 st_name, st_info, st_other, SHN_ABS, addr, st_size)
                resolved += 1
        elif name == "__versions":
            # empty it: no CRC check
            struct.pack_into("<Q", data, s["off"] + 32, 0)   # sh_size = 0
            print("  __versions cleared")

    open(out_path, "wb").write(data)
    print(f"resolved: {resolved}, missing: {miss} -> {out_path}")
    return miss


if __name__ == "__main__":
    miss = patch(sys.argv[1], sys.argv[2], sys.argv[3])
    sys.exit(1 if miss else 0)
