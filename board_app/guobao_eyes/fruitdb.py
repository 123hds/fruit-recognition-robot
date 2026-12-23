"""水果数据库读取、类别映射和中文名称解析。"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List

from .config import ROOT, resolve_path


@dataclass(frozen=True)
class FruitInfo:
    key: str
    display_name: str
    voice_text: str
    voice_file: Path | None
    legacy_class: int


class FruitDatabase:
    """以数据库为唯一名称来源，避免模型类别和播报文本各处硬编码。"""

    def __init__(self, path: str | Path = ROOT / "database/fruit_db.json") -> None:
        self.path = Path(path)
        raw = json.loads(self.path.read_text(encoding="utf-8"))
        self.targets: List[str] = list(raw.get("targets", []))
        self.sources: List[dict] = list(raw.get("sources", []))
        self._by_model_class: Dict[str, FruitInfo] = {}
        self._items: Dict[str, FruitInfo] = {}
        for key, item in raw.get("fruits", {}).items():
            voice = item.get("voice_file") or ""
            info = FruitInfo(
                key=key,
                display_name=str(item["display_name"]),
                voice_text=str(item.get("voice_text") or "检测到%s" % item["display_name"]),
                voice_file=resolve_path(voice) if voice else None,
                legacy_class=int(item.get("legacy_class", 6)),
            )
            self._items[key] = info
            for model_cls in item.get("model_classes", []):
                self._by_model_class[str(model_cls)] = info
        missing = [k for k in self.targets if k not in self._items]
        if missing:
            raise ValueError("fruit_db.json 缺少目标类别: %s" % ", ".join(missing))

    def get(self, key: str) -> FruitInfo:
        try:
            return self._items[key]
        except KeyError as exc:
            raise KeyError("未登记的水果类别: %s" % key) from exc

    def from_model_class(self, model_class: str) -> FruitInfo | None:
        return self._by_model_class.get(model_class)

    def all_model_classes(self) -> List[str]:
        return sorted(self._by_model_class)

    def target_names(self) -> Iterable[str]:
        return (self.get(k).display_name for k in self.targets)

