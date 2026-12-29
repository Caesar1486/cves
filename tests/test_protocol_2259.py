"""协议 2259（1.26.71）字段回归：用 bedrock_protocol 的真实编码器当基准。

标准库 unittest，退出码非 0 表示失败；CI 会跑。
"""
import importlib
import bedrock_protocol as bp
import os
import sys
import unittest
import uuid

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from cvstone.primitives import Reader, Writer
from cvstone.schema import packets as pk
from cvstone.translator import translate


def _mod(ver):
    return importlib.import_module("bedrock_protocol.v%d" % ver)


class Protocol2259Test(unittest.TestCase):
    def test_text_2259_queue_and_translation(self):
        mod = _mod(2259)
        cases = [
            (0, pk.T_RAW, {"type": 0, "message": "hello"}),
            (1, pk.T_CHAT, {"type": 1, "author": "bob", "message": "hello"}),
            (3, pk.T_POPUP, {"type": 3, "message": "%s", "params": ["a"]}),
            (6, pk.T_SYSTEM, {"type": 6, "message": "sys"}),
        ]
        for _id, typ, kw in cases:
            p = mod.packets[9]()
            p.localize = False
            p.xuid = "1"
            p.platform_id = "w"
            p.filtered_message = None
            cls = mod.packets[9]
            if typ == pk.T_POPUP:
                p.body = cls.MessageAndParams(queue=True, **kw)
            elif typ == pk.T_CHAT:
                p.body = cls.AuthorAndMessage(**kw)
            else:
                p.body = cls.MessageOnly(**kw)
            raw = mod.encode(p)
            out = translate(raw, 2259, 422, "TextPacket")
            self.assertIsNotNone(out, "Text 2259 翻译失败")
            w = Writer()
            pk.text_encode(w, pk.text_decode(Reader(raw), 2259), 422)
            self.assertEqual(out, w.getvalue())
            if typ == pk.T_POPUP:
                self.assertEqual(pk.text_decode(Reader(raw), 2259)["queue"], True)

    def test_text_898_named_format(self):
        mod = _mod(898)
        p = mod.packets[9]()
        p.localize = False
        p.xuid = "1"
        p.platform_id = "w"
        p.filtered_message = None
        p.body = mod.packets[9].AuthorAndMessage(type=1, author="bob", message="hi")
        raw = mod.encode(p)
        # 898 的 Named 格式在类型字节前有 chat/whisper/announcement 三个分类名。
        self.assertIn(b"chat", raw[:20])
        out = translate(raw, 898, 422, "TextPacket")
        self.assertIsNotNone(out)
        obj = pk.text_decode(Reader(raw), 898)
        self.assertEqual(obj["type"], 1)
        self.assertEqual(obj["source"], "bob")

    def test_text_685_filtered_string(self):
        w = Writer()
        pk.text_encode(w, {"type": 0, "needs_translation": False, "message": "hi",
                           "xuid": "1", "platform": "w", "filtered": "f"}, 685)
        obj = pk.text_decode(Reader(w.getvalue()), 685)
        self.assertEqual(obj["filtered"], "f")
        self.assertEqual(Reader(w.getvalue()).remaining() if False else obj["message"], "hi")

    def test_play_sound_2259(self):
        mod = _mod(2259)
        p = mod.packets[86]()
        p.name = "random.click"
        p.pos = bp.BlockPos(x=1, y=64, z=-2)
        p.volume = 0.5
        p.pitch = 1.2
        p.loop_count = 3
        p.bypass_listener_range_check = True
        p.server_sound_handle = 1234567890123
        p.playback_position_seconds = 0.25
        p.start_delay_seconds = 0.1
        p.attach_options = None
        raw = mod.encode(p)
        out = translate(raw, 2259, 422, "PlaySoundPacket")
        self.assertIsNotNone(out)
        r = Reader(out)
        self.assertEqual(r.string(), "random.click")
        self.assertEqual(r.blockpos(), (1, 64, -2))
        self.assertAlmostEqual(r.f32(), 0.5, places=5)
        self.assertAlmostEqual(r.f32(), 1.2, places=4)
        self.assertEqual(r.i, len(out))
        rd = Reader(raw); rd.blockpos_version = 2259
        obj = pk.play_sound_decode(rd, 2259)
        self.assertEqual(obj["loop_count"], 3)
        self.assertEqual(obj["attach_entity"], None)
        self.assertAlmostEqual(obj["start_delay"], 0.1, places=5)

    def test_network_settings_2259(self):
        mod = _mod(2259)
        p = mod.packets[143]()
        p.compression_threshold = 256
        p.compression_algorithm = 0
        p.client_throttle_enabled = True
        p.client_throttle_threshold = 5
        p.client_throttle_scalar = 1.5
        p.sctp_recovery_profile = 1
        raw = mod.encode(p)
        obj = pk.network_settings_decode(Reader(raw), 2259)
        self.assertEqual(obj["sctp_profile"], 1)
        w = Writer()
        pk.network_settings_encode(w, obj, 2259)
        self.assertEqual(w.getvalue(), raw)

    def test_command_request_old_to_2259(self):
        u = uuid.UUID("12345678-1234-5678-1234-567812345678").bytes
        w = Writer()
        w.string("/say hi")
        w.uvarint(0)  # PLAYER
        w.uuid(u)
        w.string("req-1")
        w.bool(False)
        raw = translate(w.getvalue(), 422, 2259, "CommandRequestPacket")
        self.assertIsNotNone(raw)
        mod = _mod(2259)
        decoded = mod.decode(mod.packets[77], raw)
        self.assertEqual(decoded.command, "/say hi")
        self.assertEqual(decoded.internal_source, False)
        self.assertEqual(int(decoded.version), int(bp.CurrentCmdVersion.LATEST))
        self.assertEqual(str(decoded.origin.request_id), "req-1")

    def test_command_output_2259_to_old(self):
        mod = _mod(2259)
        u = uuid.UUID("12345678-1234-5678-1234-567812345678")
        p = mod.packets[79]()
        od = p.origin_data
        od.type = bp.CommandOriginType.PLAYER
        od.uuid = u
        od.request_id = "req-1"
        od.player_id = 0
        p.origin_data = od
        out = p.output
        out.type = bp.CommandOutputType.LAST_OUTPUT
        out.success_count = 1
        out.messages = [bp.CommandOutputMessage(message_id="commands.generic.ok",
                                                successful=False, params=["a"],
                                                raw_message="raw text")]
        out.data = None
        p.output = out
        raw = mod.encode(p)
        old = translate(raw, 2259, 422, "CommandOutputPacket")
        self.assertIsNotNone(old)
        r = Reader(old)
        self.assertEqual(r.uvarint(), 0)          # PLAYER
        self.assertEqual(len(r.uuid()), 16)
        self.assertEqual(r.string(), "req-1")
        self.assertEqual(r.u8(), 1)               # LAST_OUTPUT
        self.assertEqual(r.uvarint(), 1)          # success_count
        self.assertEqual(r.uvarint(), 1)          # messages
        self.assertFalse(r.bool())
        self.assertEqual(r.string(), "commands.generic.ok")
        self.assertEqual(r.array("string"), ["a"])
        self.assertEqual(r.i, len(old))
        # raw_message 字段 2259 才有，422 不写
        self.assertNotIn(b"raw text", old)

    def test_add_player_passenger_2259(self):
        w = Writer()
        w.blockpos_version = 2259
        w.uuid(b"\x01" * 16)
        w.string("Rider")
        w.uvarlong(77)
        w.string("")
        w.vec3((1.0, 64.0, 2.0))
        w.vec3((0.0, 0.0, 0.0))
        w.vec3((0.0, 0.0, 0.0))
        w.i16(0); w.u16(0); w.varint(0); w.bool(False); w.uvarint(0); w.uvarint(0)
        w.varint(0)
        w.uvarint(0)  # meta
        w.uvarint(0); w.uvarint(0)  # properties
        w.i64(123); w.u8(1); w.u8(0)
        w.u8(0)  # abilities
        w.uvarint(0)  # links
        # 2259 骑乘方块：bool true + blockpos + vec3 + f32 + f32 + u8 + u64 + uuid
        w.bool(True)
        w.blockpos((2, 64, 3))
        w.vec3((0.0, 1.0, 0.0))
        w.f32(0.0); w.f32(0.0); w.u8(0)
        w.u64(12345); w.uuid(b"\x02" * 16)
        w.string("Android"); w.i32(1)
        raw = w.getvalue()
        rd = Reader(raw); rd.blockpos_version = 2259
        self.assertIsNotNone(pk.add_player_decode(rd, 2259)["passenger"])
        out = translate(raw, 2259, 422, "AddPlayerPacket")
        self.assertIsNotNone(out)
        r = Reader(out)
        self.assertEqual(r.uuid(), b"\x01" * 16)
        self.assertEqual(r.string(), "Rider")
        # 422 AddPlayer 不带骑乘块，但设备字段仍要落在正确位置
        rd = Reader(raw); rd.blockpos_version = 2259
        obj = pk.add_player_decode(rd, 2259)
        self.assertEqual(obj["device"], "Android")
        self.assertEqual(obj["passenger"]["block_type"], 12345)


if __name__ == "__main__":
    unittest.main(verbosity=2)