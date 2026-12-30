"""纯 Python 包编解码：不依赖原生对象，直接读写字节。
每个包一个 encode/decode 函数，按协议号内部分支。
"""
from ..primitives import Reader, Writer
from .items import item_decode, item_encode
from ..commands.available import available_commands_decode as _available_commands_decode, available_commands_encode as _available_commands_encode

# TextPacket 类型
T_RAW, T_CHAT, T_TRANSLATION, T_POPUP, T_JUKEBOX, T_TIP, T_SYSTEM, T_WHISPER, T_ANNOUNCEMENT = range(9)
T_ANNOUNCEMENT_JSON = 10
T_JSON_ANNOUNCEMENT = 11

# TextPacket 在 898–925 的 Categorized 格式里把类型分成三组；
# 898–923 还会在类型前写分类名表，924 起只写组号。2259 起参数组末尾多一个 queue 布尔。
_TEXT_GROUP = {0: 0, 5: 0, 6: 0, 9: 0, 10: 0, 11: 0, 1: 1, 7: 1, 8: 1, 2: 2, 3: 2, 4: 2}
_TEXT_LABELS = {
    0: ("raw", "tip", "systemMessage", "textObjectWhisper", "textObjectAnnouncement", "textObject"),
    1: ("chat", "whisper", "announcement"),
    2: ("translate", "popup", "jukeboxPopup"),
}


def _text_tail_decode(r, ver):
    if ver >= 898:
        needs = r.bool()
        variant = r.u8()
        if variant not in _TEXT_LABELS:
            raise ValueError("未知文本分组 %d" % variant)
        if ver < 924:
            for _ in _TEXT_LABELS[variant]:
                r.string()
        t = r.u8()
        if _TEXT_GROUP.get(t) != variant:
            raise ValueError("文本类型 %d 与分组 %d 不一致" % (t, variant))
    elif ver >= 685:
        t = r.u8()
        needs = r.bool()
        variant = 0
    else:
        t = r.u8()
        needs = r.bool()
        variant = 0
    o = {"type": t, "needs_translation": needs, "category": variant}
    if t in (T_CHAT, T_WHISPER, T_ANNOUNCEMENT):
        o["source"] = r.string()
    if t in (T_RAW, T_TIP, T_SYSTEM, T_CHAT, T_WHISPER, T_ANNOUNCEMENT, T_ANNOUNCEMENT_JSON, T_JSON_ANNOUNCEMENT):
        o["message"] = r.string()
    elif t in (T_TRANSLATION, T_POPUP, T_JUKEBOX):
        o["message"] = r.string()
        o["params"] = r.array("string")
        if ver >= 2259:
            o["queue"] = r.bool()
    else:
        raise ValueError("未知文本类型 %d" % t)
    o["xuid"] = r.string()
    o["platform"] = r.string()
    if ver >= 898:
        has_filtered = r.bool()
        o["filtered"] = r.string() if has_filtered else ""
    elif ver >= 685:
        # 685–897：filtered 是必填字符串，没有可选前缀。
        o["filtered"] = r.string()
    return o


def _text_tail_encode(w, o, ver):
    t = o["type"]
    if ver >= 898:
        group = _TEXT_GROUP.get(t)
        if group is None:
            raise ValueError("未知文本类型 %d" % t)
        w.bool(o.get("needs_translation", False))
        w.u8(group)
        if ver < 924:
            for label in _TEXT_LABELS[group]:
                w.string(label)
        w.u8(t)
    else:
        # 1.16 没有 TEXT_OBJECT_ANNOUNCEMENT(11)，降成 10 才能被 291–554 解析。
        if t == T_JSON_ANNOUNCEMENT:
            t = T_ANNOUNCEMENT_JSON
        w.u8(t)
        w.bool(o.get("needs_translation", False))
        group = _TEXT_GROUP.get(t, 0)
    if group == 1:
        w.string(o.get("source", ""))
        w.string(o.get("message", ""))
    elif group == 2:
        w.string(o.get("message", ""))
        w.array(w.string, list(o.get("params", [])))
        if ver >= 2259:
            w.bool(o.get("queue", False))
    else:
        w.string(o.get("message", ""))
    w.string(o.get("xuid", ""))
    w.string(o.get("platform", ""))
    if ver >= 898:
        filtered = o.get("filtered", "")
        w.bool(bool(filtered))
        if filtered:
            w.string(filtered)
    elif ver >= 685:
        w.string(o.get("filtered", ""))


def text_decode(r: Reader, ver: int) -> dict:
    return _text_tail_decode(r, ver)


def text_encode(w: Writer, o: dict, ver: int) -> None:
    _text_tail_encode(w, o, ver)


def play_status_decode(r: Reader, ver: int) -> dict:
    return {"status": r.i32()}


def play_status_encode(w: Writer, o: dict, ver: int) -> None:
    w.i32(o["status"])


def disconnect_decode(r: Reader, ver: int) -> dict:
    if ver >= 622:
        reason = r.varint()
        hide = r.bool()
        o = {"reason": reason, "hide": hide}
        if not hide:
            o["message"] = r.string()
            if ver >= 712:
                o["filtered"] = r.string()
        return o
    hide = r.bool()
    return {"hide": hide, "message": r.string()}


def disconnect_encode(w: Writer, o: dict, ver: int) -> None:
    reason = int(o.get("reason", 0))
    msg = o.get("message", "")
    if not msg:
        msg = "Disconnected (reason %d)" % reason
    hide = bool(o.get("hide", False))
    if ver >= 622:
        w.varint(reason)
        w.bool(hide)
        if not hide:
            w.string(msg)
            if ver >= 712:
                w.string(o.get("filtered", ""))
    else:
        w.bool(hide)
        w.string(msg)


def login_decode(r: Reader, ver: int) -> dict:
    o = {"protocol": r.i32()}
    n = r.uvarint()
    o["blob"] = r.bytes(n)
    return o


def login_encode(w: Writer, o: dict, ver: int) -> None:
    w.i32(o["protocol"])
    blob = o["blob"]
    w.uvarint(len(blob))
    w.bytes(blob)




def set_time_decode(r: Reader, ver: int) -> dict:
    return {"time": r.varint()}


def set_time_encode(w: Writer, o: dict, ver: int) -> None:
    w.varint(o["time"])


def set_difficulty_decode(r: Reader, ver: int) -> dict:
    return {"difficulty": r.uvarint()}


def set_difficulty_encode(w: Writer, o: dict, ver: int) -> None:
    w.uvarint(o["difficulty"])


def chunk_radius_decode(r: Reader, ver: int) -> dict:
    return {"radius": r.varint()}


def chunk_radius_encode(w: Writer, o: dict, ver: int) -> None:
    w.varint(o["radius"])


def rp_response_decode(r: Reader, ver: int) -> dict:
    return {"status": r.u8(), "pack_ids": r.array("string", r.u16())}


def rp_response_encode(w: Writer, o: dict, ver: int) -> None:
    status = int(o["status"])
    ids = list(o.get("pack_ids", []))
    if ver >= 2168:
        # 1.26: varint status + lowercase status name; pack ids only for send_packs
        if status in (3, 4):
            status = 3
        elif status == 2:
            status = 1
        w.uvarint(status)
        w.string("resourcepackstackfinished" if status == 3 else ("send_packs" if status == 1 else "none"))
        if status == 1:
            w.varint(len(ids))
            for i in ids:
                w.string(i)
        return
    w.u8(status)
    w.u16(len(ids))
    for i in ids:
        w.string(i)




def req_net_settings_decode(r: Reader, ver: int) -> dict:
    return {"protocol": r.i32()}


def req_net_settings_encode(w: Writer, o: dict, ver: int) -> None:
    w.i32(o["protocol"])




def game_type_decode(r, ver): return {"gamemode": r.varint()}
def game_type_encode(w, o, ver): w.varint(o["gamemode"])


def level_event_decode(r, ver):
    return {"event": r.varint(), "pos": r.vec3(), "data": r.varint()}


def level_event_encode(w, o, ver):
    w.varint(o["event"]); w.vec3(o["pos"]); w.varint(o["data"])


def _read_optional(r, fn):
    return fn() if r.bool() else None


def _write_optional(w, fn, value):
    if value is None:
        w.bool(False)
    else:
        w.bool(True)
        fn(value)


def play_sound_decode(r, ver):
    o = {"sound": r.string(), "pos": r.blockpos(), "volume": r.f32(), "pitch": r.f32()}
    if ver >= 975:
        if 2168 <= ver < 2193:
            o["loop_count"] = r.uvarint()
        elif ver >= 2193:
            o["loop_count"] = r.varint()
            o["bypass"] = r.bool()
        o["server_sound_handle"] = _read_optional(r, r.u64)
    if ver >= 2193:
        o["playback_position"] = _read_optional(r, r.f32)
    if ver >= 2259:
        o["start_delay"] = _read_optional(r, r.f32)
        o["attach_entity"] = _read_optional(r, r.uvarlong)
    return o


def play_sound_encode(w, o, ver):
    w.string(o["sound"])
    w.blockpos(o["pos"])
    w.f32(o["volume"])
    w.f32(o["pitch"])
    if ver >= 975:
        if 2168 <= ver < 2193:
            w.uvarint(int(o.get("loop_count", 0)))
        elif ver >= 2193:
            w.varint(int(o.get("loop_count", 0)))
            w.bool(bool(o.get("bypass", False)))
        _write_optional(w, w.u64, o.get("server_sound_handle"))
    if ver >= 2193:
        _write_optional(w, w.f32, o.get("playback_position"))
    if ver >= 2259:
        _write_optional(w, w.f32, o.get("start_delay"))
        _write_optional(w, w.uvarlong, o.get("attach_entity"))


def respawn_decode(r, ver):
    o = {"pos": r.vec3()}
    if ver >= 388:
        o["state"] = r.u8()
        o["rid"] = r.uvarlong()
    return o


def respawn_encode(w, o, ver):
    w.vec3(o["pos"])
    if ver >= 388:
        w.u8(o.get("state", 0))
        w.uvarlong(o.get("rid", 0))


def container_close_decode(r, ver):
    o = {"id": r.i8()}
    if ver >= 685:
        o["window_type"] = r.i8()
    if ver >= 407:
        o["server"] = r.bool()
    return o


def container_close_encode(w, o, ver):
    w.i8(o["id"])
    if ver >= 685:
        w.i8(o.get("window_type", -1))
    if ver >= 407:
        w.bool(o.get("server", False))


def spawn_pos_decode(r, ver):
    if ver >= 407:
        return {"type": r.varint(), "pos": r.blockpos(), "dimension_id": r.varint(),
                "spawn_pos": r.blockpos()}
    return {"type": r.varint(), "pos": r.blockpos(), "forced": r.bool()}


def spawn_pos_encode(w, o, ver):
    if ver >= 407:
        w.varint(o["type"]); w.blockpos(o["pos"]); w.varint(o.get("dimension_id", 0))
        w.blockpos(o.get("spawn_pos", o["pos"]))
        return
    w.varint(o["type"]); w.blockpos(o["pos"]); w.bool(o["forced"])




def move_player_decode(r, ver):
    o = {
        "rid": r.uvarlong(),
        "pos": r.vec3(),
        "rot": r.vec3(),
        "mode": r.u8(),
        "on_ground": r.bool(),
        "riding": r.uvarlong(),
    }
    if ver >= 2168:
        if r.bool():
            o["teleport_cause"] = r.i32()
            o["entity_type"] = r.i32()
    elif o["mode"] == 2:
        o["teleport_cause"] = r.i32()
        o["entity_type"] = r.i32()
    if ver >= 419:
        o["tick"] = r.uvarlong()
    return o


def move_player_encode(w, o, ver):
    w.uvarlong(o["rid"])
    w.vec3(o["pos"])
    w.vec3(o["rot"])
    w.u8(o["mode"])
    w.bool(o["on_ground"])
    w.uvarlong(o["riding"])
    if ver >= 2168:
        has_tp = o["mode"] == 2 and "teleport_cause" in o
        w.bool(has_tp)
        if has_tp:
            w.i32(o.get("teleport_cause", 0))
            w.i32(o.get("entity_type", 0))
    elif o["mode"] == 2:
        w.i32(o.get("teleport_cause", 0))
        w.i32(o.get("entity_type", 0))
    if ver >= 419:
        w.uvarlong(o.get("tick", 0))




def take_item_decode(r, ver): return {"item_rid": r.uvarlong(), "rid": r.uvarlong()}
def take_item_encode(w, o, ver): w.uvarlong(o["item_rid"]); w.uvarlong(o["rid"])


def animate_decode(r, ver):
    if ver >= 898:
        o = {"action": r.u8(), "rid": r.uvarlong(), "rowing_time": r.f32()}
        if r.bool():
            o["swing_source"] = r.string()
        if ver >= 924 and r.i < len(r.b):
            o["hand"] = r.u8()
        return o
    o = {"action": r.varint(), "rid": r.uvarlong()}
    if o["action"] in (128, 129) and ver != 471:
        o["rowing_time"] = r.f32()
    return o


def animate_encode(w, o, ver):
    if ver >= 898:
        w.u8(int(o.get("action", 0)) & 0xFF); w.uvarlong(o["rid"]); w.f32(o.get("rowing_time", 0.0))
        src = o.get("swing_source")
        w.bool(src is not None)
        if src is not None:
            w.string(src)
        if ver >= 924:
            w.u8(int(o.get("hand", 0)) & 0xFF)
        return
    action = int(o.get("action", 0))
    if action < 0 or action > 5:
        action = 1
    w.varint(action); w.uvarlong(o["rid"])
    if action in (128, 129) and ver != 471:
        w.f32(o.get("rowing_time", 0.0))


def set_health_decode(r, ver): return {"health": r.varint()}
def set_health_encode(w, o, ver): w.varint(o["health"])


def block_event_decode(r, ver):
    return {"pos": r.blockpos(), "type": r.varint(), "data": r.varint()}


def block_event_encode(w, o, ver):
    w.blockpos(o["pos"]); w.varint(o["type"]); w.varint(o["data"])


def container_open_decode(r, ver):
    return {"id": r.i8(), "type": r.i8(), "pos": r.blockpos(), "entity_rid": r.varlong()}


def container_open_encode(w, o, ver):
    w.i8(o["id"]); w.i8(o["type"]); w.blockpos(o["pos"]); w.varlong(o["entity_rid"])


def container_data_decode(r, ver):
    return {"window": r.i8(), "prop": r.varint(), "value": r.varint()}


def container_data_encode(w, o, ver):
    w.i8(o["window"]); w.varint(o["prop"]); w.varint(o["value"])




def player_action_decode(r, ver):
    return {"rid": r.uvarlong(), "action": r.varint(), "pos": r.blockpos(), "face": r.varint()}


def player_action_encode(w, o, ver):
    w.uvarlong(o["rid"]); w.varint(o["action"]); w.blockpos(o["pos"]); w.varint(o["face"])


def entity_motion_decode(r, ver):
    o = {"rid": r.uvarlong(), "vel": r.vec3()}
    if ver >= 662:
        o["tick"] = r.uvarlong()
    return o


def entity_motion_encode(w, o, ver):
    w.uvarlong(o["rid"]); w.vec3(o["vel"])
    if ver >= 662:
        w.uvarlong(o.get("tick", 0))


def commands_enabled_decode(r, ver): return {"enabled": r.bool()}
def commands_enabled_encode(w, o, ver): w.bool(o["enabled"])


def default_game_type_decode(r, ver): return {"gamemode": r.varint()}
def default_game_type_encode(w, o, ver): w.varint(o["gamemode"])


def entity_link_decode(r, ver):
    return {"from": r.varlong(), "to": r.varlong(), "type": r.u8()}


def entity_link_encode(w, o, ver):
    w.varlong(o["from"]); w.varlong(o["to"]); w.u8(o["type"])


def modal_form_decode(r, ver):
    return {"form_id": r.uvarlong(), "data": r.string()}


def modal_form_encode(w, o, ver):
    w.uvarlong(o["form_id"]); w.string(o["data"])


def show_credits_decode(r, ver):
    return {"rid": r.varlong(), "status": r.varint()}


def show_credits_encode(w, o, ver):
    w.varlong(o["rid"]); w.varint(o["status"])




def entity_data_decode(r, ver):
    out = []
    for _ in range(r.uvarint()):
        k = r.uvarint(); t = r.uvarint()
        legacy = r.u8() if ver >= 2168 else 0
        if t == 0: v = r.i8()
        elif t == 1: v = r.i16()
        elif t == 2: v = r.varint()
        elif t == 3: v = r.f32()
        elif t == 4: v = r.string()
        elif t == 5: v = r.nbt()
        elif t == 6: v = r.blockpos()
        elif t == 7: v = r.varlong()
        elif t == 8: v = r.vec3()
        else: raise ValueError("元数据类型 %d 暂不支持" % t)
        out.append((k, t, v, legacy))
    return out


def entity_data_encode(w, ver, data):
    rows = [(k, t, v, legacy) for (k, t, v, legacy) in data if 0 <= t <= 8]
    w.uvarint(len(rows))
    for k, t, v, legacy in rows:
        w.uvarint(k); w.uvarint(t)
        if ver >= 2168:
            w.u8(legacy)
        if t == 0: w.i8(v)
        elif t == 1: w.i16(v)
        elif t == 2: w.varint(v)
        elif t == 3: w.f32(v)
        elif t == 4: w.string(v)
        elif t == 5: w.nbt(v)
        elif t == 6: w.blockpos(v)
        elif t == 7: w.varlong(v)
        elif t == 8: w.vec3(v)


def _decode_properties(r):
    o = {"ints": [], "floats": []}
    for _ in range(r.uvarint()):
        idx = r.varint(); val = r.varint()
        o["ints"].append((idx, val))
    for _ in range(r.uvarint()):
        idx = r.varint(); val = r.f32()
        o["floats"].append((idx, val))
    return o


def _encode_properties(w, props):
    props = props or {}
    ints = list(props.get("ints", []))
    floats = list(props.get("floats", []))
    w.uvarint(len(ints))
    for idx, val in ints:
        w.varint(idx); w.varint(val)
    w.uvarint(len(floats))
    for idx, val in floats:
        w.varint(idx); w.f32(val)


def set_entity_data_decode(r, ver):
    o = {"rid": r.uvarlong(), "meta": entity_data_decode(r, ver)}
    if ver >= 557:
        o["properties"] = _decode_properties(r)
    o["tick"] = r.uvarlong()
    return o


def set_entity_data_encode(w, o, ver):
    w.uvarlong(o["rid"]); entity_data_encode(w, ver, o.get("meta", []))
    if ver >= 557:
        _encode_properties(w, o.get("properties"))
    w.uvarlong(o.get("tick", 0))


def chunk_radius_req_decode(r, ver):
    o = {"radius": r.varint()}
    if ver >= 582:
        o["max_radius"] = r.u8()
    return o


def chunk_radius_req_encode(w, o, ver):
    w.varint(o["radius"])
    if ver >= 582:
        w.u8(o.get("max_radius", o["radius"]))


def update_block_decode(r, ver):
    return {"pos": r.blockpos(), "block": r.uvarint(), "flags": r.uvarint(), "layer": r.uvarint()}


def update_block_encode(w, o, ver):
    w.blockpos(o["pos"]); w.uvarint(o["block"]); w.uvarint(o["flags"]); w.uvarint(o["layer"])




def remove_actor_decode(r, ver): return {"rid": r.varlong()}
def remove_actor_encode(w, o, ver): w.varlong(o["rid"])


def actor_motion_decode(r, ver): return {"rid": r.uvarlong(), "vel": r.vec3()}
def actor_motion_encode(w, o, ver): w.uvarlong(o["rid"]); w.vec3(o["vel"])


def mob_effect_decode(r, ver):
    o = {"rid": r.uvarlong(), "event": r.i8(), "effect": r.varint(),
         "amplifier": r.varint(), "particles": r.bool(), "duration": r.varint()}
    if ver >= 662:
        # 1.20.71–1.21.x 是 lu64；1.26 改成 varint64 并多一个 ambient
        if 662 <= ver < 818:
            o["tick"] = r.u64()
        elif ver >= 975:
            o["tick"] = r.uvarlong()
            o["ambient"] = r.bool()
    return o


def mob_effect_encode(w, o, ver):
    w.uvarlong(o["rid"]); w.i8(o["event"]); w.varint(o["effect"])
    w.varint(o["amplifier"]); w.bool(o["particles"]); w.varint(o["duration"])
    if 662 <= ver < 818:
        w.u64(int(o.get("tick", 0) or 0))
    elif ver >= 975:
        w.uvarlong(int(o.get("tick", 0) or 0))
        w.bool(bool(o.get("ambient", False)))


def block_pick_decode(r, ver):
    return {"pos": r.blockpos(), "slot": r.u8(), "with_data": r.bool()}


def block_pick_encode(w, o, ver):
    w.blockpos(o["pos"]); w.u8(o["slot"]); w.bool(o["with_data"])




def update_player_game_type_decode(r, ver):
    o = {"gamemode": r.varint(), "rid": r.varlong()}
    if ver >= 671:
        o["tick"] = r.varint()
    return o


def update_player_game_type_encode(w, o, ver):
    w.varint(o["gamemode"]); w.varlong(o["rid"])
    if ver >= 671:
        w.varint(o.get("tick", 0))


def chunk_publisher_decode(r, ver):
    o = {"pos": r.blockpos(), "radius": r.varint()}
    if ver >= 544:
        n = r.u32()
        o["saved"] = [(r.varint(), r.varint()) for _ in range(n)]
    return o


def chunk_publisher_encode(w, o, ver):
    w.blockpos(o["pos"]); w.varint(o["radius"])
    if ver >= 544:
        saved = list(o.get("saved", []))
        w.u32(len(saved))
        for item in saved:
            if isinstance(item, (tuple, list)):
                w.varint(item[0]); w.varint(item[1])
            else:
                w.u32(int(item))




def last_hurt_by_decode(r, ver): return {"entity_type": r.varint()}
def last_hurt_by_encode(w, o, ver): w.varint(o["entity_type"])




def _gamerules_decode(r):
    out = []
    for _ in range(r.uvarint()):
        name = r.string(); t = r.uvarint()
        if t == 1: v = r.bool()
        elif t == 2: v = r.uvarint()
        elif t == 3: v = r.f32()
        else: raise ValueError("规则类型 %d" % t)
        out.append((name, t, v))
    return out


def _gamerules_encode(w, rules):
    w.uvarint(len(rules))
    for name, t, v in rules:
        w.string(name); w.uvarint(t)
        if t == 1: w.bool(v)
        elif t == 2: w.uvarint(v)
        elif t == 3: w.f32(v)
        else: raise ValueError("规则类型 %d" % t)


def start_game_decode(r, ver):
    if ver > 332:
        raise ValueError("StartGame 仅实现 291/332 版")
    if ver == 332:
        return _start_game_332_decode(r)
    o = {}
    o["eid"] = r.varlong(); o["rid"] = r.uvarlong(); o["gamemode"] = r.varint()
    o["pos"] = r.vec3(); o["rot"] = r.vec2()
    o["seed"] = r.varint(); o["dimension"] = r.varint(); o["generator"] = r.varint()
    o["level_gamemode"] = r.varint(); o["difficulty"] = r.varint(); o["spawn"] = r.blockpos()
    o["achievements"] = r.bool(); o["day_cycle"] = r.varint()
    o["edu_offers"] = r.bool(); o["edu_features"] = r.bool()
    o["rain"] = r.f32(); o["lightning"] = r.f32()
    o["multiplayer"] = r.bool(); o["lan"] = r.bool(); r.bool()
    o["commands"] = r.bool(); o["texture_required"] = r.bool()
    o["gamerules"] = _gamerules_decode(r)
    o["bonus_chest"] = r.bool(); o["starting_map"] = r.bool(); o["trusting"] = r.bool()
    o["permission"] = r.varint(); o["xbl"] = r.varint(); o["tick_range"] = r.i32()
    r.bool(); o["platform"] = r.varint(); r.bool()
    o["behavior_locked"] = r.bool(); o["resource_locked"] = r.bool()
    o["from_template"] = r.bool(); o["msa_only"] = r.bool()
    o["level_id"] = r.string(); o["level_name"] = r.string(); o["premium"] = r.string()
    o["trial"] = r.bool(); o["tick"] = r.i64(); o["seed2"] = r.varint()
    n = r.uvarint(); o["palette"] = [(r.string(), r.i16()) for _ in range(n)]
    o["correlation"] = r.string()
    return o


def start_game_encode(w, o, ver):
    if ver > 332:
        raise ValueError("StartGame 仅实现 291/332 版")
    if ver == 332:
        return _start_game_332_encode(w, o)
    w.varlong(o["eid"]); w.uvarlong(o["rid"]); w.varint(o["gamemode"])
    w.vec3(o["pos"]); w.vec2(o["rot"])
    w.varint(o["seed"]); w.varint(o["dimension"]); w.varint(o["generator"])
    w.varint(o["level_gamemode"]); w.varint(o["difficulty"]); w.blockpos(o["spawn"])
    w.bool(o["achievements"]); w.varint(o["day_cycle"])
    w.bool(o["edu_offers"]); w.bool(o["edu_features"])
    w.f32(o["rain"]); w.f32(o["lightning"])
    w.bool(o["multiplayer"]); w.bool(o["lan"]); w.bool(False)
    w.bool(o["commands"]); w.bool(o["texture_required"])
    _gamerules_encode(w, o["gamerules"])
    w.bool(o["bonus_chest"]); w.bool(o["starting_map"]); w.bool(o["trusting"])
    w.varint(o["permission"]); w.varint(o["xbl"]); w.i32(o["tick_range"])
    w.bool(False); w.varint(o["platform"]); w.bool(False)
    w.bool(o["behavior_locked"]); w.bool(o["resource_locked"])
    w.bool(o["from_template"]); w.bool(o["msa_only"])
    w.string(o["level_id"]); w.string(o["level_name"]); w.string(o["premium"])
    w.bool(o["trial"]); w.i64(o["tick"]); w.varint(o["seed2"])
    pal = o["palette"]; w.uvarint(len(pal))
    for name, meta in pal:
        w.string(name); w.i16(meta)
    w.string(o["correlation"])




def _start_game_332_decode(r):
    o = {}
    o["eid"] = r.varlong(); o["rid"] = r.uvarlong(); o["gamemode"] = r.varint()
    o["pos"] = r.vec3(); o["rot"] = r.vec2()
    o["seed"] = r.varint(); o["dimension"] = r.varint(); o["generator"] = r.varint()
    o["level_gamemode"] = r.varint(); o["difficulty"] = r.varint(); o["spawn"] = r.blockpos()
    o["achievements"] = r.bool(); o["day_cycle"] = r.varint()
    o["edu_offers"] = r.bool(); o["edu_features"] = r.bool()
    o["rain"] = r.f32(); o["lightning"] = r.f32()
    o["platform_locked"] = r.bool()
    o["multiplayer"] = r.bool(); o["lan"] = r.bool()
    o["xbl"] = r.varint(); o["platform"] = r.varint()
    o["commands"] = r.bool(); o["texture_required"] = r.bool()
    o["gamerules"] = _gamerules_decode(r)
    o["bonus_chest"] = r.bool(); o["starting_map"] = r.bool()
    o["permission"] = r.varint(); o["tick_range"] = r.i32()
    o["behavior_locked"] = r.bool(); o["resource_locked"] = r.bool()
    o["from_template"] = r.bool(); o["msa_only"] = r.bool()
    o["from_world_template"] = r.bool(); o["world_template_locked"] = r.bool()
    o["level_id"] = r.string(); o["level_name"] = r.string(); o["premium"] = r.string()
    o["trial"] = r.bool(); o["tick"] = r.i64(); o["seed2"] = r.varint()
    n = r.uvarint(); o["palette"] = [(r.string(), r.i16()) for _ in range(n)]
    o["correlation"] = r.string()
    return o


def _start_game_332_encode(w, o):
    w.varlong(o["eid"]); w.uvarlong(o["rid"]); w.varint(o["gamemode"])
    w.vec3(o["pos"]); w.vec2(o["rot"])
    w.varint(o["seed"]); w.varint(o["dimension"]); w.varint(o["generator"])
    w.varint(o["level_gamemode"]); w.varint(o["difficulty"]); w.blockpos(o["spawn"])
    w.bool(o["achievements"]); w.varint(o["day_cycle"])
    w.bool(o["edu_offers"]); w.bool(o["edu_features"])
    w.f32(o["rain"]); w.f32(o["lightning"])
    w.bool(o.get("platform_locked", False))
    w.bool(o["multiplayer"]); w.bool(o["lan"])
    w.varint(o["xbl"]); w.varint(o["platform"])
    w.bool(o["commands"]); w.bool(o["texture_required"])
    _gamerules_encode(w, o["gamerules"])
    w.bool(o["bonus_chest"]); w.bool(o["starting_map"])
    w.varint(o["permission"]); w.i32(o["tick_range"])
    w.bool(o["behavior_locked"]); w.bool(o["resource_locked"])
    w.bool(o["from_template"]); w.bool(o["msa_only"])
    w.bool(o.get("from_world_template", False)); w.bool(o.get("world_template_locked", False))
    w.string(o["level_id"]); w.string(o["level_name"]); w.string(o["premium"])
    w.bool(o["trial"]); w.i64(o["tick"]); w.varint(o["seed2"])
    pal = o["palette"]; w.uvarint(len(pal))
    for name, meta in pal:
        w.string(name); w.i16(meta)
    w.string(o["correlation"])


def _start_game_361_encode(w, o):
    w.varlong(o["eid"]); w.uvarlong(o["rid"]); w.varint(o["gamemode"])
    w.vec3(o["pos"]); w.vec2(o["rot"])
    w.varint(o["seed"]); w.varint(o["dimension"]); w.varint(o["generator"])
    w.varint(o["level_gamemode"]); w.varint(o["difficulty"]); w.blockpos(o["spawn"])
    w.bool(o["achievements"]); w.varint(o["day_cycle"])
    w.bool(o["edu_offers"]); w.bool(o["edu_features"])
    w.f32(o["rain"]); w.f32(o["lightning"])
    w.bool(o.get("platform_locked", False))
    w.bool(o["multiplayer"]); w.bool(o["lan"])
    w.varint(o["xbl"]); w.varint(o["platform"])
    w.bool(o["commands"]); w.bool(o["texture_required"])
    _gamerules_encode(w, o["gamerules"])
    w.bool(o["bonus_chest"]); w.bool(o["starting_map"])
    w.varint(o["permission"]); w.i32(o["tick_range"])
    w.bool(o["behavior_locked"]); w.bool(o["resource_locked"])
    w.bool(o["from_template"]); w.bool(o["msa_only"])
    w.bool(o.get("from_world_template", False)); w.bool(o.get("world_template_locked", False))
    w.bool(o.get("only_v1_villagers", False))
    w.string(o["level_id"]); w.string(o["level_name"]); w.string(o["premium"])
    w.bool(o["trial"]); w.i64(o["tick"]); w.varint(o["seed2"])
    pal = o["palette"]; w.uvarint(len(pal))
    for name, meta, block_id in pal:
        w.string(name); w.i16(meta); w.i16(block_id)
    defs = o.get("item_definitions", [])
    w.uvarint(len(defs))
    for ident, runtime_id in defs:
        w.string(ident); w.i16(runtime_id)
    w.string(o["correlation"])


def start_game_header(data: bytes) -> dict:
    """只读 StartGame 头部（各版本字段布局稳定），后面一律不碰。"""
    r = Reader(data)
    return {
        "eid": r.varlong(),
        "rid": r.uvarlong(),
        "gamemode": r.varint(),
        "pos": r.vec3(),
        "rot": r.vec2(),
    }


def start_game_361(data: bytes, info: dict | None = None) -> bytes:
    """把服务端任意版本的 StartGame 头部 + 现场信息，合成 1.12 能吃的 361 包。"""
    from ..legacy_palette import LEGACY_PALETTE

    info = info or {}
    h = start_game_header(data)
    o = {
        "eid": h["eid"], "rid": h["rid"], "gamemode": h["gamemode"],
        "pos": h["pos"], "rot": h["rot"],
        "seed": 0, "dimension": 0, "generator": 1,
        "level_gamemode": h["gamemode"], "difficulty": 1,
        "spawn": info.get("spawn", (0, 64, 0)),
        "achievements": True, "day_cycle": 0,
        "edu_offers": False, "edu_features": False,
        "rain": 0.0, "lightning": 0.0, "platform_locked": False,
        "multiplayer": True, "lan": True, "xbl": 0, "platform": 0,
        "commands": True, "texture_required": False, "gamerules": [],
        "bonus_chest": False, "starting_map": False, "permission": 1,
        "tick_range": 4, "behavior_locked": False, "resource_locked": False,
        "from_template": False, "msa_only": False,
        "from_world_template": False, "world_template_locked": False,
        "only_v1_villagers": False,
        "level_id": info.get("level_id", "Bedrock level"),
        "level_name": info.get("level_name", "Endstone Server"),
        "premium": "", "trial": False, "tick": 0, "seed2": 0,
        "palette": [(name, 0, i) for i, name in enumerate(LEGACY_PALETTE)],
        "item_definitions": [],
        "correlation": "",
    }
    w = Writer()
    _start_game_361_encode(w, o)
    return w.getvalue()


def resource_packs_info_361() -> bytes:
    w = Writer()
    w.bool(False)  # forced_to_accept
    w.bool(False)  # scripting_enabled
    w.i16(0)       # behavior packs
    w.i16(0)       # resource packs
    return w.getvalue()


def resource_pack_stack_361() -> bytes:
    w = Writer()
    w.bool(False)  # forced_to_accept
    w.uvarint(0)   # behavior packs
    w.uvarint(0)   # resource packs
    w.bool(False)  # legacy_experiment
    return w.getvalue()




def add_item_entity_decode(r, ver):
    return {"eid": r.varlong(), "rid": r.uvarlong(), "item": item_decode(r, ver),
            "pos": r.vec3(), "motion": r.vec3(), "meta": entity_data_decode(r, ver),
            "from_fishing": r.bool()}


def add_item_entity_encode(w, o, ver):
    w.varlong(o["eid"]); w.uvarlong(o["rid"]); item_encode(w, o["item"], ver)
    w.vec3(o["pos"]); w.vec3(o["motion"]); entity_data_encode(w, ver, o.get("meta", []))
    w.bool(o.get("from_fishing", False))




def _read_item_v4(r):
    network_id = r.i16()
    count = r.u16()
    meta = r.varint()
    has_stack = r.bool()
    stack_id = r.varint() if has_stack else 0
    block_runtime = r.uvarint()
    extra_len = r.uvarint()
    r.bytes(extra_len)
    return {"network_id": network_id, "count": count, "meta": meta,
            "stack_id": stack_id, "block_runtime": block_runtime}


def _read_properties(r):
    n = r.uvarint()
    for _ in range(n):
        r.uvarint(); r.varint()
    n = r.uvarint()
    for _ in range(n):
        r.uvarint(); r.f32()


def _read_links(r, ver):
    links = []
    for _ in range(r.uvarint()):
        link = {
            "from": r.varlong(), "to": r.varlong(), "type": r.u8(),
            "immediate": r.bool(), "rider_initiated": r.bool(),
        }
        if ver >= 712:
            link["angular"] = r.f32()
        links.append(link)
    return links


def _write_links(w, links, ver):
    links = list(links or [])
    w.uvarint(len(links))
    for l in links:
        w.varlong(l.get("from", 0)); w.varlong(l.get("to", 0))
        w.u8(int(l.get("type", 0)) & 0xFF)
        w.bool(l.get("immediate", False)); w.bool(l.get("rider_initiated", False))
        if ver >= 712:
            w.f32(l.get("angular", 0.0))


def _read_passenger(r, ver=0):
    if not r.bool():
        return None
    p = {
        "pos": r.blockpos(),
        "vec": r.vec3(),
        "f1": r.f32(),
        "f2": r.f32(),
        "u": r.u8(),
    }
    if ver >= 2259:
        # 2259（1.26.70）骑乘方块时在姿态后补 BlockType(u64) + PackUUID(16B)。
        p["block_type"] = r.u64()
        p["pack_uuid"] = r.uuid()
    return p


def _write_passenger(w, p, ver=0):
    if not p:
        w.bool(False)
        return
    w.bool(True)
    w.blockpos(p["pos"])
    w.vec3(p["vec"])
    w.f32(p["f1"])
    w.f32(p["f2"])
    w.u8(p["u"])
    if ver >= 2259:
        w.u64(p.get("block_type", 0))
        w.uuid(p.get("pack_uuid", b"\x00" * 16))


def _read_abilities(r, ver=2225):
    out = []
    for _ in range(r.u8()):
        layer = {
            "type": r.u16(), "allowed": r.u32(), "enabled": r.u32(),
            "fly_speed": r.f32(),
        }
        # 1.21.60（776）在 fly_speed 和 walk_speed 之间加了 vertical_fly_speed。
        if ver >= 776:
            layer["vertical_fly_speed"] = r.f32()
        layer["walk_speed"] = r.f32()
        out.append(layer)
    return out


def _write_abilities(w, layers, ver=2225):
    layers = list(layers or [])
    w.u8(min(len(layers), 255))
    for lib in layers:
        w.u16(int(lib.get("type", 0)) & 0xFFFF)
        w.u32(int(lib.get("allowed", 0)) & 0xFFFFFFFF)
        w.u32(int(lib.get("enabled", 0)) & 0xFFFFFFFF)
        w.f32(float(lib.get("fly_speed", 0.05)))
        if ver >= 776:
            w.f32(float(lib.get("vertical_fly_speed", 1.0)))
        w.f32(float(lib.get("walk_speed", 0.1)))


def add_player_decode(r, ver):
    if ver >= 534:
        o = {
            "uuid": r.uuid(), "username": r.string(), "rid": r.uvarlong(),
            "chat_id": r.string(), "pos": r.vec3(), "motion": r.vec3(),
        }
        o["rot"] = (r.f32(), r.f32(), r.f32())
        o["hand"] = item_decode(r, ver)
        o["gamemode"] = r.varint()
        o["meta"] = entity_data_decode(r, ver)
        if ver >= 557:
            o["properties"] = _decode_properties(r)
        o["eid"] = r.i64()
        o["permission"] = r.u8()
        o["command_perm"] = r.u8()
        o["abilities"] = _read_abilities(r, ver)
        o["links"] = _read_links(r, ver)
        if ver >= 2225 and r.bool():
            o["passenger_of_block"] = {
                "pos": (r.varint(), r.varint(), r.varint()),
                "offset": r.vec3(), "rotation": r.f32(),
                "rotation_limit": r.f32(), "emote_type": r.u8(),
            }
        o["device"] = r.string()
        o["device_os"] = r.i32() if r.i + 4 <= len(r.b) else 0
        return o
    o = {
        "uuid": r.uuid(), "username": r.string(),
        "eid": r.varlong(), "rid": r.uvarlong(), "chat_id": r.string(),
        "pos": r.vec3(), "motion": r.vec3(),
        "rot": (r.f32(), r.f32(), r.f32()),
        "hand": item_decode(r, ver),
    }
    if ver >= 503:
        o["gamemode"] = r.varint()
    o["meta"] = entity_data_decode(r, ver)
    o["adv"] = {
        "flags1": r.uvarint(), "command_perm": r.uvarint(),
        "flags2": r.uvarint(), "player_perm": r.uvarint(),
        "unused": r.uvarint(), "eid2": r.i64(),
    }
    o["links"] = _read_links(r, ver)
    o["device"] = r.string()
    o["device_os"] = r.i32() if r.i + 4 <= len(r.b) else 0
    return o


def add_player_encode(w, o, ver):
    if ver >= 534:
        w.uuid(o["uuid"]); w.string(o["username"])
        w.uvarlong(o["rid"]); w.string(o.get("chat_id", ""))
        w.vec3(o["pos"]); w.vec3(o.get("motion", (0, 0, 0)))
        rot = o.get("rot", (0, 0, 0))
        for v in rot:
            w.f32(v)
        item_encode(w, o.get("hand") or {"id": 0}, ver)
        w.varint(int(o.get("gamemode", 0)))
        entity_data_encode(w, ver, o.get("meta", []))
        if ver >= 557:
            _encode_properties(w, o.get("properties"))
        w.i64(int(o.get("eid", 0)))
        w.u8(int(o.get("permission", 1)) & 0xFF)
        w.u8(int(o.get("command_perm", 0)) & 0xFF)
        _write_abilities(w, o.get("abilities"), ver)
        _write_links(w, o.get("links"), ver)
        if ver >= 2225:
            pob = o.get("passenger_of_block")
            w.bool(bool(pob))
            if pob:
                px, py, pz = pob["pos"]
                w.varint(px); w.varint(py); w.varint(pz)
                w.vec3(pob["offset"]); w.f32(pob["rotation"])
                w.f32(pob["rotation_limit"]); w.u8(pob["emote_type"])
        w.string(o.get("device", ""))
        w.i32(int(o.get("device_os", 0)))
        return
    w.uuid(o["uuid"]); w.string(o["username"])
    w.varlong(o.get("eid", o.get("rid", 0)))
    w.uvarlong(o.get("rid", 0)); w.string(o.get("chat_id", ""))
    w.vec3(o["pos"]); w.vec3(o.get("motion", (0, 0, 0)))
    rot = o.get("rot", (0, 0, 0))
    for v in rot:
        w.f32(v)
    item_encode(w, o.get("hand") or {"id": 0}, ver)
    if ver >= 503:
        w.varint(int(o.get("gamemode", 0)))
    entity_data_encode(w, ver, o.get("meta", []))
    a = o.get("adv", {})
    w.uvarint(a.get("flags1", 0)); w.uvarint(a.get("command_perm", o.get("command_perm", 0)))
    w.uvarint(a.get("flags2", 0)); w.uvarint(a.get("player_perm", o.get("permission", 1)))
    w.uvarint(a.get("unused", 0)); w.i64(a.get("eid2", o.get("eid", 0)))
    _write_links(w, o.get("links"), ver)
    w.string(o.get("device", ""))
    w.i32(int(o.get("device_os", 0)))


def resource_packs_info_422() -> bytes:
    """422 的空资源包信息：forced + scripting + 两个 short 计数。"""
    w = Writer()
    w.bool(False)
    w.bool(False)
    w.i16(0)
    w.i16(0)
    return w.getvalue()


def resource_pack_stack_419(version: str = "1.16.201") -> bytes:
    """419+ 的资源包栈：基础字段 + game_version + 实验数组(i32LE) + 已切换标记。"""
    w = Writer()
    w.bool(False)
    w.uvarint(0)
    w.uvarint(0)
    w.string(version)
    w.i32(0)
    w.bool(False)
    return w.getvalue()


def start_game_419(data: bytes, info: dict | None = None) -> bytes:
    """把服务端 StartGame 头部 + 现场信息，合成 419/422 客户端能吃的 StartGame。

    419 起 StartGame 不再带方块调色板，客户端用运行时哈希自己认方块；
    这里只负责把登录必需的关卡设置、玩家位置和空数组写对。
    """
    info = info or {}
    h = start_game_header(data)
    spawn = info.get("spawn", (0, 64, 0))
    # 1.16 世界高度只有 0..255；BDS 的 -64..319 映射到 0..255 后，玩家 y 也要 +64。
    y_off = 64 if str(info.get("version", "1.16.201")).startswith(("1.16", "1.17")) else 0
    if y_off:
        spawn = (int(spawn[0]), int(spawn[1]) + y_off, int(spawn[2]))
        pos = (spawn[0] + 0.5, spawn[1] + 1.2, spawn[2] + 0.5)
    else:
        pos = h["pos"]
        # 1.26.65 预览版的 StartGame 里 player_position.y 会带异常偏移（如 32769.6），
        # 超出世界高度范围时用现场扫到的出生点重建，避免把客户端放到天上。
        if not (-256.0 <= float(pos[1]) <= 512.0):
            pos = (spawn[0] + 0.5, spawn[1] + 0.2, spawn[2] + 0.5)
    gamemode = h["gamemode"]
    # 1.26 在新玩家 StartGame 里可能先给 fallback(5)，1.16 客户端会当成未知模式；
    # 服务端实际是 survival，先落成 survival，后续 SetPlayerGameType 再纠正。
    if gamemode not in (0, 1, 2, 3, 4, 6):
        gamemode = 0
    w = Writer()
    w.blockpos_version = 419
    w.varlong(h["eid"]); w.uvarlong(h["rid"]); w.varint(gamemode)
    w.vec3(pos); w.vec2(h["rot"])

    # LevelSettings (419)
    w.varint(0)                    # seed
    w.i16(0)                       # spawn biome type
    w.string("")                   # custom biome name
    w.varint(0)                    # dimension id
    w.varint(1)                    # generator
    w.varint(gamemode)             # level gamemode
    w.varint(1)                    # difficulty
    w.blockpos(spawn)
    w.bool(True)                   # achievements disabled
    w.varint(0)                    # day cycle stop
    w.varint(0)                    # edu edition offers
    w.bool(False)                  # edu features
    w.string("")                   # education production id
    w.f32(0.0); w.f32(0.0)         # rain / lightning
    w.bool(False)                  # platform locked
    w.bool(True)                   # multiplayer
    w.bool(True)                   # lan
    w.varint(0); w.varint(0)       # xbl / platform broadcast
    w.bool(True)                   # commands
    w.bool(False)                  # texture packs required
    w.uvarint(0)                   # gamerules
    w.i32(0)                       # experiments (i32LE)
    w.bool(False)                  # experiments previously toggled
    w.bool(False)                  # bonus chest
    w.bool(False)                  # starting with map
    w.varint(1)                    # player permission
    w.i32(4)                       # chunk tick range
    w.bool(False)                  # behavior locked
    w.bool(False)                  # resource locked
    w.bool(False)                  # from locked world template
    w.bool(False)                  # msa gamertags only
    w.bool(False)                  # from world template
    w.bool(False)                  # world template option locked
    w.bool(False)                  # only spawning v1 villagers
    w.string(info.get("version", "1.16.201"))  # vanilla version
    w.i32(0); w.i32(0)             # limited world width / height
    w.bool(False)                  # nether type
    w.bool(False)                  # force experimental gameplay (optional absent)

    w.string(info.get("level_id", "Bedrock level"))
    w.string(info.get("level_name", "Endstone Server"))
    w.string("")                   # premium template
    w.bool(False)                  # trial
    w.varint(0)                    # authoritative movement mode
    w.i64(int(info.get("tick", 0) or 0))  # current tick，必须贴近服务端，否则 AuthInput 被判过期
    w.varint(0)                    # enchantment seed

    w.uvarint(0)                   # block properties
    w.uvarint(0)                   # item definitions
    w.string("")                   # multiplayer correlation id
    w.bool(False)                  # inventories server authoritative
    return w.getvalue()


def level_chunk_decode(r, ver):
    """LevelChunk 线格式。1.18.11（475）起 sub_chunk_count == -2 时跟一个 u16 highest_subchunk_count；
    1.26.40（2168）起 highest 变为独立 option(zigzag32)，blobs 改成必写数组。"""
    o = {"x": r.varint(), "z": r.varint()}
    if ver >= 649:
        o["dimension_id"] = r.varint()
    sub = r.uvarint()
    if 475 <= ver < 2168 and sub == 0xFFFFFFFE:
        o["subchunks"] = -2
        o["highest_subchunk_count"] = r.u16()
    else:
        o["subchunks"] = sub
    if ver >= 2168:
        if r.bool():
            o["highest_subchunk_count"] = r.varint()
    o["caching"] = r.bool()
    if ver >= 2168:
        n = r.uvarint()
        if n:
            o["blobs"] = [r.i64() for _ in range(n)]
    elif o["caching"]:
        n = r.uvarint()
        o["blobs"] = [r.i64() for _ in range(n)]
    o["data"] = r.bytes(r.uvarint())
    if ver >= 2225:
        o["client_biome_update"] = r.bool()
    return o


def level_chunk_encode(w, o, ver):
    w.varint(o["x"]); w.varint(o["z"])
    if ver >= 649:
        w.varint(o.get("dimension_id", 0))
    sub = o.get("subchunks", 0)
    if ver >= 2168:
        w.uvarint(sub & 0xFFFFFFFF)
        if "highest_subchunk_count" in o:
            w.bool(True); w.varint(int(o["highest_subchunk_count"]))
        else:
            w.bool(False)
    elif 475 <= ver < 2168 and (sub == -2 or (sub & 0xFFFFFFFF) == 0xFFFFFFFE):
        w.uvarint(0xFFFFFFFE)
        w.u16(int(o.get("highest_subchunk_count", 0)))
    else:
        w.uvarint(sub)
    w.bool(o.get("caching", False))
    blobs = o.get("blobs", [])
    if ver >= 2168:
        w.uvarint(len(blobs))
        for b in blobs:
            w.i64(b)
    elif o.get("caching"):
        w.uvarint(len(blobs))
        for b in blobs:
            w.i64(b)
    data = o.get("data") or b""
    w.uvarint(len(data)); w.bytes(data)
    if ver >= 2225:
        w.bool(o.get("client_biome_update", False))


def player_action_decode(r, ver):
    o = {"rid": r.uvarlong(), "action": r.varint(), "pos": r.blockpos()}
    if ver >= 527:
        o["result_pos"] = r.blockpos()
    o["face"] = r.varint()
    return o


def player_action_encode(w, o, ver):
    w.uvarlong(o["rid"]); w.varint(o["action"]); w.blockpos(o["pos"])
    if ver >= 527:
        w.blockpos(o.get("result_pos", o["pos"]))
    w.varint(o["face"])


_CMD_OUTPUT_TYPES = ("none", "lastoutput", "silent", "alloutput", "dataset")


def _command_origin_decode(r, ver):
    if ver >= 898:
        return {"origin_name": r.string(), "uuid": r.uuid(), "request_id": r.string(), "player_id": r.i64()}
    origin = r.uvarint()
    o = {"origin": origin, "uuid": r.uuid(), "request_id": r.string(), "player_id": -1}
    if origin in (3, 4):
        o["player_id"] = r.varlong()
    return o


def _command_origin_encode(w, o, ver):
    o = dict(o or {})
    if ver >= 898:
        w.string(o.get("origin_name", "player"))
        w.uuid(o["uuid"])
        w.string(o.get("request_id", ""))
        w.i64(int(o.get("player_id", 0) or 0))
    else:
        origin = int(o.get("origin", 0))
        w.uvarint(origin)
        w.uuid(o["uuid"])
        w.string(o.get("request_id", ""))
        if origin in (3, 4):
            w.varlong(int(o.get("player_id", 0) or 0))


def command_request_decode(r, ver):
    o = {"command": r.string(), "origin": _command_origin_decode(r, ver), "internal": r.bool()}
    if ver >= 898:
        o["version"] = r.string()
    elif ver >= 567:
        o["version_int"] = r.varint()
        o["version"] = str(o["version_int"])
    else:
        o["version"] = "latest"
    return o


def command_request_encode(w, o, ver):
    w.string(o.get("command", ""))
    origin = dict(o.get("origin") or {})
    if ver >= 898 and "origin_name" not in origin:
        origin["origin_name"] = "player"
    _command_origin_encode(w, origin, ver)
    w.bool(bool(o.get("internal", False)))
    if ver >= 898:
        w.string(o.get("version") or "latest")
    elif ver >= 567:
        w.varint(int(o.get("version_int", 0)))


def command_output_decode(r, ver):
    origin = _command_origin_decode(r, ver)
    msgs = []
    if ver >= 898:
        kind = r.string()
        if kind not in _CMD_OUTPUT_TYPES:
            raise ValueError("未知命令输出类型 %s" % kind)
        out_type = _CMD_OUTPUT_TYPES.index(kind)
        success = r.u32()
        for _ in range(r.uvarint()):
            msg = {"message_id": r.string(), "internal": r.bool(), "params": r.array("string")}
            if ver >= 2259:
                msg["raw_message"] = r.string() if r.bool() else None
            msgs.append(msg)
        data = r.string() if r.bool() else None
    else:
        out_type = r.u8()
        success = r.uvarint()
        for _ in range(r.uvarint()):
            msgs.append({"internal": r.bool(), "message_id": r.string(), "params": r.array("string")})
        data = r.string() if out_type == 4 else None
    return {"origin": origin, "type": out_type, "success_count": success, "messages": msgs, "data": data}


def command_output_encode(w, o, ver):
    _command_origin_encode(w, o.get("origin") or {}, ver)
    out_type = int(o.get("type", 0))
    msgs = list(o.get("messages", []))
    data = o.get("data")
    if ver >= 898:
        w.string(_CMD_OUTPUT_TYPES[out_type])
        w.u32(int(o.get("success_count", 0)) & 0xFFFFFFFF)
        w.uvarint(len(msgs))
        for msg in msgs:
            w.string(msg.get("message_id", ""))
            w.bool(bool(msg.get("internal", False)))
            w.array(w.string, list(msg.get("params", [])))
            if ver >= 2259:
                raw = msg.get("raw_message")
                w.bool(raw is not None)
                if raw is not None:
                    w.string(raw)
        w.bool(data is not None)
        if data is not None:
            w.string(data)
    else:
        w.u8(out_type)
        w.uvarint(int(o.get("success_count", 0)))
        w.uvarint(len(msgs))
        for msg in msgs:
            w.bool(bool(msg.get("internal", False)))
            w.string(msg.get("message_id", ""))
            w.array(w.string, list(msg.get("params", [])))
        if out_type == 4:
            w.string(data or "")


def network_settings_decode(r, ver):
    o = {"compression_threshold": r.u16()}
    if ver >= 554:
        o["compression_algorithm"] = r.u16()
        o["throttle_enabled"] = r.bool()
        o["throttle_threshold"] = r.u8()
        o["throttle_scalar"] = r.f32()
    if ver >= 2259:
        o["sctp_profile"] = r.u8()
    return o


def network_settings_encode(w, o, ver):
    w.u16(int(o.get("compression_threshold", 0)))
    if ver >= 554:
        w.u16(int(o.get("compression_algorithm", 0)))
        w.bool(bool(o.get("throttle_enabled", False)))
        w.u8(int(o.get("throttle_threshold", 0)))
        w.f32(float(o.get("throttle_scalar", 0.0)))
    if ver >= 2259:
        w.u8(int(o.get("sctp_profile", 0)))


def _unsupported_decode(r, ver):
    raise NotImplementedError("该包走专用合成逻辑")


def _unsupported_encode(w, o, ver):
    raise NotImplementedError("该包走专用合成逻辑")


REGISTRY = {
    "TextPacket": {"id": 9, "decode": text_decode, "encode": text_encode},
    "PlayStatusPacket": {"id": 2, "decode": play_status_decode, "encode": play_status_encode},
    "DisconnectPacket": {"id": 5, "decode": disconnect_decode, "encode": disconnect_encode},
    "LoginPacket": {"id": 1, "decode": login_decode, "encode": login_encode},
    "SetTimePacket": {"id": 10, "decode": set_time_decode, "encode": set_time_encode},
    "SetDifficultyPacket": {"id": 60, "decode": set_difficulty_decode, "encode": set_difficulty_encode},
    "ChunkRadiusUpdatedPacket": {"id": 70, "decode": chunk_radius_decode, "encode": chunk_radius_encode},
    "ResourcePackClientResponsePacket": {"id": 8, "decode": rp_response_decode, "encode": rp_response_encode},
    "RequestNetworkSettingsPacket": {"id": 193, "decode": req_net_settings_decode, "encode": req_net_settings_encode},
    "NetworkSettingsPacket": {"id": 143, "decode": network_settings_decode, "encode": network_settings_encode},
    "AvailableCommandsPacket": {"id": 76, "decode": _available_commands_decode, "encode": _available_commands_encode},
    "CommandRequestPacket": {"id": 77, "decode": command_request_decode, "encode": command_request_encode},
    "CommandOutputPacket": {"id": 79, "decode": command_output_decode, "encode": command_output_encode},
    "SetPlayerGameTypePacket": {"id": 62, "decode": game_type_decode, "encode": game_type_encode},
    "LevelEventPacket": {"id": 25, "decode": level_event_decode, "encode": level_event_encode},
    "PlaySoundPacket": {"id": 86, "decode": play_sound_decode, "encode": play_sound_encode},
    "RespawnPacket": {"id": 45, "decode": respawn_decode, "encode": respawn_encode},
    "ContainerClosePacket": {"id": 47, "decode": container_close_decode, "encode": container_close_encode},
    "SetSpawnPositionPacket": {"id": 43, "decode": spawn_pos_decode, "encode": spawn_pos_encode},
    "MovePlayerPacket": {"id": 19, "decode": move_player_decode, "encode": move_player_encode},
    "TakeItemEntityPacket": {"id": 17, "decode": take_item_decode, "encode": take_item_encode},
    "AnimatePacket": {"id": 44, "decode": animate_decode, "encode": animate_encode},
    "SetHealthPacket": {"id": 42, "decode": set_health_decode, "encode": set_health_encode},
    "BlockEventPacket": {"id": 26, "decode": block_event_decode, "encode": block_event_encode},
    "ContainerOpenPacket": {"id": 46, "decode": container_open_decode, "encode": container_open_encode},
    "ContainerSetDataPacket": {"id": 51, "decode": container_data_decode, "encode": container_data_encode},
    "PlayerActionPacket": {"id": 36, "decode": player_action_decode, "encode": player_action_encode},
    "SetEntityMotionPacket": {"id": 40, "decode": entity_motion_decode, "encode": entity_motion_encode},
    "SetCommandsEnabledPacket": {"id": 59, "decode": commands_enabled_decode, "encode": commands_enabled_encode},
    "SetDefaultGameTypePacket": {"id": 105, "decode": default_game_type_decode, "encode": default_game_type_encode},
    "SetEntityLinkPacket": {"id": 41, "decode": entity_link_decode, "encode": entity_link_encode},
    "ModalFormRequestPacket": {"id": 100, "decode": modal_form_decode, "encode": modal_form_encode},
    "ShowCreditsPacket": {"id": 75, "decode": show_credits_decode, "encode": show_credits_encode},
    "SetEntityDataPacket": {"id": 39, "decode": set_entity_data_decode, "encode": set_entity_data_encode},
    "RequestChunkRadiusPacket": {"id": 69, "decode": chunk_radius_req_decode, "encode": chunk_radius_req_encode},
    "PlayerActionPacket": {"id": 36, "decode": player_action_decode, "encode": player_action_encode},
    "UpdateBlockPacket": {"id": 21, "decode": update_block_decode, "encode": update_block_encode},
    "RemoveActorPacket": {"id": 14, "decode": remove_actor_decode, "encode": remove_actor_encode},
    "MobEffectPacket": {"id": 28, "decode": mob_effect_decode, "encode": mob_effect_encode},
    "BlockPickRequestPacket": {"id": 34, "decode": block_pick_decode, "encode": block_pick_encode},
    "UpdatePlayerGameTypePacket": {"id": 151, "decode": update_player_game_type_decode, "encode": update_player_game_type_encode},
    "NetworkChunkPublisherUpdatePacket": {"id": 121, "decode": chunk_publisher_decode, "encode": chunk_publisher_encode},
    "SetLastHurtByPacket": {"id": 96, "decode": last_hurt_by_decode, "encode": last_hurt_by_encode},
    "StartGamePacket": {"id": 11, "decode": start_game_decode, "encode": start_game_encode},
    "ResourcePacksInfoPacket": {"id": 6, "decode": _unsupported_decode, "encode": _unsupported_encode},
    "ResourcePackStackPacket": {"id": 7, "decode": _unsupported_decode, "encode": _unsupported_encode},
    "AddItemEntityPacket": {"id": 15, "decode": add_item_entity_decode, "encode": add_item_entity_encode},
    "AddPlayerPacket": {"id": 12, "decode": add_player_decode, "encode": add_player_encode},
    "LevelChunkPacket": {"id": 58, "decode": level_chunk_decode, "encode": level_chunk_encode},
}


def flat_chunk_116(x=0, z=0, biome=0):
    """合法但简单的 1.16 v8 区块：y=64..79 一层石头，其余空气。"""
    out = bytearray([16])
    for section in range(16):
        state = 5899 if section == 4 else 134
        out += bytes([8, 1, 1, 0])
        out += int(state).to_bytes(4, "little", signed=True)
        out += b"\x00"
    out += bytes([biome]) * 256
    return bytes(out)


def start_game_modern(data: bytes, info: dict | None = None, target_ver: int = 431) -> bytes:
    """把 1.26 的 StartGame 头部 + 现场信息，按 428–775 任一版本的布局重写。

    428 起多了移动同步设置，440 起末尾带 server_engine，465 起带 edu 分享链接，
    475/503/527 调整 seed、方块校验和、玩家 NBT 和地图模板 UUID，
    534/544/567/582/589/671/685 逐步加字段；这里按版本逐项写齐。
    """
    info = info or {}
    h = start_game_header(data)
    ver = int(target_ver)
    spawn = info.get("spawn", (0, 64, 0))
    # 1.18 以前的世界高度只有 0..255：BDS 的 -64..319 映射到 0..255，玩家 y 也 +64。
    if ver < 475:
        spawn = (int(spawn[0]), int(spawn[1]) + 64, int(spawn[2]))
        pos = (spawn[0] + 0.5, spawn[1] + 1.2, spawn[2] + 0.5)
    else:
        pos = h["pos"]
        # 1.26.65 预览版的 StartGame 里 player_position.y 会带异常偏移（如 32769.6），
        # 超出世界高度范围时用现场扫到的出生点重建，避免把客户端放到天上。
        if not (-256.0 <= float(pos[1]) <= 512.0):
            pos = (spawn[0] + 0.5, spawn[1] + 0.2, spawn[2] + 0.5)
    gamemode = h["gamemode"]
    if gamemode not in (0, 1, 2, 3, 4, 6):
        gamemode = 0
    w = Writer()
    # BlockCoordinates.y 在 1.26.10（944）起改成 zigzag32；StartGame 的 spawn_position 按目标协议编码。
    w.blockpos_version = ver
    w.varlong(h["eid"]); w.uvarlong(h["rid"]); w.varint(gamemode)
    w.vec3(pos); w.vec2(h["rot"])

    # ---- LevelSettings ----
    if ver >= 503:
        w.i64(0)                 # seed: long LE
    else:
        w.varint(0)              # seed: varint
    w.i16(0)                     # spawn biome type
    w.string("")                 # custom biome name
    w.varint(0)                  # dimension id
    w.varint(1)                  # generator
    w.varint(gamemode)           # level gamemode
    if ver >= 671:
        w.bool(False)            # hardcore
    w.varint(1)                  # difficulty
    w.blockpos(spawn)
    w.bool(True)                 # achievements disabled
    if ver >= 534:
        if ver >= 671:
            w.varint(0)          # editor world type (enum)
        else:
            w.bool(False)        # editor world type (bool)
        if ver >= 582:
            w.bool(False)        # created in editor
            w.bool(False)        # exported from editor
        if ver >= 2225:
            w.u8(0)              # editor_level_migration_version (0 = legacy)
    w.varint(0)                  # day cycle stop
    w.varint(0)                  # edu edition offers
    w.bool(False)                # edu features
    w.string("")                 # education production id
    w.f32(0.0); w.f32(0.0)       # rain / lightning
    w.bool(False)                # platform locked
    w.bool(True)                 # multiplayer
    w.bool(True)                 # lan
    w.varint(0); w.varint(0)     # xbl / platform broadcast
    w.bool(True)                 # commands
    w.bool(False)                # texture packs required
    w.uvarint(0)                 # gamerules
    w.i32(0)                     # experiments (i32LE count)
    w.bool(False)                # experiments previously toggled
    w.bool(False)                # bonus chest
    w.bool(False)                # starting with map
    w.varint(1)                  # player permission
    w.i32(4)                     # chunk tick range
    w.bool(False); w.bool(False) # behavior / resource locked
    w.bool(False); w.bool(False); w.bool(False); w.bool(False)  # templates / msa
    w.bool(False)                # only spawning v1 villagers
    if ver >= 544:
        w.bool(False); w.bool(False)  # disabling personas / custom skins
    if ver >= 567:
        w.bool(False)            # emote chat muted
    w.string(info.get("version", "1.16.201"))
    w.i32(0); w.i32(0)           # limited world width / height
    w.bool(False)                # nether type
    if ver >= 465:
        w.string(""); w.string("")  # edu shared uri button / link
    w.bool(False)                # force experimental gameplay (optional absent)
    if ver >= 544:
        w.u8(0)                  # chat restriction level
        w.bool(False)            # disabling player interactions
    if 685 <= ver < 924:
        w.string(""); w.string(""); w.string("")  # serverId / worldId / scenarioId
        if ver >= 818:
            w.string("")         # owner_identifier（1.21.90 起）
    if ver >= 1001:
        w.varint(0)              # server_editor_connection_policy
        w.bool(False)            # allow_anonymous_block_drops_in_editor_worlds

    # ---- 尾部公共字段 ----
    w.string(info.get("level_id", "Bedrock level"))
    w.string(info.get("level_name", "Endstone Server"))
    w.string("")                 # premium template
    w.bool(False)                # trial
    if ver < 818:
        w.varint(0)              # authoritative movement mode
    w.varint(0)                  # rewind history size
    w.bool(False)                # server authoritative block breaking
    w.i64(int(info.get("tick", 0) or 0))
    w.varint(0)                  # enchantment seed
    w.uvarint(0)                 # block properties
    if ver < 776:
        w.uvarint(0)             # itemstates（1.21.60 起移出 StartGame）
    w.string("")                 # multiplayer correlation id
    w.bool(False)                # inventories server authoritative
    if ver >= 440:
        w.string("")             # server engine
    if ver >= 527:
        w.nbt(b"\x0a\x00\x00")   # 空 player property NBT compound
        w.i64(0)                 # block registry checksum
        w.uuid(b"\x00" * 16)     # world template id
    elif ver >= 475:
        w.i64(0)                 # block registry checksum
    if ver >= 544:
        w.bool(False)            # client side generation enabled
    if ver >= 582:
        w.bool(False)            # block network ids hashed
    if ver >= 589:
        w.bool(False)            # server_controlled_sound
    if 827 <= ver <= 860:
        w.bool(False)            # tick_death_systems（1.21.100–1.21.124）
    if ver == 1001:
        w.bool(False)            # is_chat_logging（只在 1.26.30 存在）
    if ver >= 924:
        w.bool(False)            # has_server_join_info
        # server_join_info 是 switch：has_server_join_info=false 时不写
        w.string("")             # server_identifier
        w.string("")             # scenario_identifier
        w.string("")             # world_identifier
        w.string("")             # owner_identifier
    return w.getvalue()


def resource_packs_info_for(ver: int) -> bytes:
    """各版本的空资源包信息（无资源包）。"""
    w = Writer()
    if ver >= 766:
        # 1.21.50 起改成 world_template + texture_packs 的新布局。
        w.bool(False)            # must_accept
        w.bool(False)            # has_addons
        w.bool(False)            # has_scripts
        if ver >= 818:
            w.bool(False)        # disable_vibrant_visuals
        w.uuid(b"\x00" * 16)    # world_template.uuid
        w.string("")             # world_template.version
        w.i16(0)                 # texture_packs（li16 计数）
        return w.getvalue()
    w.bool(False)                # forced to accept
    if ver >= 662:
        w.bool(False)            # has addon packs
    w.bool(False)                # scripting enabled
    if ver >= 448:
        w.bool(False)            # forcing server packs enabled
    w.i16(0); w.i16(0)           # behavior / resource pack counts
    if ver >= 618:
        w.uvarint(0)             # CDN entries
    return w.getvalue()


def resource_pack_stack_for(ver: int, version: str = "1.16.201") -> bytes:
    """各版本的空资源包栈；1.21.130 起去掉了 behavior_packs 段。"""
    w = Writer()
    w.bool(False)                # forced to accept
    if ver >= 898:
        w.uvarint(0)             # resource_packs
    else:
        w.uvarint(0); w.uvarint(0)  # behavior_packs / resource_packs
    w.string(version)
    w.i32(0)                     # experiments (i32LE)
    w.bool(False)                # experiments previously toggled
    if ver >= 671:
        w.bool(False)            # has editor packs
    return w.getvalue()
