"""config.toml 的读写。"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

try:  # Python 3.11+
    import tomllib
except ModuleNotFoundError:  # pragma: no cover
    tomllib = None  # type: ignore[assignment]

DEFAULT_TEMPLATE = """# CVES 配置文件
# mode: translate = 实际翻译包；monitor = 只统计不改包
[general]
enabled = true
mode = "translate"
# 低于该协议的客户端不做处理；超出支持区间直接原样放行
min_protocol = 291
max_protocol = 2259

[behavior]
# 收包翻译失败时：true = 原样放行（更宽容），false = 丢弃
passthrough_on_error = true
# 发包无法翻译时丢弃（老客户端不认识的新包必须丢）
drop_unsupported = true

[log]
# 每个（协议, 包）只提示一次，避免刷屏
log_unknown = true

[gateway]
# 插件启用时自动拉起内置 crossversion-raknet-gateway（需要本机有 Node.js 22+）。
# gateway_runtime 会复制到 plugins/cves/gateway/ 并 npm install。
auto_launch = true
# 旧客户端连这个端口，可改成任意可用 UDP 端口；已有服务在监听时不会重复拉起
listen_port = 19140
# 上游 BDS 端口；0 = 自动读取服务端实际端口并写入 gateway/config.json
upstream_port = 0
# 仅当包内 gateway_runtime 缺失时，作为下载兜底
release = "v1.1.3"
# 网关的会话元数据地址，一般留空
meta_url = ""
"""


@dataclass
class Config:
    enabled: bool = True
    mode: str = "translate"
    min_protocol: int = 291
    max_protocol: int = 2259
    passthrough_on_error: bool = True
    drop_unsupported: bool = True
    log_unknown: bool = True
    gateway_meta_url: str = ""
    gateway_auto_launch: bool = True
    gateway_listen_port: int = 19140
    gateway_upstream_port: int = 0
    gateway_release: str = "v1.1.3"

    @classmethod
    def load(cls, path: Path) -> "Config":
        cfg = cls()
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(DEFAULT_TEMPLATE, encoding="utf-8")
            return cfg
        data = _read_toml(path)
        general = data.get("general", {})
        behavior = data.get("behavior", {})
        log = data.get("log", {})
        cfg.enabled = bool(general.get("enabled", cfg.enabled))
        cfg.mode = str(general.get("mode", cfg.mode)).lower()
        cfg.min_protocol = int(general.get("min_protocol", cfg.min_protocol))
        cfg.max_protocol = int(general.get("max_protocol", cfg.max_protocol))
        cfg.passthrough_on_error = bool(behavior.get("passthrough_on_error", True))
        cfg.drop_unsupported = bool(behavior.get("drop_unsupported", True))
        cfg.log_unknown = bool(log.get("log_unknown", True))
        gateway = data.get("gateway", {})
        cfg.gateway_meta_url = str(gateway.get("meta_url", "")).strip()
        cfg.gateway_auto_launch = bool(gateway.get("auto_launch", True))
        cfg.gateway_listen_port = int(gateway.get("listen_port", 19140))
        cfg.gateway_upstream_port = int(gateway.get("upstream_port", 0))
        cfg.gateway_release = str(gateway.get("release", "v1.1.3")).strip() or "v1.1.3"
        return cfg

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            f"""# CVES 配置文件
# mode: translate = 实际翻译包；monitor = 只统计不改包
[general]
enabled = {str(self.enabled).lower()}
mode = "{self.mode}"
# 低于该协议的客户端不做处理；超出支持区间直接原样放行
min_protocol = {self.min_protocol}
max_protocol = {self.max_protocol}

[behavior]
# 收包翻译失败时：true = 原样放行（更宽容），false = 丢弃
passthrough_on_error = {str(self.passthrough_on_error).lower()}
# 发包无法翻译时丢弃（老客户端不认识的新包必须丢）
drop_unsupported = {str(self.drop_unsupported).lower()}

[log]
# 每个（协议, 包）只提示一次，避免刷屏
log_unknown = {str(self.log_unknown).lower()}

[gateway]
# 插件启用时自动拉起内置 crossversion-raknet-gateway（需要本机有 Node.js 22+）。
# gateway_runtime 会复制到 plugins/cves/gateway/ 并 npm install。
auto_launch = {str(self.gateway_auto_launch).lower()}
# 旧客户端连这个端口，可改成任意可用 UDP 端口；已有服务在监听时不会重复拉起
listen_port = {self.gateway_listen_port}
# 上游 BDS 端口；0 = 自动读取服务端实际端口并写入 gateway/config.json
upstream_port = {self.gateway_upstream_port}
# 仅当包内 gateway_runtime 缺失时，作为下载兜底
release = "{self.gateway_release}"
# 网关的会话元数据地址，一般留空
meta_url = "{self.gateway_meta_url}"
""",
            encoding="utf-8",
        )


def _read_toml(path: Path) -> dict:
    if tomllib is not None:
        with path.open("rb") as fh:
            return tomllib.load(fh)
    # 兜底：极简 key = value 解析
    data: dict[str, dict] = {}
    section = "general"
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("[") and line.endswith("]"):
            section = line[1:-1].strip()
            data.setdefault(section, {})
            continue
        if "=" in line:
            key, value = line.split("=", 1)
            value = value.strip().strip('"')
            if value in {"true", "false"}:
                parsed: object = value == "true"
            else:
                try:
                    parsed = int(value)
                except ValueError:
                    parsed = value
            data.setdefault(section, {})[key.strip()] = parsed
    return data
