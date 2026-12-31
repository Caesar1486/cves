# Changelog

本项目遵循 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/) 规范，
版本号遵循 [Semantic Versioning](https://semver.org/lang/zh-CN/)。

## [1.4.10] - 2026-12-31

### Fixed

- 服务端协议低于 2168 时，网关合成的 `ResourcePackClientResponsePacket` 改写成旧布局（u8 状态 + u16 包数量），避免旧版 BDS 以协议错误断开。
- 客户端协议为 2168（1.26.40）或服务端协议低于 2169 时，CVES 消费并取消网关合成的 1.26 布局 `PlayerAuthInputPacket`，不再交给 BDS 按会话协议重复解析导致 reason 90 断开。

### Changed

- 内置网关端口配置更灵活：`listen_port` 可改成任意可用 UDP 端口；`upstream_port = 0` 时自动读取服务端实际注册端口并写入 `plugins/cves/gateway/config.json`，服务端换成自定义 `server-port` 时无需再手动改插件配置。
- 配置模板补全端口说明；多服务端测试改用非默认端口轮换，确认不依赖 19132 / 19140 固定端口。

## [1.4.9] - 2026-12-31

### Added

- 支持 1.16.100（协议 419）：网关 `PROTO_TO_VERSION` 补上 419 映射，登录与 StartGame 复用 1.16.201 布局与数据表，协议号保持 419。
- 新增 `tools/patch_client_116100.js`，为本地 `bedrock-protocol` 客户端补 1.16.100 schema，供 419 进服测试使用。

### Fixed

- 1.16.100 客户端经网关接入不再因为 `protocol 419` 没有版本映射而失败。在 Endstone 0.11.10 + BDS 1.26.45 上实测：join → start_game → 98 个区块 → spawn。

## [1.4.8] - 2026-12-31

### Fixed

- 网关合成的 `PlayerAuthInput` 改为按客户端实际协议序列化：1.26.51（2193）的 `PlayerAuthInput` 与 1.26.45/1.26.60 布局不同（`input_data` 去掉 option 包装，`*_presence` 合并进各 option 字段），此前固定按上游 1.26.45 布局编码会导致 26.45 服务端上 1.26.51 客户端进服位置异常、拿不到 `player_spawn` 并断开。
- 1.26.51 客户端经网关接入 26.45 服务端不再依赖 `input_data` 兼容布局，服务端可正常完成玩家生成与区块同步。
- 补齐 2259 `AddPlayerPacket` 骑乘方块的 `BlockType(u64) + PackUUID(16B)` 解码与编码，1.26.70 服务端下发骑乘玩家数据时不再错位；回归测试 `tests/test_protocol_2259.py` 8 项全过。

## [1.4.7] - 2026-12-31

### Fixed

- 2168+ 服务端向 2168 以下客户端跨代时，整包丢弃 `CraftingDataPacket`（ID 52）和 `CreativeContentPacket`（ID 145）：1.26.40 起配方表和创造物品栏都换成新布局，旧网关按 1.26.30 schema 解析会抛 `ItemLegacy`/`ItemExtraDataWithoutBlockingTick` 越界错误并断线；两包都不是进服与区块同步的必需数据。
- 旧协议会话（<2168，含 1.26.30 / 1001）收到网关合成的 1.26 布局 `PlayerAuthInput` 时，由 CVES 消费挖掘动作后取消该包，不再交给 BDS 按旧声明协议重复解码，修复 26.45 服务端上 1.26.30 客户端进服约 1 秒后被断开的问题。

## [1.4.6] - 2026-12-30

### Fixed

- `StartGame` 的 `spawn_position` 按目标协议编码 `BlockCoordinates.y`：1.26.10（944）起 y 改为 zigzag32，1.26.60 客户端经网关接入时不再因出生点 y 解码成一半而导致玩家被放到异常高度。

## [1.4.5] - 2026-12-30

### Fixed

- `LevelChunkPacket` 1.18.11（475）起的 `sub_chunk_count == -2` 头部：补读 `u16 highest_subchunk_count`，并在目标版本编码时按对应格式写回（1.21.130 → 1.21.60–1.21.124 等跨版本区块不再被截成空包）。
- 1.21.100–1.21.124（827–860）目标保留 1.21.130 服务端原始 StartGame，并在末尾插入 `tick_death_systems` 字段，避免现代客户端卡在加载阶段或方块表丢失。
- Endstone 0.10 没有 `BlockType` 注册表时从 BDS `resource_packs/vanilla/blocks.json` 预载默认方块态，1.21.130 服务端启动即可拿到完整地形方块名。
- 1.16–1.21.130 服务端测试矩阵重新验证通过 1.21.130 上 1.16.201–1.21.130 客端进服与区块加载。

## [1.4.1] - 2026-12-30

### Changed

- 对外名称由 CVStone 改为 CVES（Endstone 缩写 ES），Python 包改为 `endstone-cves`，模块和配置目录改为 `cves` / `plugins/cves/`，仓库地址同步改为 `github.com/Caesar1486/cves`。

### Fixed

- `ResourcePackClientResponsePacket` 的 1.26 新布局只在协议 ≥ 2168 时启用，1.21.130（898）继续使用旧版 `u8 + u16` 布局。
- 网关认证包序列化器和反序列化器改为按 `upstream_version` 创建，不再写死 1.26.60；1.21.130、26.45、26.52 这类旧版 BDS 也能收到与自身版本匹配的 `PlayerAuthInput`。
- 网关修复新旧版本资源包响应状态映射：旧版 BDS 透传 `have_all_packs → completed`，1.26 客户端连旧版 BDS 时把 `completed` 映射为旧版枚举值 4。

## [1.4.0] - 2026-12-30

### Added

- 客户端协议覆盖扩到 1.16.201–1.26.70（协议 422–2259），新增 `cves/versions.py` 作为协议与版本名、网关版本映射的唯一来源。
- `AvailableCommandsPacket(76)` 1.26 → 422–2259 全版本编解码：flags、权限、枚举值宽度、chained subcommands、suffixes、参数 `value_type` / `enum_type` 按目标协议重写；未知 `value_type` 降级为 `string`，低版本源端按对应编号表归一化。
- `CommandRequestPacket` / `CommandOutputPacket` 跨版本双向转换覆盖新字段和输出类型名差异。
- 内置网关运行时 `cves/gateway_runtime/`（`proxy.js`、`package.json`），启用时复制到插件目录，不再依赖 GitHub Release 下载；网关的 `downstream_version`、`upstream_version`、`login_protocol` 由服务端协议计算。
- `tests/test_commands.py`：命令包全版本自往返、未知 value_type 降级、低版本源端归一化、ItemV4 空物品、AddPlayer 1.26.65 抓包回归。
- `tests/data/addplayer_2225.bin`：真实 BDS 1.26.65 AddPlayer 抓包样本。

### Fixed

- StartGame 在 1.21.60（776）起不再写 `itemstates`，修正原 `<786` 判断。
- ItemV4 起始协议改为 1.26.40（2168），空物品仍带 extra 长度前缀。
- AbilityLayers 在 1.21.60（776）起增加 `vertical_fly_speed`，修复 AddPlayer 在 1.21.60+ 解码错位。
- EntityMetadata 1.26.40+ 的 `legacy_type` 字节与 flags 处理。
- `player_location(326)` 生成的 `MovePlayer(19)` 改为带防重入标记发送，避免 `PacketSendEvent` 再把它当 1.26 源包翻译。
- `ResourcePackClientResponse(8)` 1.26.40（2168）起改为 varint 状态 + 状态名字符串 + 可选包列表：2168+ 的网关回包直接放行，低版本旧格式继续翻译，修复 1.16 客户端被 BDS 断开以及 2168+ 的升级失败告警。
- 回归测试基线更新为 `ok=676 bad=0 skipped=44`。

## [1.3.0] - 2026-12-29

### Added

- `CommandRequestPacket` / `CommandOutputPacket` 双向编解码：1.16 客户端可发送命令并收到 1.26 服务端回显；2259 的 `raw_message` 字段在降级到 422 时剥离。
- `NetworkSettingsPacket` 编解码：处理 554+ 压缩/节流字段与 2259 新增的 `sctp_profile` 字节。
- `tests/test_protocol_2259.py`：用 `bedrock_protocol` 真实编码器验证 2259（1.26.71）Text/PlaySound/NetworkSettings/命令/骑乘乘客字段。

### Fixed

- `TextPacket` 按 685 / 898 / 924 / 2259 分段实现：685–897 的 filtered 必填字符串、898–923 的 Named 分类名表、924+ 的 Categorized 分组，以及 2259 参数组新增的 `queue` 布尔。
- `PlaySoundPacket` 补齐 975+ 的循环次数、旁路检查、服务端声音句柄、播放位置、起始延迟和 2259 的 `Attach Options`。
- `AddPlayerPacket` 解析 2259 骑乘方块时新增的 `BlockType(u64) + PackUUID(16B)`，骑乘玩家不再整包解码失败。
- 回归脚本在出现字节不一致时返回非零退出码。

## [1.2.1] - 2026-12-25

### Changed

- 内置网关默认拉 v1.1.3（auth 日志降频）。

### Fixed

- 解压网关源码包前检查每个条目的路径，越界条目整包拒绝。

## [1.2.0] - 2026-12-25

### Changed

- 发行包名改为 `endstone-cves`（Endstone 0.11.18 起要求发行包名是 `endstone-<入口名>`，旧名 `cves` 会被拒绝加载）。import 名 `cves`、数据目录、命令、权限都没变。
- Python 支持 3.12 – 3.14，补上 3.13 / 3.14 分类；三个版本都跑过 `tests/test_registry.py`。
- 支持范围写到 Endstone 0.11.18 / BDS 1.26.71：插件能在 0.11.18 上加载并启用。BDS 1.26.70 起服务端只走 NetherNet（19132 是 HTTP 信令 + WebRTC），网关回连 19132 的 RakNet 连不上，1.16 客户端那条链路仍要服务端开 RakNet（Endstone 0.11.16 + BDS 1.26.65）。
- 内置网关默认拉 v1.1.2。

### Fixed

- 找不到 PATH 里的 Node 时，内置网关会继续看 `/opt/nodejs/*/bin/node`、`~/.nvm/versions/node/*/bin/node` 等常见安装位置，也可以用环境变量 `CVSTONE_NODE` 指定（Endstone 0.11.16 的 CLI 会把服务器进程的 PATH 改写成 Python 的 `sys.path`）。
- 网关 v1.1.2：干净 `npm install` 下上游 Client 没用 `upstream_version`，连 19132 被断开（`Server closed connection: 25`）。

## [1.1.1] - 2026-12-25

- 命令改为 `/cv`（权限 `cves.command.cv`），数据目录 `plugins/cves/`，环境变量 `CVSTONE_SERVER_ROOT`。升级前把 `plugins/crossversion/config.toml` 复制到 `plugins/cves/`。

## [1.1.0] - 2026-12-24

### Added

- 内置网关：插件启用时从 [crossversion-raknet-gateway](https://github.com/Caesar1486/crossversion-raknet-gateway) 的 Release 下载源码到 `plugins/cves/gateway/`，自动 `npm install` 并在 `listen_port`（默认 19140）拉起 `node proxy.js`；卸载时停止。19140 已有服务时跳过。
- 配置新增 `[gateway]`：`auto_launch`、`listen_port`、`upstream_port`、`release`（默认 `v1.1.1`）。
- `gateway.py`：下载 zip、检查 Node/npm、写网关 `config.json`、启动后检查进程是否存活并记录 `gateway.out` 尾部。

### Changed

- 安装流程简化：`pip install` 插件 wheel 后直接启动服务端，网关不用再手动 clone / 配 / 起（前提是机器上有 Node.js 22+）。

### Requires

- 网关 v1.1.1（修复了全新 `npm install` 下 `RelayPlayer` 未导出导致网关启动崩溃的问题）。

## [1.0.19] - 2026-12-24

仅文档与元数据，代码与 1.0.18 逐文件相同。

### Changed
- README 收敛为 1.16.201 单线：1.12 及更早版本标记为搁置，不再投入。
- `pyproject.toml` 的 description 与版本号同步。

## [1.0.18] - 2026-12-14

### Fixed
- 挖掘方块 y 被减了两次 64。`makeAuth` 无条件 `block.y - 64`，而 1.16 客户端发的本来就是客户端坐标。现在网关原样透传，插件新增 `_resolve_block_pos`：`(x, y, z)` 与 `(x, y-64, z)` 两个候选取离玩家更近的一个。
- 网关日志里 `pos.y` 在 9.62 与 74.62 之间跳变。`_pos` 统一成客户端坐标系；`readUpstream` 里的 `spawn_position.y < 100` 时补 64。
- 测试回填在区块未加载时 `set_type` 静默无效：延迟 100 → 400 tick，并打印 before → after。

### Removed
- 网关里已无调用点的旧辅助函数 `sendAction`（内含 `block.y - 64`）。

## [1.0.15] - 2026-12-14

### Added
- 网关把 1.16 的 `player_action`（`start_break` / `stop_break`）合成为 1.26 的 `PlayerAuthInput`，插件读取其中的 `block_action` 执行破坏并生成掉落物。
- `_handle_gateway_auth`：校验收到的方块坐标与玩家距离（> 6 格拒绝），再走 `set_type` → `UpdateBlock` / `AddItemEntity`。

## [1.0.12] - 2026-12-13

### Added
- 1.16（422）下行包覆盖：`TextPacket(9)`、`AddPlayerPacket(12)`、`SetEntityDataPacket(39)`、`DisconnectPacket(5)` 的双向转换。
- 真实地形：从服务端当前世界采样并重编码成 1.16 的 v8 子区块，1.16.201 经网关进服 390 个区块、平均 2662 字节。
- 1.12（361）/1.16（419、422）的 `StartGame`、`ResourcePacksInfo`、`ResourcePackStack` 编码。

## [1.0.0] - 2026-12-13

### Added
- 初版：纯 Python 包编解码（`schema/packets.py` REGISTRY）、按协议号翻译调度（`translator.py`）、运行时方块表（`blocks.py`）、v8 区块重编码（`terrain.py` / `schema/levelchunk.py`）。