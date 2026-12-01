from dataclasses import asdict, dataclass
from pathlib import Path
from urllib.parse import urlsplit
import json
import os
import tempfile

HOME = Path(os.getenv("LOCALAPPDATA", Path.home())) / "ClawdMini"


@dataclass(frozen=True)
class Config:
    port: str = ""
    comfy: str = "http://127.0.0.1:8188"
    apps: str = ""

    def checked(self):
        u = urlsplit(self.comfy)
        if self.comfy and (
            u.scheme != "http"
            or u.hostname not in {"127.0.0.1", "localhost", "::1"}
            or u.username is not None
            or u.password is not None
            or u.query
            or u.fragment
            or u.path not in {"", "/"}
            or u.port == 0
        ):
            raise ValueError("ComfyUI 地址须为本机 HTTP 服务，可留空以停用。")
        return self


def load():
    try:
        raw = json.loads((HOME / "config.json").read_text(encoding="utf8"))
        return Config(
            **{
                k: v
                for k, v in raw.items()
                if k in Config.__dataclass_fields__ and isinstance(v, str)
            }
        ).checked()
    except (OSError, ValueError, TypeError, AttributeError):
        return Config()


def save(config):
    config.checked()
    HOME.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        mode="w", encoding="utf8", dir=HOME, delete=False
    ) as f:
        json.dump(asdict(config), f, ensure_ascii=False)
    os.replace(f.name, HOME / "config.json")
