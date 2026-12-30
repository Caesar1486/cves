"""区块包体转换：解码后的 LevelChunk 字典 -> 目标版本可用的字典。"""
from .subchunk import v8_to_v1, v8_to_v8_116, decode_v8, v8_remap
from ..primitives import Reader


def valid_v8_116(data: bytes, valid_states: set[int]) -> bool:
    """调色板里每个 state 都必须是 1.16 已知值；空/边缘区块常带 1.26 的裸 state。"""
    try:
        r = Reader(data)
        count = r.u8()
        for _ in range(count):
            layers, _ = decode_v8(r)
            for layer in layers:
                for value in layer["palette"]:
                    if int(value) not in valid_states:
                        return False
        return True
    except Exception:
        return False


def convert(chunk: dict, src_ver: int, dst_ver: int, rid_to_legacy, lookup=None, valid_states=None,
            fallback_state=None, tail_bytes=None, pre_118=False):
    """v8(1.16+) 区块转旧格式；不支持的组合原样返回。

    rid_to_legacy: {runtime_id: 旧ID} 或目标版本 {runtime_id: state_id}
    lookup: 可选回调 lookup(rid, section, lx, ly, lz) -> (id, meta)，用于按需采样。
    pre_118: 目标客户端世界高度只有 256，裁掉 BDS 的负层 section 0..3。
    """
    if not chunk:
        return chunk
    if src_ver < 419:
        return chunk
    data = chunk.get("data") or b""
    if not data:
        return chunk
    if dst_ver >= 428 and fallback_state is not None:
        out = dict(chunk)
        out["data"] = v8_remap(
            data, rid_to_legacy, fallback=fallback_state,
            section_offset=4 if pre_118 else 0,
            section_limit=16 if pre_118 else None,
            tail_bytes=tail_bytes,
        )
        if pre_118:
            out["subchunks"] = 16
        return out
    if dst_ver >= 431:
        return chunk
    if dst_ver >= 419:
        out = dict(chunk)
        out["data"] = v8_to_v8_116(data, rid_to_legacy)
        if valid_states is not None and not valid_v8_116(out["data"], valid_states):
            out["data"] = b""
        return out
    out = dict(chunk)
    new_data = v8_to_v1(
        data,
        lookup=lookup,
        dim_id=chunk.get("dimension_id", 0),
        chunk_x=chunk.get("x", 0),
        chunk_z=chunk.get("z", 0),
        rid_to_legacy=rid_to_legacy,
        section_offset=4,
        section_limit=16,
    )
    out["data"] = new_data
    out["subchunks"] = new_data[0] if new_data else 0
    return out
