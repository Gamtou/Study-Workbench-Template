#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Study Workbench Engine - Step 2: 通用章节单元 Schema 与质量校验器 (scripts/02_validate_units.py)
检查 data/processed_units/*.json 是否符合引擎渲染标准：
  1. 必填顶层字段
  2. 启用挖空时检查红蓝标记
  3. content_blocks 块格式合法（支持 heading, paragraph, list, table, image, callout, code）
  4. interactive 题组按配置校验

运行方式:
  python3 scripts/02_validate_units.py
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROC_DIR = ROOT / "data" / "processed_units"
MANIFEST_PATH = ROOT / "data" / "course_manifest.json"

VALID_BLOCK_TYPES = {"heading", "h2", "h3", "h4", "paragraph", "p", "list", "list_item", "table", "image", "callout", "code", "video", "link"}


def validate():
    config = json.loads((ROOT / "project.config.json").read_text(encoding="utf-8"))
    use_cloze = config.get("reading_defaults", {}).get("enable_cloze_bar", True)
    use_flashcards = config.get("quiz", {}).get("enable_flashcards", True)
    proc_files = sorted(PROC_DIR.glob("*.json"))
    if not proc_files:
        print(f"[FAIL] No processed unit JSON files found in {PROC_DIR}")
        sys.exit(1)

    errors = []
    total_red = 0
    total_blue = 0
    total_code = 0
    total_fc = 0
    total_qz = 0

    for pf in proc_files:
        uid = pf.stem
        try:
            data = json.loads(pf.read_text(encoding="utf-8"))
        except Exception as e:
            errors.append(f"[{uid}] Invalid JSON syntax: {e}")
            continue

        raw_str = json.dumps(data, ensure_ascii=False)

        for req_key in ("id", "code", "title_zh", "content_blocks", "interactive"):
            if req_key not in data:
                errors.append(f"[{uid}] Missing required top-level key '{req_key}'")

        red_count = len(re.findall(r"\[\[R:[^\]]+\]\]", raw_str))
        blue_count = len(re.findall(r"\[\[B:[^\]]+\]\]", raw_str))
        total_red += red_count
        total_blue += blue_count

        if use_cloze and red_count < 4:
            errors.append(f"[{uid}] Too few [[R:...]] red highlights ({red_count} < 4)")
        if use_cloze and blue_count < 3:
            errors.append(f"[{uid}] Too few [[B:...]] blue highlights ({blue_count} < 3)")

        blocks = data.get("content_blocks") or []
        if not blocks:
            errors.append(f"[{uid}] content_blocks cannot be empty")
        for idx, b in enumerate(blocks, 1):
            bt = b.get("type")
            if bt not in VALID_BLOCK_TYPES:
                errors.append(f"[{uid}] Block #{idx} has unsupported type '{bt}'")
            if bt == "code":
                total_code += 1
                if not b.get("code"):
                    errors.append(f"[{uid}] Code block #{idx} is missing 'code' string")

        inter = data.get("interactive") or {}
        fcs = inter.get("flashcards") or []
        bg = inter.get("bucket_game") or {}
        sms = inter.get("scenario_matches") or []
        qzs = inter.get("quizzes") or []

        if use_flashcards and len(fcs) < 2:
            errors.append(f"[{uid}] interactive.flashcards needs >= 2 items (got {len(fcs)})")
        if not bg.get("buckets") or len(bg.get("items") or []) < 2:
            errors.append(f"[{uid}] interactive.bucket_game needs buckets and >= 2 items")
        if len(sms) < 1:
            errors.append(f"[{uid}] interactive.scenario_matches needs >= 1 item")
        if len(qzs) < 1:
            errors.append(f"[{uid}] interactive.quizzes needs >= 1 item")

        total_fc += len(fcs)
        total_qz += len(qzs)

    if errors:
        print(f"\n[VALIDATION FAILED] Found {len(errors)} error(s):")
        for e in errors:
            print("  -", e)
        sys.exit(1)

    print(f"\n[ALL PASSED] Validated {len(proc_files)} unit(s) in {PROC_DIR}:")
    print(f"  - Red Highlights [[R:...]]: {total_red}")
    print(f"  - Blue Highlights [[B:...]]: {total_blue}")
    print(f"  - Annotated Code Blocks: {total_code}")
    print(f"  - Flashcards: {total_fc} | Quizzes: {total_qz}")


if __name__ == "__main__":
    validate()
