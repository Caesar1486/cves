# CVES

CVES 是 Endstone 插件，把 BDS 服务端协议和客户端协议解耦：1.16.100–1.26.70（协议 419–2259）的客户端都可以经内置网关接入，插件按客户端协议逐包翻译；1.26.x 客户端也可以直连服务端端口。

当前版本 1.4.10。1.16.100–1.26.70 共 57 个正式版本均已覆盖；Endstone 0.11.0–0.11.16 共 17 个版本下每个服务端 57/57 通过，核心测试 15 项通过。插件按 `server.protocol_version` 读取 BDS 协议，登录、StartGame 和出站翻译都跟随服务端协议。

## 支持的客户端

| 客户端 | 协议 | 状态 |
| --- | --- | --- |
| 1.26.70 | 2259 | 网关接入，57 版本覆盖 |
| 1.26.60 / 1.26.65 | 2225 | 网关或直连，57 版本覆盖 |
| 1.26.0 – 1.26.51 | 924 – 2193 | 网关接入，57 版本覆盖 |
| 1.21.0 – 1.21.130 | 685 – 898 | 网关接入，57 版本覆盖 |
| 1.20.0 – 1.20.80 | 589 – 671 | 网关接入，57 版本覆盖 |
| 1.19.1 – 1.19.80 | 527 – 582 | 网关接入，57 版本覆盖 |
| 1.18.0 – 1.18.30 | 475 – 503 | 网关接入，57 版本覆盖 |
| 1.17.0 – 1.17.40 | 440 – 471 | 网关接入，57 版本覆盖 |
| 1.16.100 | 419 | 网关接入，1.16.100 实测通过 |
| 1.16.201 – 1.16.220 | 422 – 431 | 网关接入，57 版本覆盖 |

客户端版本表和协议号在 `cves/versions.py`，可用 `min_protocol` / `max_protocol` 限定处理区间。

## 各版本处理

| 版本范围 | 协议 | 处理方式 |
| --- | ---: | --- |
| 1.16.100–1.16.220 | 419–431 | StartGame 按 419 旧布局或 428+ 现代布局重建，资源包信息按 422 布局返回；区块压回 v8、16 个子区块，使用 554 条 1.16 方块状态表；1.16.100/201 区块数据不足时用 BDS 方块表补真实区块；命令参数按 422 段映射。 |
| 1.17.0–1.18.30 | 440–503 | 按协议加载对应版本的方块状态表；协议小于 475（1.16.210–1.17.40）裁掉负层、保留 16 个子区块并补 256 字节尾部，1.18 起保留完整子区块；475 起区块头支持 `-2` + u16 highest；503 起 seed 改 i64。 |
| 1.19.1–1.19.80 | 527–582 | 527 起 StartGame 写入玩家属性 NBT、方块注册校验和世界模板 UUID，PlayerAction 增加 result_pos；544/567/582 起补玩家皮肤、表情静音和方块网络 ID 哈希开关；命令参数按 527/582 段映射。 |
| 1.20.0–1.20.80 | 589–671 | 589 起补 server_controlled_sound；594（1.20.10）起启用链式命令字段和权限字段；618 起资源包信息带 CDN 计数；649 起 LevelChunk 增加 dimension_id；671 起 StartGame 补 hardcore 和编辑器世界类型。 |
| 1.21.0–1.21.60 | 685–776 | 685 起 StartGame 补 serverId、worldId、scenarioId；712 起 Link 增加 angular；766（1.21.50）起资源包信息换新布局；776（1.21.60）起不再写 itemstates，AddPlayer 增加 verticalFly。 |
| 1.21.70–1.21.130 | 786–898 | 818（1.21.80）起不再重映射方块状态表，旧物品结构转换截止到 818；827–860（1.21.100–1.21.124）补 tick_death_systems；898（1.21.130）起命令权限改字符串、去掉 enum_type，Text、命令输出和资源包栈按 898 布局处理。 |
| 1.26.0–1.26.30 | 924–1001 | 924 起 StartGame 补 server_join_info，Text 按 924 布局；944（1.26.10）起 BlockPos 的 y 改 zigzag32；975 起命令参数表更新；1001（1.26.30）补编辑器连接策略和聊天日志字段。 |
| 1.26.40–1.26.51 | 2168–2193 | 2168 起 ResourcePackClientResponse 改新布局，LevelChunk 的 highest 改 bool + varint、blobs 改必写数组，EntityMetadata 带 legacy 标记，ItemV4 使用新结构；2169 起 PlayerAuthInput 按新布局处理；2193（1.26.51）按客户端协议布局单独序列化 PlayerAuthInput。 |
| 1.26.60–1.26.70 | 2225–2259 | 2225 起 LevelChunk 补 client_biome_update，AddPlayer 补骑乘姿态；2259（1.26.70）起 Text 补 queue 字段，AddPlayer 骑乘姿态后补 BlockType + PackUUID，NetworkSettings 和 CommandOutput 按 2259 布局处理。 |

插件启用时读取 Endstone 的 `server.protocol_version`，交给 `CODEC.configure()`；出站翻译的源协议、入站翻译的目标协议、StartGame 解析和网关配置里的 `upstream_version` 都由这个值计算。

已完成 57 个客户端版本矩阵的 Endstone 版本：0.11.0–0.11.16 共 17 个版本，每个版本 57/57 通过。BDS 1.26.70 / 1.26.71 只提供 NetherNet 传输，网关回连需要 RakNet 服务端。

## 工作方式

```
1.16.100 – 1.26.51 客户端 ──listen_port──> 内置 crossversion-raknet-gateway ──server-port──> BDS + Endstone + CVES
1.26.60 / 1.26.70 客户端 ─────────────────────── server-port ─────────────────────> 同上
```

- 网关源码内嵌在 `cves/gateway_runtime/`（`proxy.js` + `package.json`），启用时复制到 `plugins/cves/gateway/` 并执行 `npm install`。
- 网关负责 RakNet 握手、Login 协议号替换，把旧客户端输入合成为 `PlayerAuthInput`。
- CVES 负责服务端协议 ⇄ 客户端协议的双向包翻译、StartGame 重写、地形 v8 重编码、命令表翻译和网关挖掘转发。

## 运行环境

| 项目 | 要求 |
| --- | --- |
| Python | 3.12 – 3.14 |
| Endstone | 0.11.0 – 0.11.18（0.11.0–0.11.16 共 17 个版本完成 57 版本矩阵；0.11.18 + BDS 1.26.71 做过加载） |
| Node.js | 22+（内置网关用） |

1.26.70/1.26.71 的 BDS 只提供 NetherNet 传输，插件逻辑能加载，但网关回连服务端端口的 RakNet 链路需要服务端保持 RakNet（如 BDS 1.26.45 或 1.26.65，`transport=raknet`）。

## 安装

```bash
python3 -m venv ~/esproj/.venv
source ~/esproj/.venv/bin/activate
pip install endstone==0.11.16
pip install endstone_cves-1.4.10-py3-none-any.whl
endstone -s ~/server -y
```

启动日志出现下面这一行即加载成功，括号里的协议号随服务端变化：

```
[cves] CVES 已启用：服务端 26.45（协议 2193 / 翻译目标 2193），支持 291–2259，模式 translate
```

## 配置

首次启动生成 `plugins/cves/config.toml`，示例见 `config.example.toml`。

```toml
[general]
enabled = true
mode = "translate"        # translate / monitor
min_protocol = 291
max_protocol = 2259

[behavior]
passthrough_on_error = true
drop_unsupported = true

[log]
log_unknown = true

[gateway]
auto_launch = true
listen_port = 19140       # 可改成任意可用 UDP 端口
upstream_port = 0         # 0 = 自动读取服务端实际端口并写入 gateway/config.json
release = "v1.1.3"        # 仅内置 gateway_runtime 缺失时的下载兜底
meta_url = ""
```

修改后执行 `/cv reload` 或重启服务端。

端口不固定：`listen_port` 可以改成任意可用 UDP 端口；`upstream_port = 0` 时插件读取 Endstone 实际 `server.port`，写入 `plugins/cves/gateway/config.json` 的 `upstream_port` 并拉起网关。服务端改 `server-port` 不需要同步改 `config.toml`。服务端端口为非默认值时，把 `server.properties` 的 `enable-lan-visibility=false` 设上可避免 BDS 额外占用 19132/19133。

## 命令

| 命令 | 作用 |
| --- | --- |
| `/cv` / `/cv stats` | 收发、翻译、丢弃统计 |
| `/cv on` / `/cv off` | 切换 translate / monitor |
| `/cv reload` | 重载配置 |
| `/cv probe` | 采样出生点方块表 |

## 命令系统

- `AvailableCommandsPacket(76)`：把服务端 1.26 命令树完整解码，按客户端协议重写 flags 宽度、权限字段、枚举值宽度（1 字节 / 2 字节 / 4 字节）、`chained_subcommands` 和 `chained_subcommand_values`、suffixes 以及参数 `value_type` / `enum_type`。
- 1.26 服务端下发的参数 `value_type` 有 200 多个编号，插件先按源协议解码，再映射到目标协议语义表，未知编号降级为 `string`。
- `CommandRequestPacket`、`CommandOutputPacket` 支持 422–2259 双向转换，包括 1.26 的 `version` 字段和 1.21.130+ 的字符串布局，旧版本输出类型 `all` / `data_set` 兼容新名字 `alloutput` / `dataset`。
- 所有协议版本的 `AvailableCommandsPacket` 输出都经过 Node `bedrock-protocol` 的真实 schema 反序列化校验（92 条命令 / 270 个枚举）。

## 测试

```bash
python tests/test_registry.py   # ok=678 bad=0 skipped=42
python tests/test_commands.py   # test_commands ok
python tests/test_protocol_2259.py  # 8 tests OK
```

`matrix_test.py` 用 `bedrock-protocol` 模拟 1.16.100–1.26.70 共 57 个正式版本，经网关依次进服，检查 join、StartGame、区块包和玩家位置；1.16.100（419）由 `tools/patch_client_116100.js` 补客户端 schema。单服务端 57/57 结果见 `docs/matrix-1.4.9.txt`；Endstone 0.11.0–0.11.16 共 17 个版本的多服务端矩阵中，每个版本均为 57/57 通过。

## 版本适配要点

- StartGame：1.21.60（776）起不再写 `itemstates`；各版本 level info、block properties、实验项和 gamerules 按目标协议重写。
- ItemV4：1.26.40（2168）起使用 `i16 network_id + u16 count + varint metadata + bool has_stack_id + varint block_runtime_id + 长度前缀 extra`，空物品也写 extra 长度前缀。
- AddPlayer：AbilityLayers 在 1.21.60（776）增加 `vertical_fly_speed`；1.26.60 增加 `passenger_of_block`；2259 骑乘方块再补 `BlockType(u64) + PackUUID(16B)`；1.26.40 起 DeviceOS 为 optionalOnRemaining。
- EntityMetadata：1.26.40（2168）起每项带 `legacy_type` 字节；flags / flags_extended 按 zigzag64 读取。
- MovePlayer：1.26.40（2168）起 teleport 前带 bool 存在位；`player_location(326)` 转 `MovePlayer(19)` 的预编码包带防重入标记，避免二次翻译。
- Link：1.21.20（712）起带 `angular_velocity`。
- Text / Disconnect / PlaySound / NetworkSettings / CommandRequest / CommandOutput 的 2259 字段。

## 已知限制

- 多服务端矩阵覆盖 Endstone 0.11.0–0.11.16 共 17 个版本，每个版本 57/57 通过。
- 测试使用 bedrock-protocol 模拟客户端，未做真机测试。
- 区块光照仍是占位值（天空光 15，方块光 0）；洞穴与深处地形用石头填充。
- 未写 schema 的下行包按 `drop_unsupported` 丢弃并记录到 `unknown_packets.log`。

## 项目结构

```
cves/
  plugin.py            事件入口、会话、命令、挖掘转发
  translator.py        按 (src, dst, 包名) 调度翻译
  versions.py          协议 ↔ 版本表、网关常量
  gateway.py           内置网关启动与配置
  gateway_runtime/     内嵌 proxy.js / package.json
  commands/available.py AvailableCommands 跨版本编解码
  schema/packets.py    所有包的 decode / encode 与 REGISTRY
  schema/items.py      Item / ItemV4
  schema/levelchunk.py 子区块转换
  blocks.py            方块运行时表
tests/
  test_registry.py     包级自往返
  test_commands.py     命令包、ItemV4、AddPlayer 回归
  data/                抓包回归样本
```

## 许可

MIT。
