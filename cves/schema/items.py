"""物品栈编解码（按协议分三代：1.16.100 旧结构 / 1.16.210+ 新结构 / 1.26.40+ ItemV4）。"""
from ..primitives import Reader, Writer

# 1.16.210+ Item.extra 的空内容：has_nbt=0、can_place_on 0 项、can_destroy 0 项
_EMPTY_EXTRA = b"\x00\x00" + b"\x00" * 8


def _decode_extra(r: Reader) -> bytes:
    """把 Item.extra 按长度前缀整段读出来，原样保留给目标版本。"""
    n = r.uvarint()
    return r.bytes(n)


def _encode_extra(w: Writer, extra) -> None:
    if extra is None:
        extra = _EMPTY_EXTRA
    w.uvarint(len(extra))
    w.bytes(extra)


def item_decode(r: Reader, ver: int) -> dict:
    if ver >= 2168:
        # 1.26.40（2168）起 ItemV4：i16 网络ID + u16 数量 + varint 元数据 + has_stack_id
        # + 可选 stack id + varint 方块运行时ID + 长度前缀 extra。
        network_id = r.i16()
        count = r.u16()
        meta = r.varint()
        has_stack = r.bool()
        stack_id = r.varint() if has_stack else 0
        block_runtime = r.uvarint()
        # ItemV4 的 extra 无论 network_id 是不是 0 都带长度前缀（proto 里 network_id ?
        # 只是按盾牌 ID 切换 extra 结构，默认分支始终存在）。
        extra = _decode_extra(r)
        return {"id": network_id, "count": count, "damage": meta, "nbt": extra,
                "block_runtime": block_runtime, "stack_id": stack_id,
                "can_place": [], "can_destroy": []}
    if ver >= 428:
        # 1.16.210–1.21.90 Item：network_id zigzag32；非空时带 count/metadata/has_stack_id/
        # stack_id/block_runtime_id，后面是一段长度前缀的 extra（NBT 与可放置/破坏列表）。
        rid = r.varint()
        if rid == 0:
            return {"id": 0}
        count = r.u16()
        meta = r.varint()
        has_stack = r.bool()
        stack_id = r.varint() if has_stack else 0
        block_runtime = r.varint()
        extra = _decode_extra(r)
        return {"id": rid, "count": count, "damage": meta, "nbt": extra,
                "block_runtime": block_runtime, "stack_id": stack_id,
                "can_place": [], "can_destroy": []}
    # 1.16.100 及以下：auxiliary_value（低 8 位数量 + 高 8 位 damage）加独立 NBT。
    rid = r.varint()
    if rid == 0:
        return {"id": 0}
    aux = r.varint()
    damage = aux >> 8
    if damage == 32767:
        damage = -1
    count = aux & 0xFF
    nbt_len = r.i16()
    nbt = r.bytes(nbt_len) if nbt_len > 0 else b""
    can_place = r.array("string")
    can_destroy = r.array("string")
    return {"id": rid, "damage": damage, "count": count, "nbt": nbt,
            "can_place": can_place, "can_destroy": can_destroy}


def item_encode(w: Writer, o: dict, ver: int) -> None:
    rid = int(o.get("id", 0) or 0)
    if ver >= 2168:
        w.i16(rid)
        w.u16(o.get("count", 1) & 0xFFFF)
        w.varint(o.get("damage", 0))
        w.bool(False)
        w.uvarint(0)                    # block_runtime_id
        _encode_extra(w, o.get("nbt"))
        return
    if ver >= 428:
        w.varint(rid)
        if rid == 0:
            return
        w.u16(o.get("count", 1) & 0xFFFF)
        w.varint(o.get("damage", 0))
        w.bool(False)                   # has_stack_id
        w.varint(0)                     # block_runtime_id
        _encode_extra(w, o.get("nbt"))
        return
    w.varint(rid)
    if rid == 0:
        return
    damage = o.get("damage", 0)
    w.varint(((damage & 0xFFFF) << 8) | (o.get("count", 1) & 0xFF))
    nbt = o.get("nbt", b"")
    if not isinstance(nbt, (bytes, bytearray)):
        nbt = b""
    w.i16(len(nbt))
    if nbt:
        w.bytes(nbt)
    w.array(w.string, list(o.get("can_place", [])))
    w.array(w.string, list(o.get("can_destroy", [])))


def item_to_ir(o: dict):
    """现有物品字典 -> IR Item（容错取键）。"""
    from .ir import Item
    if not o:
        return None
    return Item(
        name=o.get("name") or str(o.get("id", 0)),
        count=o.get("count", 1),
        damage=o.get("damage", 0),
        nbt=o.get("nbt"),
    )


def item_from_ir(item, ver: int) -> dict:
    """IR Item -> 各版本物品字典。"""
    if item is None:
        return {"id": 0, "count": 0, "damage": 0, "nbt": None}
    return {"id": item.name, "count": item.count, "damage": item.damage, "nbt": item.nbt}
