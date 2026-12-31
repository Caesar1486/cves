## 2026-12-31 · CVES 1.4.10 · Endstone 0.11.0–0.11.16 多服务端矩阵

| 项目 | 结果 |
| --- | --- |
| 服务端 | Endstone 0.11.0–0.11.16 共 17 个版本，各搭配对应版本 BDS（1.26.0–1.26.65） |
| 客户端 | 每版 1.16.100–1.26.70 共 57 个正式版本 |
| 进服验收 | 每版 57/57 通过，start_game + 区块同步 |
| 版本 | 0.11.0–0.11.10、0.11.12–0.11.14 使用 CVES 1.4.9；0.11.11、0.11.15、0.11.16 使用 1.4.10 |

| Endstone | BDS | 结果 |
| --- | --- | --- |
| 0.11.0 | 1.26.0 | 57/57 |
| 0.11.1 | 1.26.1 | 57/57 |
| 0.11.2 | 1.26.3 | 57/57 |
| 0.11.3 | 1.26.12 | 57/57 |
| 0.11.4 | 1.26.20 | 57/57 |
| 0.11.5 | 1.26.32 | 57/57 |
| 0.11.6 | 1.26.33 | 57/57 |
| 0.11.7 | 1.26.40 | 57/57 |
| 0.11.8 | 1.26.40 | 57/57 |
| 0.11.9 | 1.26.44 | 57/57 |
| 0.11.10 | 1.26.45 | 57/57 |
| 0.11.11 | 1.26.51 | 57/57 |
| 0.11.12 | 1.26.51 | 57/57 |
| 0.11.13 | 1.26.52 | 57/57 |
| 0.11.14 | 1.26.52 | 57/57 |
| 0.11.15 | 1.26.60 | 57/57 |
| 0.11.16 | 1.26.65 | 57/57 |

## 2026-12-31 · CVES 1.4.9 · BDS 1.26.45 全量 57 个正式版本矩阵

| 项目 | 结果 |
| --- | --- |
| 客户端范围 | 1.16.100–1.26.70 共 57 个正式版本，全部经网关接入 BDS 1.26.45 |
| 进服验收 | 57/57 通过，每版 start_game + 区块同步（含 1.16.100 的 98 个区块与 spawn），见 `docs/matrix-1.4.9.txt` |
| 1.4.10 回归 | 核心测试 15 项通过；1.4.10 增加旧协议 ResourcePackClientResponse / PlayerAuthInput 兼容与端口自动跟随 |

## 2026-12-31 · CVES 1.4.9 · 1.16.100（419）实测

| 项目 | 结果 |
| --- | --- |
| 服务端 | Endstone 0.11.10 + BDS 1.26.45（协议 2169） |
| 客户端 | 1.16.100（协议 419），`bedrock-protocol` 3.62.0 补 1.16.100 schema（`tools/patch_client_116100.js`） |
| 链路 | 19142 网关 → 19134 服务端，网关日志 `protocol:419`，上游 1.26.45 |
| 进服验收 | join → start_game → 98 个区块 → spawn，全部通过（`run419.log`） |

# 测试记录

所有结果出自本机实际运行，不是推演。模拟客户端是 Node 的 bedrock-protocol 3.59（1.16.201）；服务端是 Endstone 自带的 Linux BDS。

## 2026-12-31 · CVES 1.4.8 · BDS 1.26.45 全量 56 个正式版本矩阵

| 项目 | 结果 |
| --- | --- |
| 客户端范围 | 1.16.201–1.26.70 共 56 个 bedrock-protocol 支持的正式版本，全部经网关 19142 接入 BDS 1.26.45 |
| 进服验收 | 56/56 通过，每版均 start_game + 区块同步（80–135 个区块），无 FAIL（见 `docs/matrix-1.4.8.txt`） |
| 1.26.51（2193） | 修复网关认证包序列化：按客户端协议写 `PlayerAuthInput`（`input_data` 无 option，`*_presence` 合并进 option），从进服失败修复为 chunks=135、收到 `spawn` |
| 1.26.60 / 1.26.70（高于服务端协议） | 均通过，chunks=129 / 123 |

## 2026-12-29 · CVES 1.3.0 · 协议 2259 线格式回归

| 项目 | 结果 |
| --- | --- |
| `tests/test_registry.py` | `ok=693 bad=0 skipped=43`，覆盖 291–2259 共 17 个协议版本 |
| `tests/test_protocol_2259.py` | 8 项全过；用 `bedrock_protocol` 真实编码器核对 2259 Text / PlaySound / NetworkSettings / CommandRequest / CommandOutput / AddPlayer 骑乘字段 |
| 2259 新增项 | Text 参数组 `queue` 剥离；PlaySound `Attach Options` 剥离；AddPlayer 骑乘方块 24 字节附加字段；CommandOutput `raw_message` 剥离；CommandRequest 版本串写 `latest` |
| 真机 1.16.201 | 未做（本轮只跑协议编解码与现有模拟客户端基线） |

## 2026-12-25 · CVES 1.2.0 / Endstone 0.11.16 / BDS 1.26.65

| 项目 | 结果 |
| --- | --- |
| 插件加载 | `[cves] CVES 已启用：服务端 26.65（协议 2225 / 翻译目标 2225），支持 291–2259，模式 translate` |
| 方块表 | `rids=1512 named=1480 legacy_known=692 stone_fallback=820` |
| 内置网关（空目录，v1.1.2） | PATH 里没有 node，从 `/opt/nodejs/22/bin/node` 找到 → 下载 v1.1.2 → `npm install`（250 包，约 2 分钟）→ `网关已启动 pid=5626：旧客户端连 19140，上游 19132` |
| 1.16.201 经 19140 | `start_game`，spawn (-90,127,32)；`start_break (-90,62,32)` → `[dig] 破坏 minecraft:grass_block @(-90,62,32)` → 客户端收到 `UpdateBlock` + `AddItemEntity` |
| `tests/test_registry.py`（Python 3.12 / 3.13 / 3.14） | 三次都是 `ok=642 bad=0 skipped=43` |

## 2026-12-25 · CVES 1.2.0 / Endstone 0.11.18 / BDS 1.26.71

| 项目 | 结果 |
| --- | --- |
| 插件加载 | `[cves] CVES 已启用：服务端 26.71（协议 2259 / 翻译目标 2259），支持 291–2259，模式 translate` |
| 方块表 | `rids=1507 named=1507 legacy_known=675 stone_fallback=832` |
| 1.16.201 经网关 19140 | 连不上：网关连 19132 走 RakNet，BDS 1.26.71 的 19132 只有 HTTP 信令（NetherNet），收发超时 |

## 2026-12-24 · CVES 1.1.1 / Endstone 0.11.16 / BDS 1.26.65

| 项目 | 结果 |
| --- | --- |
| 1.16.201 经网关 19140（模拟客户端） | `start_game=true spawn=true chunks=390`，区块平均 2662 字节，首块 1439 |
| 1.26.60 直连 19132 | `start_game=true spawn=true chunks=390` |
| 1.16 挖掘（经网关，模拟） | `start_break (-24,71,-68)` → `[dig] start (-24, 71, -68) face=0` → `[dig] 破坏 minecraft:grass_block @(-24,71,-68) 60 tick` → 客户端收到 `UpdateBlock` / `AddItemEntity` |
| 网关 auth 位置 | 最近 350 条 auth 日志 `pos.y` 稳定 74.62 |
| 内置网关（空目录，v1.1.1） | 下载 → `npm install` → 19140 监听，耗时 43 秒；停止后端口释放 |
| 真机 1.16.201 | 未做 |