"""AvailableCommands / CommandRequest / CommandOutput 跨版本回归（不依赖 Node）。"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cvstone.commands.available import decode_available_commands, encode_available_commands
from cvstone.primitives import Reader, Writer
from cvstone.schema.packets import REGISTRY
from cvstone.versions import CLIENT_VERSIONS


def _sample_commands():
    return {
        "values_len": 2,
        "enum_values": ["aimassist", "alloutput"],
        "chained_values": [],
        "suffixes": ["L"],
        "enums": [{"name": "CommandPermissionLevel", "values": [0, 1]}],
        "chained_subcommands": [],
        "commands": [{
            "name": "aimassist",
            "description": "commands.aimassist.description",
            "flags": 0,
            "permission": "normal",
            "alias": -1,
            "chained_offsets": [],
            "overloads": [{"chaining": False, "params": [{
                "name": "target", "value_type": 8, "enum_type": 16,
                "optional": False, "options": 0,
            }]}],
        }, {
            "name": "say",
            "description": "commands.say.description",
            "flags": 0,
            "permission": "normal",
            "alias": -1,
            "chained_offsets": [],
            "overloads": [{"chaining": False, "params": [{
                "name": "message", "value_type": 55, "enum_type": 16,
                "optional": False, "options": 0,
            }]}],
        }],
        "dynamic_enums": [{"name": "TestDynamic", "values": ["a", "b"]}],
        "constraints": [{"value_index": 0, "enum_index": 0, "constraints": [1]}],
    }


def test_available_commands_roundtrip_all_versions():
    src = _sample_commands()
    for ver in sorted(CLIENT_VERSIONS):
        if ver < 422:
            continue
        w = Writer()
        encode_available_commands(w, src, ver)
        out = decode_available_commands(Reader(w.getvalue()), ver)
        assert [c["name"] for c in out["commands"]] == ["aimassist", "say"], ver
        assert out["commands"][0]["overloads"][0]["params"][0]["value_type"] > 0, ver
        assert len(out["dynamic_enums"]) == 1, ver


def test_command_request_targets_parse_back():
    req = {
        "command": "/say hi",
        "origin": {"origin": 0, "uuid": b"\x00" * 16, "request_id": "r1", "player_id": 0},
        "internal": False,
        "version": "52",
        "version_int": 52,
    }
    for ver in sorted(CLIENT_VERSIONS):
        if ver < 422:
            continue
        w = Writer()
        REGISTRY["CommandRequestPacket"]["encode"](w, dict(req), ver)
        out = REGISTRY["CommandRequestPacket"]["decode"](Reader(w.getvalue()), ver)
        assert out["command"] == "/say hi", ver
        assert out["internal"] is False, ver


def test_command_output_targets_parse_back():
    out_in = {
        "origin": {"origin": 0, "uuid": b"\x00" * 16, "request_id": "r1", "player_id": 0},
        "type": 3,
        "success_count": 1,
        "messages": [{"message_id": "commands.help.header", "internal": True, "params": ["1"]}],
        "data": None,
    }
    for ver in sorted(CLIENT_VERSIONS):
        if ver < 422:
            continue
        w = Writer()
        REGISTRY["CommandOutputPacket"]["encode"](w, dict(out_in), ver)
        out = REGISTRY["CommandOutputPacket"]["decode"](Reader(w.getvalue()), ver)
        assert out["type"] == 3, ver
        assert out["messages"][0]["message_id"] == "commands.help.header", ver


def test_unknown_value_type_falls_back_to_string():
    src = _sample_commands()
    src["commands"] = [{
        "name": "demo", "description": "d", "flags": 0, "permission": "normal",
        "alias": -1, "chained_offsets": [],
        "overloads": [{"chaining": False, "params": [
            {"name": "who", "value_type": 8, "enum_type": 16, "optional": False, "options": 0},
            {"name": "extra", "value_type": 56, "enum_type": 16, "optional": True, "options": 0},
        ]}],
    }]
    w = Writer()
    encode_available_commands(w, src, 422)
    out = decode_available_commands(Reader(w.getvalue()), 422)
    params = out["commands"][0]["overloads"][0]["params"]
    assert params[0]["value_type"] == 8, params
    assert params[1]["value_type"] == 44, params


def test_low_source_value_type_normalization():
    src = _sample_commands()
    # 以 422 作为源端编码：target 编号是 6；解码后再编码到 422 必须还是 6。
    w = Writer()
    encode_available_commands(w, src, 422)
    mid = decode_available_commands(Reader(w.getvalue()), 422)
    assert mid["commands"][0]["overloads"][0]["params"][0]["value_type"] == 8, mid
    w2 = Writer()
    encode_available_commands(w2, mid, 422)
    out = decode_available_commands(Reader(w2.getvalue()), 422)
    assert out["commands"][0]["overloads"][0]["params"][0]["value_type"] == 8, out


def test_itemv4_empty_has_extra_prefix():
    # ItemV4 的 extra 即使物品为空也带一个长度前缀 0。
    from cvstone.schema.items import item_decode, item_encode
    w = Writer()
    w.i16(0); w.u16(0); w.varint(0); w.bool(False); w.uvarint(0); w.uvarint(0)
    w.u8(7)
    r = Reader(w.getvalue())
    item = item_decode(r, 2225)
    assert item["id"] == 0, item
    assert r.u8() == 7
    w2 = Writer()
    item_encode(w2, item, 2225)
    assert len(w2.getvalue()) == 8 and w2.getvalue()[-1] == 0, w2.getvalue()
    w3 = Writer()
    item_encode(w3, item, 422)
    assert w3.getvalue() == b"\x00", w3.getvalue()


def test_add_player_1_26_65_metadata_abilities():
    from pathlib import Path
    from cvstone.schema.packets import add_player_decode, add_player_encode
    raw = (Path(__file__).parent / "data" / "addplayer_2225.bin").read_bytes()
    r = Reader(raw); r.blockpos_version = 2225
    o = add_player_decode(r, 2225)
    assert r.i == len(raw), (r.i, len(raw))
    assert len(o["meta"]) == 80
    assert o["device"] == "d2e20797-2c7b-31cb-90be-0c5265780d4a"
    assert len(o["abilities"]) == 2 and "vertical_fly_speed" in o["abilities"][1]
    for ver in (422, 567, 630, 776, 2225):
        w = Writer(); add_player_encode(w, o, ver)
        r2 = Reader(w.getvalue()); r2.blockpos_version = ver
        o2 = add_player_decode(r2, ver)
        assert r2.i == len(w.getvalue()), (ver, r2.i, len(w.getvalue()))


if __name__ == "__main__":
    test_available_commands_roundtrip_all_versions()
    test_command_request_targets_parse_back()
    test_command_output_targets_parse_back()
    test_unknown_value_type_falls_back_to_string()
    test_low_source_value_type_normalization()
    test_itemv4_empty_has_extra_prefix()
    test_add_player_1_26_65_metadata_abilities()
    print("test_commands ok")
