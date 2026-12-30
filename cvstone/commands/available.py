"""AvailableCommandsPacket 的 1.26 -> 各协议版本转换。

协议在 1.17.10 把命令 flags 从 u8 改成 lu16，1.20.10 加入链式命令字段，
1.21.130 去掉 _enum_type 并把 permission 从 u8 改成字符串；这里统一解码成
Python 结构后按目标版本重建，不保留任何旧协议写死的命令表。
"""
from ..primitives import Reader, Writer

# 源端（1.26.60，协议 2225）的 value_type 编号 -> 语义名
SRC_VALUE_TYPES = {
    1: "int", 3: "float", 4: "value", 5: "wildcard_int", 6: "operator",
    7: "command_operator", 8: "target", 10: "wildcard_target", 17: "file_path",
    23: "integer_range", 43: "equipment_slots", 44: "string", 52: "block_position",
    53: "position", 55: "message", 58: "raw_text", 62: "json", 71: "block_states",
    75: "command",
}

# 各版本段的 value_type 映射（与 minecraft-data 的 bedrock proto.yml 对应）
_GROUP_422 = {"int": 1, "float": 2, "value": 3, "wildcard_int": 4, "operator": 5,
              "target": 6, "file_path": 14, "string": 29, "position": 37,
              "message": 41, "raw_text": 43, "json": 46, "command": 53}
_GROUP_428 = {"int": 1, "float": 2, "value": 3, "wildcard_int": 4, "operator": 5,
              "target": 6, "file_path": 16, "string": 32, "position": 40,
              "message": 44, "raw_text": 46, "json": 50, "command": 63}
_GROUP_503 = {"int": 1, "float": 2, "value": 3, "wildcard_int": 4, "operator": 5,
              "target": 7, "wildcard_target": 9, "file_path": 16, "string": 38,
              "block_position": 46, "position": 47, "message": 50, "raw_text": 52,
              "json": 56, "command": 69}
_GROUP_527 = {"int": 1, "float": 3, "value": 4, "wildcard_int": 5, "operator": 6,
              "command_operator": 7, "target": 8, "wildcard_target": 10,
              "file_path": 17, "integer_range": 23, "equipment_slots": 38,
              "string": 39, "block_position": 47, "position": 48, "message": 51,
              "raw_text": 53, "json": 57, "block_states": 67, "command": 70}
_GROUP_582 = {"int": 1, "float": 3, "value": 4, "wildcard_int": 5, "operator": 6,
              "command_operator": 7, "target": 8, "wildcard_target": 10,
              "file_path": 17, "integer_range": 23, "equipment_slots": 43,
              "string": 44, "block_position": 52, "position": 53, "message": 55,
              "raw_text": 58, "json": 62, "block_states": 71, "command": 74}
_GROUP_975 = dict(_GROUP_582, command=75)

_FALLBACK_TYPE = {
    "command_operator": "operator", "wildcard_target": "target",
    "integer_range": "int", "equipment_slots": "string",
    "block_states": "string", "wildcard": "wildcard_target",
}

PERMISSION_TO_ID = {"normal": 0, "operator": 1, "automation": 2, "host": 3, "owner": 4, "internal": 5}
ID_TO_PERMISSION = {v: k for k, v in PERMISSION_TO_ID.items()}


def _value_table(ver: int) -> dict:
    if ver < 428: return _GROUP_422
    if ver < 503: return _GROUP_428
    if ver < 527: return _GROUP_503
    if ver < 582: return _GROUP_527
    if ver < 975: return _GROUP_582
    return _GROUP_975


def _normalize_src_value_type(raw: int, src_ver: int) -> int:
    """把低版本源端的 value_type 编号归一化成 1.26 语义编号。

    旧协议（422/428/503/527 段）的编号表和 1.26 不同，例如 string 在 422 是 29、
    在 1.26 是 44。先把源端编号还原成语义名，再落到 1.26 编号，后续统一按语义映射。
    """
    rev = {v: k for k, v in _value_table(src_ver).items()}
    semantic = rev.get(raw)
    if semantic is None:
        return raw
    return _GROUP_975.get(semantic, raw)


def _enum_fmt(values_len: int) -> str:
    if values_len <= 0x100: return "byte"
    if values_len <= 0x10000: return "short"
    return "int"


def _read_sized(r: Reader, fmt: str) -> int:
    return r.u8() if fmt == "byte" else (r.u16() if fmt == "short" else r.u32())


def _write_sized(w: Writer, fmt: str, v: int) -> None:
    if fmt == "byte": w.u8(v)
    elif fmt == "short": w.u16(v)
    else: w.u32(v)


def decode_available_commands(r: Reader, src_ver: int = 2225) -> dict:
    values_len = r.uvarint()
    enum_values = [r.string() for _ in range(values_len)]
    chained_values = []
    chained_subcommands = []
    if src_ver >= 594:
        chained_values = [r.string() for _ in range(r.uvarint())]
        suffixes = [r.string() for _ in range(r.uvarint())]
    else:
        suffixes = [r.string() for _ in range(r.uvarint())]
    fmt = _enum_fmt(values_len) if src_ver < 898 else "int"
    enums = []
    for _ in range(r.uvarint()):
        name = r.string()
        vals = [_read_sized(r, fmt) for _ in range(r.uvarint())]
        enums.append({"name": name, "values": vals})
    if src_ver >= 594:
        for _ in range(r.uvarint()):
            name = r.string()
            pairs = []
            for _ in range(r.uvarint()):
                if src_ver >= 898:
                    pairs.append((r.uvarint(), r.uvarint()))
                else:
                    pairs.append((r.u16(), r.u16()))
            chained_subcommands.append({"name": name, "values": pairs})
    commands = []
    for _ in range(r.uvarint()):
        c = {
            "name": r.string(), "description": r.string(), "flags": r.u16() if src_ver >= 448 else r.u8(),
            "permission": r.string() if src_ver >= 898 else ID_TO_PERMISSION.get(r.u8(), "normal"),
            "alias": r.i32(),
        }
        c["chained_offsets"] = [r.u32() if src_ver >= 898 else r.u16() for _ in range(r.uvarint())] if src_ver >= 594 else []
        overloads = []
        for _ in range(r.uvarint()):
            chaining = r.bool() if src_ver >= 594 else False
            params = []
            for _ in range(r.uvarint()):
                params.append({
                    "name": r.string(),
                    "value_type": _normalize_src_value_type(r.u16(), src_ver),
                    "enum_type": r.u16(),
                    "optional": r.bool(), "options": r.u8(),
                })
            overloads.append({"chaining": chaining, "params": params})
        c["overloads"] = overloads
        commands.append(c)
    dynamic_enums = [{"name": r.string(), "values": [r.string() for _ in range(r.uvarint())]} for _ in range(r.uvarint())]
    constraints = []
    for _ in range(r.uvarint()):
        constraints.append({
            "value_index": r.i32(), "enum_index": r.i32(),
            "constraints": [r.u8() for _ in range(r.uvarint())],
        })
    return {
        "values_len": values_len, "enum_values": enum_values, "chained_values": chained_values,
        "suffixes": suffixes, "enums": enums, "chained_subcommands": chained_subcommands,
        "commands": commands, "dynamic_enums": dynamic_enums, "constraints": constraints,
    }


def encode_available_commands(w: Writer, o: dict, dst_ver: int) -> None:
    values_len = int(o.get("values_len", len(o.get("enum_values", []))))
    w.uvarint(values_len)
    for s in o.get("enum_values", []): w.string(s)
    has_chained = dst_ver >= 594
    if has_chained:
        chained_values = o.get("chained_values", [])
        w.uvarint(len(chained_values))
        for s in chained_values: w.string(s)
    suffixes = o.get("suffixes", [])
    w.uvarint(len(suffixes))
    for s in suffixes: w.string(s)
    fmt = _enum_fmt(values_len) if dst_ver < 898 else "int"
    enums = o.get("enums", [])
    w.uvarint(len(enums))
    for e in enums:
        w.string(e.get("name", ""))
        vals = e.get("values", [])
        w.uvarint(len(vals))
        for v in vals: _write_sized(w, fmt, int(v))
    if has_chained:
        chained = o.get("chained_subcommands", [])
        w.uvarint(len(chained))
        for sc in chained:
            w.string(sc.get("name", ""))
            pairs = sc.get("values", [])
            w.uvarint(len(pairs))
            for idx, val in pairs:
                if dst_ver >= 898:
                    w.uvarint(int(idx)); w.uvarint(int(val))
                else:
                    w.u16(int(idx) & 0xFFFF); w.u16(int(val) & 0xFFFF)
    vmap = _value_table(dst_ver)
    commands = o.get("commands", [])
    w.uvarint(len(commands))
    for c in commands:
        w.string(c.get("name", ""))
        w.string(c.get("description", ""))
        flags = int(c.get("flags", 0)) & 0xFFFF
        if dst_ver >= 448: w.u16(flags)
        else: w.u8(flags & 0xFF)
        if dst_ver >= 898:
            w.string(c.get("permission", "normal"))
        else:
            perm = c.get("permission", "normal")
            if isinstance(perm, str): perm = PERMISSION_TO_ID.get(perm, 0)
            w.u8(int(perm) & 0xFF)
        w.i32(int(c.get("alias", 0)))
        if has_chained:
            offs = c.get("chained_offsets", [])
            w.uvarint(len(offs))
            for off in offs:
                if dst_ver >= 898: w.u32(int(off))
                else: w.u16(int(off) & 0xFFFF)
        overloads = c.get("overloads", [])
        w.uvarint(len(overloads))
        for ov in overloads:
            if has_chained: w.bool(bool(ov.get("chaining", False)))
            params = ov.get("params", [])
            w.uvarint(len(params))
            for p in params:
                w.string(p.get("name", ""))
                src_id = int(p.get("value_type", 1))
                semantic = SRC_VALUE_TYPES.get(src_id)
                if semantic:
                    mapped = vmap.get(semantic)
                    while mapped is None and semantic in _FALLBACK_TYPE:
                        semantic = _FALLBACK_TYPE[semantic]
                        mapped = vmap.get(semantic)
                    if mapped is None:
                        mapped = vmap.get("string", 1)
                else:
                    # 新版服务端可能带旧协议表里没有的 value_type 编号，降级成 string，
                    # 避免把未知编号原样塞给旧客户端导致命令表整包被拒。
                    mapped = vmap.get("string", 1)
                w.u16(int(mapped) & 0xFFFF)
                w.u16(int(p.get("enum_type", 16)) & 0xFFFF)
                w.bool(bool(p.get("optional", False)))
                w.u8(int(p.get("options", 0)) & 0xFF)
    dyn = o.get("dynamic_enums", [])
    w.uvarint(len(dyn))
    for d in dyn:
        w.string(d.get("name", ""))
        vals = d.get("values", [])
        w.uvarint(len(vals))
        for s in vals: w.string(s)
    cons = o.get("constraints", [])
    w.uvarint(len(cons))
    for c in cons:
        w.i32(int(c.get("value_index", 0))); w.i32(int(c.get("enum_index", 0)))
        cs = c.get("constraints", [])
        w.uvarint(len(cs))
        for x in cs: w.u8(int(x) & 0xFF)


def available_commands_decode(r: Reader, ver: int):
    return decode_available_commands(r, ver)


def available_commands_encode(w: Writer, o: dict, ver: int):
    encode_available_commands(w, o, ver)
