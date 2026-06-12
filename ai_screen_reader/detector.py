from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, List

import numpy as np
from PIL import Image

from .ocr import OcrToken


TIME_RE = re.compile(r"^\d{1,2}:\d{2}$")


@dataclass(frozen=True)
class Region:
    name: str
    bbox: tuple[int, int, int, int]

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


@dataclass(frozen=True)
class RedBadge:
    bbox: tuple[int, int, int, int]
    area: int

    @property
    def cx(self) -> float:
        return (self.bbox[0] + self.bbox[2]) / 2

    @property
    def cy(self) -> float:
        return (self.bbox[1] + self.bbox[3]) / 2

    def as_dict(self) -> dict:
        return {"bbox": list(self.bbox), "area": self.area}


def detect_screen(image_path: str | Path, ocr_tokens: Iterable[OcrToken] | None = None) -> dict:
    image = Image.open(image_path).convert("RGB")
    width, height = image.size
    tokens = list(ocr_tokens or [])
    regions = infer_regions(width, height)
    badges = merge_badge_fragments(detect_red_badges(image))

    nav_unread_badges = [b for b in badges if in_region_point(b.cx, b.cy, regions["nav"])]
    list_badges = [b for b in badges if in_region_point(b.cx, b.cy, regions["candidate_list"])]
    visible_list_badges = [b for b in badges if in_region_point(b.cx, b.cy, regions["candidate_cards"])]
    visual_candidates = infer_visual_unread_candidates(visible_list_badges, regions["candidate_list"])

    cards = extract_candidate_cards(tokens, list_badges, regions["candidate_list"])
    messages = extract_chat_messages(tokens, regions["chat"])

    result = {
        "page_type": "recruitment_chat",
        "source": str(image_path),
        "image": {"width": width, "height": height},
        "screenshot_meta": {
            "width": width,
            "height": height,
            "detected_layout": "left_nav_candidate_list_chat_panel",
        },
        "regions": {name: list(region.bbox) for name, region in regions.items()},
        "nav": {
            "unread_count": badge_text(nav_unread_badges, tokens),
            "has_unread": bool(nav_unread_badges),
            "unread_badges": [badge.as_dict() for badge in nav_unread_badges],
        },
        "candidate_list": {
            "cards": cards,
            "unread_cards": [card for card in cards if (card.get("unread_count") or 0) > 0],
            "visual_unread_badges": [badge.as_dict() for badge in visible_list_badges],
            "visual_unread_candidates": visual_candidates,
        },
        "chat": {
            "messages": messages,
            "unread_messages": infer_unread_chat_messages(messages),
        },
        "raw": {
            "red_badges": [badge.as_dict() for badge in badges],
            "ocr_tokens": [token.as_dict() for token in tokens],
        },
    }
    result["summary"] = summarize(result)
    result["unread_summary"] = unread_summary(result)
    result["important_alerts"] = important_alerts(result)
    result["quality"] = quality_report(tokens, result)
    return result


def infer_regions(width: int, height: int) -> dict[str, Region]:
    nav_right = max(96, round(width * 0.097))
    list_right = max(nav_right + 300, round(width * 0.40))
    header_bottom = max(112, round(height * 0.16))
    return {
        "nav": Region("nav", (0, 0, nav_right, height)),
        "candidate_list": Region("candidate_list", (nav_right, 0, list_right, height)),
        "candidate_cards": Region("candidate_cards", (nav_right, header_bottom, list_right, height)),
        "chat": Region("chat", (list_right, 0, width, height)),
    }


def detect_red_badges(image: Image.Image) -> List[RedBadge]:
    arr = np.asarray(image)
    red = arr[:, :, 0].astype(np.int16)
    green = arr[:, :, 1].astype(np.int16)
    blue = arr[:, :, 2].astype(np.int16)
    mask = (red > 205) & (green < 105) & (blue < 135) & ((red - green) > 90)
    return connected_components(mask)


def connected_components(mask: np.ndarray) -> List[RedBadge]:
    height, width = mask.shape
    visited = np.zeros(mask.shape, dtype=bool)
    badges: List[RedBadge] = []
    for y in range(height):
        xs = np.where(mask[y] & ~visited[y])[0]
        for start_x in xs:
            if visited[y, start_x] or not mask[y, start_x]:
                continue
            stack = [(int(start_x), y)]
            visited[y, start_x] = True
            min_x = max_x = int(start_x)
            min_y = max_y = y
            area = 0
            while stack:
                x, cy = stack.pop()
                area += 1
                min_x = min(min_x, x)
                max_x = max(max_x, x)
                min_y = min(min_y, cy)
                max_y = max(max_y, cy)
                for nx, ny in ((x + 1, cy), (x - 1, cy), (x, cy + 1), (x, cy - 1)):
                    if 0 <= nx < width and 0 <= ny < height and mask[ny, nx] and not visited[ny, nx]:
                        visited[ny, nx] = True
                        stack.append((nx, ny))
            box_width = max_x - min_x + 1
            box_height = max_y - min_y + 1
            if 8 <= box_width <= 72 and 8 <= box_height <= 36 and 30 <= area <= 1800:
                badges.append(RedBadge((min_x, min_y, max_x + 1, max_y + 1), area))
    return sorted(badges, key=lambda badge: (badge.bbox[1], badge.bbox[0]))


def merge_badge_fragments(badges: list[RedBadge]) -> list[RedBadge]:
    merged: list[RedBadge] = []
    for badge in sorted(badges, key=lambda item: (item.bbox[1], item.bbox[0])):
        for index, existing in enumerate(merged):
            if same_visual_badge(existing, badge):
                merged[index] = union_badges(existing, badge)
                break
        else:
            merged.append(badge)
    return sorted(merged, key=lambda badge: (badge.bbox[1], badge.bbox[0]))


def same_visual_badge(left: RedBadge, right: RedBadge) -> bool:
    lx1, ly1, lx2, ly2 = left.bbox
    rx1, ry1, rx2, ry2 = right.bbox
    horizontal_overlap = min(lx2, rx2) - max(lx1, rx1)
    vertical_gap = max(0, max(ly1, ry1) - min(ly2, ry2))
    x_center_close = abs(left.cx - right.cx) <= 18
    y_center_close = abs(left.cy - right.cy) <= 28
    return horizontal_overlap > 0 and vertical_gap <= 6 and x_center_close and y_center_close


def union_badges(left: RedBadge, right: RedBadge) -> RedBadge:
    return RedBadge(
        (
            min(left.bbox[0], right.bbox[0]),
            min(left.bbox[1], right.bbox[1]),
            max(left.bbox[2], right.bbox[2]),
            max(left.bbox[3], right.bbox[3]),
        ),
        left.area + right.area,
    )


def infer_visual_unread_candidates(badges: list[RedBadge], region: Region) -> list[dict]:
    candidates = []
    for index, badge in enumerate(sorted(badges, key=lambda item: item.cy), start=1):
        row_height = 78
        top = max(region.y1, round(badge.cy - row_height / 2))
        bottom = min(region.y2, top + row_height)
        candidates.append({
            "visual_id": f"visible_unread_{index:02d}",
            "bbox": [region.x1, top, region.x2, bottom],
            "has_unread": True,
            "unread_count": None,
            "source": "visual_red_badge",
            "confidence": 0.62,
            "unread_badges": [badge.as_dict()],
        })
    return candidates


def extract_candidate_cards(tokens: list[OcrToken], badges: list[RedBadge], region: Region) -> list[dict]:
    panel_tokens = [
        token for token in tokens
        if in_region_point(token.cx, token.cy, region) and token.cy > region.y1 + 112
    ]
    rows = cluster_tokens_into_rows(panel_tokens)
    cards: list[dict] = []
    for row_tokens in rows:
        row_top = min(token.y1 for token in row_tokens)
        row_bottom = max(token.y2 for token in row_tokens)
        row_left = region.x1
        row_right = region.x2
        row_badges = [badge for badge in badges if row_top - 18 <= badge.cy <= row_bottom + 18]
        line_groups = split_lines(row_tokens)
        first_line = sorted(line_groups[0], key=lambda token: token.x1) if line_groups else []
        second_line = sorted(line_groups[1], key=lambda token: token.x1) if len(line_groups) > 1 else []
        time_token = next((token for token in first_line if TIME_RE.match(token.text)), None)
        title_tokens = [token for token in first_line if token is not time_token and not token.text.isdigit()]
        name = title_tokens[0].text if title_tokens else None
        position = " ".join(token.text for token in title_tokens[1:]) or None
        preview = " ".join(token.text for token in second_line) or None
        unread_count = badge_text(row_badges, row_tokens)
        cards.append({
            "bbox": [row_left, max(region.y1, row_top - 14), row_right, min(region.y2, row_bottom + 18)],
            "name": name,
            "position_or_job": position,
            "last_message_preview": preview,
            "time": time_token.text if time_token else None,
            "has_unread": bool(row_badges),
            "unread_count": unread_count,
            "unread_badges": [badge.as_dict() for badge in row_badges],
            "confidence": confidence_from_tokens(row_tokens),
            "ocr_text": " ".join(token.text for token in sorted(row_tokens, key=lambda token: (token.y1, token.x1))),
        })
    return cards


def cluster_tokens_into_rows(tokens: list[OcrToken]) -> list[list[OcrToken]]:
    if not tokens:
        return []
    rows: list[list[OcrToken]] = []
    current: list[OcrToken] = []
    current_bottom = 0
    current_top = 0
    for token in sorted(tokens, key=lambda item: (item.y1, item.x1)):
        if not current:
            current = [token]
            current_top = token.y1
            current_bottom = token.y2
            continue
        gap = token.y1 - current_bottom
        row_span = token.y1 - current_top
        if gap > 30 or row_span > 56:
            rows.append(current)
            current = [token]
            current_top = token.y1
            current_bottom = token.y2
        else:
            current.append(token)
            current_bottom = max(current_bottom, token.y2)
    rows.append(current)
    return rows


def split_lines(tokens: list[OcrToken]) -> list[list[OcrToken]]:
    lines: list[list[OcrToken]] = []
    for token in sorted(tokens, key=lambda item: (item.cy, item.x1)):
        for line in lines:
            center = sum(item.cy for item in line) / len(line)
            if abs(token.cy - center) <= 12:
                line.append(token)
                break
        else:
            lines.append([token])
    return sorted(lines, key=lambda line: min(token.y1 for token in line))


def extract_chat_messages(tokens: list[OcrToken], region: Region) -> list[dict]:
    chat_tokens = [
        token for token in tokens
        if in_region_point(token.cx, token.cy, region)
        and region.y1 + 130 <= token.cy <= region.y2 - 70
        and not TIME_RE.match(token.text)
        and token.text not in {"已读", "昨天"}
    ]
    groups = cluster_chat_tokens(chat_tokens)
    messages: list[dict] = []
    midpoint = region.x1 + (region.x2 - region.x1) * 0.52
    for group in groups:
        x1 = min(token.x1 for token in group)
        y1 = min(token.y1 for token in group)
        x2 = max(token.x2 for token in group)
        y2 = max(token.y2 for token in group)
        text = " ".join(token.text for token in sorted(group, key=lambda token: (token.y1, token.x1)))
        side = "outgoing" if ((x1 + x2) / 2) >= midpoint else "incoming"
        messages.append({
            "bbox": [x1, y1, x2, y2],
            "side": side,
            "text": text,
            "confidence": confidence_from_tokens(group),
        })
    return messages


def cluster_chat_tokens(tokens: list[OcrToken]) -> list[list[OcrToken]]:
    if not tokens:
        return []
    groups: list[list[OcrToken]] = []
    for token in sorted(tokens, key=lambda item: (item.cy, item.x1)):
        placed = False
        for group in groups:
            gx1 = min(item.x1 for item in group)
            gx2 = max(item.x2 for item in group)
            gy1 = min(item.y1 for item in group)
            gy2 = max(item.y2 for item in group)
            same_band = token.y1 <= gy2 + 22 and token.y2 >= gy1 - 22
            horizontally_near = token.x1 <= gx2 + 60 and token.x2 >= gx1 - 60
            if same_band and horizontally_near:
                group.append(token)
                placed = True
                break
        if not placed:
            groups.append([token])
    return sorted(groups, key=lambda group: (min(token.y1 for token in group), min(token.x1 for token in group)))


def infer_unread_chat_messages(messages: list[dict]) -> list[dict]:
    last_outgoing_bottom = -1
    for message in messages:
        if message["side"] == "outgoing":
            last_outgoing_bottom = max(last_outgoing_bottom, message["bbox"][3])
    unread = [
        message for message in messages
        if message["side"] == "incoming" and message["bbox"][1] > last_outgoing_bottom
    ]
    return unread or [message for message in messages[-1:] if message.get("side") == "incoming"]


def badge_text(badges: list[RedBadge], tokens: list[OcrToken]) -> int | None:
    if not badges:
        return None
    candidates: list[int] = []
    for badge in badges:
        for token in tokens:
            near = badge.bbox[0] - 6 <= token.cx <= badge.bbox[2] + 6 and badge.bbox[1] - 6 <= token.cy <= badge.bbox[3] + 6
            if near and token.text.isdigit():
                candidates.append(int(token.text))
    if candidates:
        return sum(candidates)
    return None


def summarize(result: dict) -> dict:
    unread_cards = result["candidate_list"]["unread_cards"]
    visual_candidates = result["candidate_list"].get("visual_unread_candidates", [])
    unread_previews = [
        {
            "name": card.get("name"),
            "unread_count": card.get("unread_count"),
            "content": card.get("last_message_preview"),
            "time": card.get("time"),
        }
        for card in unread_cards
    ]
    return {
        "has_unread": bool(result["nav"]["has_unread"] or unread_cards or visual_candidates),
        "nav_unread_count": result["nav"]["unread_count"],
        "candidate_count": len(result["candidate_list"]["cards"]),
        "unread_candidate_count": len(unread_cards),
        "visible_candidate_unread_badge_count": len(result["candidate_list"].get("visual_unread_badges", [])),
        "visible_candidate_unread_count": len(visual_candidates),
        "unread_candidate_previews": unread_previews,
        "latest_unread_chat_messages": result["chat"]["unread_messages"],
    }


def unread_summary(result: dict) -> dict:
    unread_cards = result["candidate_list"]["unread_cards"]
    nav_count = result["nav"]["unread_count"]
    card_counts = [card.get("unread_count") for card in unread_cards if isinstance(card.get("unread_count"), int)]
    sources = []
    if result["nav"]["has_unread"]:
        sources.append({
            "area": "left_nav",
            "label": "消息",
            "count": nav_count,
            "confidence": 0.9 if nav_count is not None else 0.72,
        })
    if unread_cards:
        sources.append({
            "area": "candidate_list",
            "count": sum(card_counts) if card_counts else None,
            "confidence": average(card.get("confidence", 0.8) for card in unread_cards),
        })
    visual_candidates = result["candidate_list"].get("visual_unread_candidates", [])
    if visual_candidates and not unread_cards:
        sources.append({
            "area": "candidate_list_visual",
            "count": len(visual_candidates),
            "confidence": average(item.get("confidence", 0.62) for item in visual_candidates),
        })
    return {
        "has_unread": bool(sources),
        "total_unread_estimated": nav_count if isinstance(nav_count, int) else (sum(card_counts) if card_counts else None),
        "unread_sources": sources,
    }


def important_alerts(result: dict) -> list[dict]:
    alerts = []
    for card in result["candidate_list"]["unread_cards"]:
        name = card.get("name") or "未知候选人"
        count = card.get("unread_count")
        count_text = f"{count} 条" if isinstance(count, int) else "未读"
        alerts.append({
            "type": "unread_candidate_message",
            "text": f"{name}有 {count_text}消息",
            "priority": "high",
            "confidence": card.get("confidence", 0.8),
        })
    if result["nav"]["has_unread"] and not result["candidate_list"]["unread_cards"]:
        alerts.append({
            "type": "nav_unread_without_visible_card",
            "text": "左侧消息有未读，但当前可见候选人列表未发现未读卡片",
            "priority": "medium",
            "confidence": 0.72,
        })
    visual_candidates = result["candidate_list"].get("visual_unread_candidates", [])
    if visual_candidates and not result["candidate_list"]["unread_cards"]:
        alerts.append({
            "type": "visual_candidate_unread",
            "text": f"候选人列表发现 {len(visual_candidates)} 个疑似未读卡片，需要 OCR 归并姓名和内容",
            "priority": "medium",
            "confidence": average(item.get("confidence", 0.62) for item in visual_candidates),
        })
    return alerts


def quality_report(tokens: list[OcrToken], result: dict) -> dict:
    warnings = []
    if not tokens:
        warnings.append("未提供 OCR 词框，仅完成视觉红点和区域检测")
    if result["candidate_list"].get("visual_unread_badges") and not result["candidate_list"]["cards"]:
        warnings.append("候选人列表发现红色未读区域，但缺少 OCR，无法归并为候选人卡片")
    if result["nav"]["has_unread"] and not result["candidate_list"]["unread_cards"]:
        warnings.append("未读来源可能不在当前可见候选人列表")
    avg_conf = average(token.confidence for token in tokens) if tokens else 0.0
    return {
        "ocr_confidence_avg": round(avg_conf, 4),
        "layout_confidence": 0.9,
        "needs_manual_review": (not tokens) or avg_conf < 0.6,
        "warnings": warnings,
    }


def confidence_from_tokens(tokens: list[OcrToken]) -> float:
    if not tokens:
        return 0.0
    return round(average(token.confidence for token in tokens), 4)


def average(values: Iterable[float]) -> float:
    items = list(values)
    if not items:
        return 0.0
    return sum(items) / len(items)


def in_region_point(x: float, y: float, region: Region) -> bool:
    return region.x1 <= x < region.x2 and region.y1 <= y < region.y2
