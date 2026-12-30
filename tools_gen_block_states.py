"""从 IdotClub/BedrockData 的 canonical_block_states.nbt 生成各协议默认方块状态表。

canonical_block_states.nbt 是 varint NBT：一串无名 TAG_Compound，顺序即运行时 state id。
每项形如 {name: "minecraft:stone", states: {...}, version: ...}。
这里只取每个方块名第一次出现的 state id（默认状态），生成 name -> state_id 表。
"""
import json
import struct
import sys
from pathlib import Path


class R:
    def __init__(self, b):
        self.b = b
        self.i = 0

    def u8(self):
        v = self.b[self.i]
        self.i += 1
        return v

    def varint(self):
        v = 0
        sh = 0
        while True:
            x = self.u8()
            v |= (x & 0x7F) << sh
            if not x & 0x80:
                return v
            sh += 7

    def string(self):
        n = self.varint()
        v = self.b[self.i:self.i + n].decode("utf8", "replace")
        self.i += n
        return v

    def tag(self, t):
        if t in (1, 2, 3, 4):
            return self.varint()
        if t == 5:
            v = struct.unpack_from("<f", self.b, self.i)[0]; self.i += 4; return v
        if t == 6:
            v = struct.unpack_from("<d", self.b, self.i)[0]; self.i += 8; return v
        if t == 7:
            n = self.varint(); v = self.b[self.i:self.i + n]; self.i += n; return v
        if t == 8:
            return self.string()
        if t == 9:
            et = self.u8(); n = self.varint(); return [self.tag(et) for _ in range(n)]
        if t == 10:
            d = {}
            while True:
                tt = self.u8()
                if tt == 0:
                    return d
                nm = self.string()
                d[nm] = self.tag(tt)
        if t in (11, 12):
            n = self.varint(); return [self.varint() for _ in range(n)]
        raise ValueError("tag %d at %d" % (t, self.i))


def load_names(path):
    b = path.read_bytes()
    r = R(b)
    names = []
    while r.i < len(b):
        t = r.u8()
        if t != 10:
            raise ValueError("expected compound at %d" % r.i)
        if r.string() != "":
            raise ValueError("root compound must be unnamed")
        d = r.tag(10)
        names.append(str(d["name"]).split(":")[-1])
    return names


def main(data_root, out_root, versions):
    data_root = Path(data_root)
    out_root = Path(out_root)
    out_root.mkdir(parents=True, exist_ok=True)
    avail = sorted(int(p.name[1:]) for p in data_root.iterdir()
                   if p.is_dir() and p.name.startswith("v") and p.name[1:].isdigit()
                   and (p / "canonical_block_states.nbt").exists())
    for ver in versions:
        src = max(v for v in avail if v <= ver)
        names = load_names(data_root / ("v%d" % src) / "canonical_block_states.nbt")
        table = {}
        for sid, name in enumerate(names):
            table.setdefault(name, sid)
        (out_root / ("v%d.json" % ver)).write_text(
            json.dumps(table, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
        print("v%d <- v%d  %d states, %d names" % (ver, src, len(names), len(table)))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], [int(x) for x in sys.argv[3:]])
