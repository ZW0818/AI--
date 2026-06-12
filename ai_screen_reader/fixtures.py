from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from .ocr import OcrToken, dump_sidecar_ocr


def create_demo_fixture(out_dir: str | Path) -> tuple[Path, Path]:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    image_path = out / "demo_screen.png"
    ocr_path = out / "demo_screen.ocr.json"

    width, height = 1280, 804
    image = Image.new("RGB", (width, height), "#ffffff")
    draw = ImageDraw.Draw(image)
    font = ImageFont.load_default()
    tokens: list[OcrToken] = []

    draw.rectangle((0, 0, 124, height), fill="#02383c")
    draw.rounded_rectangle((12, 178, 118, 220), radius=8, fill="#07545a")
    add_text(draw, tokens, "消息", (48, 192), font)
    draw.ellipse((84, 185, 118, 207), fill="#ff355d")
    add_text(draw, tokens, "204", (93, 190), font)

    draw.rectangle((124, 0, 512, height), fill="#fafafa")
    add_text(draw, tokens, "全部", (144, 102), font)
    add_text(draw, tokens, "新招呼(142)", (188, 102), font)
    add_text(draw, tokens, "沟通中", (285, 102), font)
    add_text(draw, tokens, "已约面", (358, 102), font)

    candidates = [
        ("杨莹", "自拍馆前台日结300-500+包吃住", "女生比较喜欢的那种", "14:38", 3),
        ("吴女士", "自拍馆前台日结300-500+包吃住", "地址在哪", "14:11", 1),
        ("程司鑫宇", "自拍馆前台日结300-500+包吃住", "可以的", "13:10", 1),
        ("谢女士", "自拍馆前台日结300-500+包吃住", "好的，我搜了一下，这个品牌", "09:18", 1),
        ("灵灵", "自拍馆前台日结300-500+包吃住", "喜欢的晚笑", "06:47", 0),
    ]
    y = 172
    for index, (name, job, preview, time_text, unread) in enumerate(candidates):
        if index == len(candidates) - 1:
            draw.rectangle((128, y - 16, 506, y + 58), fill="#ececf1")
        draw.ellipse((142, y, 178, y + 36), fill="#5c7885")
        if unread:
            draw.ellipse((168, y - 4, 190, y + 18), fill="#ff355d")
            add_text(draw, tokens, str(unread), (175, y - 2), font)
        add_text(draw, tokens, name, (196, y + 2), font)
        add_text(draw, tokens, job, (238, y + 2), font)
        add_text(draw, tokens, preview, (196, y + 28), font)
        add_text(draw, tokens, time_text, (466, y + 2), font)
        y += 82

    draw.rectangle((512, 0, width, height), fill="#ffffff")
    add_text(draw, tokens, "灵灵", (534, 56), font)
    add_text(draw, tokens, "沟通职位：自拍视频台日结300-500+包吃住", (906, 154), font)
    draw.rounded_rectangle((596, 238, 670, 270), radius=5, fill="#f0f0f5")
    add_text(draw, tokens, "是网吧吗", (604, 246), font)
    draw.rounded_rectangle((704, 347, 1196, 425), radius=5, fill="#bceff1")
    add_text(draw, tokens, "了解过自拍馆没，不了解的话，可以抖音小红书搜搜看", (716, 358), font)
    add_text(draw, tokens, "专门接待女孩自拍视频的我们在运营的品牌", (716, 386), font)
    draw.rounded_rectangle((1116, 433, 1196, 458), radius=5, fill="#bceff1")
    add_text(draw, tokens, "自拍馆哦", (1128, 440), font)
    draw.rounded_rectangle((1090, 492, 1196, 516), radius=5, fill="#bceff1")
    add_text(draw, tokens, "平时喜欢自拍吗", (1100, 498), font)
    draw.rounded_rectangle((596, 596, 684, 628), radius=5, fill="#f0f0f5")
    add_text(draw, tokens, "喜欢的", (604, 604), font)

    image.save(image_path)
    dump_sidecar_ocr(tokens, ocr_path)
    return image_path, ocr_path


def add_text(draw: ImageDraw.ImageDraw, tokens: list[OcrToken], text: str, xy: tuple[int, int], font: ImageFont.ImageFont) -> None:
    draw.text(xy, text, fill="#2b2f33", font=font)
    bbox = draw.textbbox(xy, text, font=font)
    tokens.append(OcrToken(text=text, bbox=bbox, confidence=1.0))
