from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, List, Sequence


BBox = tuple[int, int, int, int]


@dataclass(frozen=True)
class OcrToken:
    text: str
    bbox: BBox
    confidence: float = 1.0

    @property
    def x1(self) -> int:
        return self.bbox[0]

    @property
    def y1(self) -> int:
        return self.bbox[1]

    @property
    def x2(self) -> int:
        return self.bbox[2]

    @property
    def y2(self) -> int:
        return self.bbox[3]

    @property
    def cx(self) -> float:
        return (self.x1 + self.x2) / 2

    @property
    def cy(self) -> float:
        return (self.y1 + self.y2) / 2

    def as_dict(self) -> dict:
        return {
            "text": self.text,
            "bbox": list(self.bbox),
            "confidence": self.confidence,
        }


def load_sidecar_ocr(path: str | Path | None) -> List[OcrToken]:
    if not path:
        return []
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    if isinstance(raw, dict):
        raw_tokens = raw.get("tokens", [])
    else:
        raw_tokens = raw
    return [parse_token(item) for item in raw_tokens]


def parse_token(item: dict | Sequence) -> OcrToken:
    if isinstance(item, dict):
        text = str(item["text"])
        bbox = item["bbox"]
        confidence = float(item.get("confidence", item.get("conf", 1.0)))
        return OcrToken(text=text, bbox=to_bbox(bbox), confidence=confidence)
    text, bbox, *rest = item
    confidence = float(rest[0]) if rest else 1.0
    return OcrToken(text=str(text), bbox=to_bbox(bbox), confidence=confidence)


def dump_sidecar_ocr(tokens: Iterable[OcrToken], path: str | Path) -> None:
    payload = {"tokens": [token.as_dict() for token in tokens]}
    Path(path).write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def to_bbox(raw: Sequence) -> BBox:
    if len(raw) != 4:
        raise ValueError(f"bbox must have four values, got {raw!r}")
    x1, y1, x2, y2 = (int(round(float(value))) for value in raw)
    if x2 < x1 or y2 < y1:
        raise ValueError(f"invalid bbox coordinates: {raw!r}")
    return x1, y1, x2, y2
