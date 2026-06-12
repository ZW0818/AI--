from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

from .detector import detect_screen
from .fixtures import create_demo_fixture
from .ocr import load_sidecar_ocr


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="ai-screen-reader",
        description="Detect unread badges, candidate cards, and unread chat messages from recruiting chat screenshots.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    detect_parser = subparsers.add_parser("detect", help="analyze a screenshot and print JSON")
    detect_parser.add_argument("image", help="screenshot image path")
    detect_parser.add_argument("--ocr-json", help="optional sidecar OCR JSON path")
    detect_parser.add_argument("--pretty", action="store_true", help="pretty-print JSON")
    detect_parser.add_argument("--output", "-o", help="write result JSON to this path")

    fixture_parser = subparsers.add_parser("make-fixture", help="create a synthetic screenshot and OCR sidecar")
    fixture_parser.add_argument("--out-dir", default="samples", help="output directory")

    subparsers.add_parser("self-check", help="run the built-in offline acceptance check")

    args = parser.parse_args(argv)
    if args.command == "detect":
        return run_detect(args)
    if args.command == "make-fixture":
        image_path, ocr_path = create_demo_fixture(args.out_dir)
        print(json.dumps({"image": str(image_path), "ocr_json": str(ocr_path)}, ensure_ascii=False, indent=2))
        return 0
    if args.command == "self-check":
        return run_self_check()
    raise AssertionError(f"unhandled command {args.command!r}")


def run_detect(args: argparse.Namespace) -> int:
    try:
        tokens = load_sidecar_ocr(args.ocr_json)
        result = detect_screen(args.image, tokens)
    except Exception as exc:
        print(f"detect failed: {exc}", file=sys.stderr)
        return 2
    payload = json.dumps(result, ensure_ascii=False, indent=2 if args.pretty else None)
    if args.output:
        output_path = Path(args.output)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(payload + "\n", encoding="utf-8")
        print(f"saved result to {output_path}")
    else:
        print(payload)
    return 0


def run_self_check() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        image_path, ocr_path = create_demo_fixture(tmp)
        result = detect_screen(image_path, load_sidecar_ocr(ocr_path))
    summary = result["summary"]
    failures = []
    if summary["nav_unread_count"] != 204:
        failures.append(f"nav unread expected 204, got {summary['nav_unread_count']}")
    if summary["candidate_count"] != 5:
        failures.append(f"candidate count expected 5, got {summary['candidate_count']}")
    if summary["unread_candidate_count"] != 4:
        failures.append(f"unread candidate count expected 4, got {summary['unread_candidate_count']}")
    if not any(item["name"] == "杨莹" and item["unread_count"] == 3 for item in summary["unread_candidate_previews"]):
        failures.append("missing 杨莹 unread card with count 3")
    if not any("喜欢的" in item["text"] for item in summary["latest_unread_chat_messages"]):
        failures.append("missing latest incoming unread chat message")

    report = {
        "ok": not failures,
        "failures": failures,
        "summary": summary,
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
