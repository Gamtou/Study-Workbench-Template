#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Study Workbench Engine - Step 3: 通用学习数据库与离线清单编译器 (scripts/03_build_db.py)
读取：
  - project.config.json（品牌、主题色、纯中文/双语默认模式、分类定义）
  - data/processed_units/*.json（核心章节 JSON，自动按 H2 拆分为轻量化「知识节点 course_node」与「独立闯关节点 course_quiz」）
  - data/extra_items/*.json（可选：思维模型、实战复盘、外部工具传送门等附加条目）

编译输出：
  - web/data/db.js          (window.SBL_DATABASE + window.WORKBENCH_CONFIG)
  - web/data/course_db.js   (window.SBL_COURSE_DB)
  - web/manifest.webmanifest
  - web/assets/offline_manifest.json

运行方式:
  python3 scripts/03_build_db.py
"""
from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "project.config.json"
PROC_DIR = ROOT / "data" / "processed_units"
EXTRA_DIR = ROOT / "data" / "extra_items"
WEB_DIR = ROOT / "web"
OUT_DB_JS = WEB_DIR / "data" / "db.js"
OUT_COURSE_JS = WEB_DIR / "data" / "course_db.js"
OUT_MANIFEST = WEB_DIR / "manifest.webmanifest"
OUT_OFFLINE = WEB_DIR / "assets" / "offline_manifest.json"

RED_MAX = 32
BLUE_MAX = 120
_RE_R = re.compile(r"\[\[R:([^\]]+)\]\]")
_RE_B = re.compile(r"\[\[B:([^\]]+)\]\]")

RECAP_H2_PAT = re.compile(
    r"(思维导图|一页速记|一页串起|本讲速记|本讲知识地图|本章总结|本章速记|本章地图|随堂测验回顾|随堂测验复盘)"
)

TYPE_NORM = {
    "h2": ("heading", 2),
    "h3": ("heading", 3),
    "h4": ("heading", 4),
    "p": ("paragraph", None),
}


def soften_highlights(text):
    if not isinstance(text, str) or "[[" not in text:
        return text
    text = _RE_R.sub(lambda m: m.group(0) if len(m.group(1)) <= RED_MAX else m.group(1), text)
    text = _RE_B.sub(lambda m: m.group(0) if len(m.group(1)) <= BLUE_MAX else m.group(1), text)
    return text


def walk_soften(obj):
    if isinstance(obj, str):
        return soften_highlights(obj)
    if isinstance(obj, list):
        return [walk_soften(x) for x in obj]
    if isinstance(obj, dict):
        skip_keys = {"local", "src", "id", "code", "video_id", "unit_id", "quiz_id", "language"}
        return {k: (walk_soften(v) if k not in skip_keys else v) for k, v in obj.items()}
    return obj


def normalize_blocks(blocks):
    norm = []
    for idx, b in enumerate(blocks, 1):
        b = dict(b)
        b["block_id"] = b.get("block_id") or idx
        t = b.get("type", "paragraph")
        if t in TYPE_NORM:
            new_t, lv = TYPE_NORM[t]
            b["type"] = new_t
            if lv:
                b["level"] = b.get("level") or lv
        if b["type"] == "image":
            b["local"] = b.get("local") or b.get("src") or ""
            b["zh"] = b.get("zh") or b.get("caption_zh") or ""
            b["caption"] = b.get("caption") or b.get("alt_en") or b.get("alt") or ""
        norm.append(b)
    return norm


def strip_num_prefix(text: str) -> str:
    if not text:
        return ""
    s = re.sub(r"^\d+(?:\.\d+)?[.)、\s]+\s*", "", text.strip())
    return s.strip() or text.strip()


def strip_unit_code_prefix(text: str, code: str) -> str:
    if not text:
        return ""
    s = re.sub(rf"^{re.escape(code)}\s*[:：\-—]\s*", "", text.strip(), flags=re.I)
    return s.strip() or text.strip()


def blocks_plain_text(blocks) -> str:
    parts = []
    for b in blocks:
        for k in ("zh", "en", "title_zh", "title_en", "code", "explain_zh"):
            if isinstance(b.get(k), str):
                parts.append(b[k])
        for it in b.get("items") or []:
            if isinstance(it, dict):
                parts.append(it.get("zh") or "")
                parts.append(it.get("en") or "")
        for r in b.get("rows") or []:
            if isinstance(r, list):
                parts.extend(str(c) for c in r)
    return "\n".join(parts)


def estimate_reading_min(blocks) -> int:
    txt = re.sub(r"\[\[[RB]:|\]\]", "", blocks_plain_text(blocks))
    zh_chars = len(re.findall(r"[\u4e00-\u9fff]", txt))
    en_words = len(re.findall(r"[A-Za-z]{2,}", txt))
    imgs = sum(1 for b in blocks if b.get("type") == "image")
    tbls = sum(1 for b in blocks if b.get("type") == "table")
    codes = sum(1 for b in blocks if b.get("type") == "code")
    mins = (zh_chars / 320.0) + (en_words / 500.0) * 0.4 + imgs * 0.8 + tbls * 0.8 + codes * 1.2
    return max(2, min(25, round(mins)))


def renumber_and_promote(blocks):
    out = []
    for idx, b in enumerate(blocks, 1):
        nb = dict(b)
        nb["block_id"] = idx
        if nb.get("type") == "heading":
            lv = nb.get("level") or 3
            nb["level"] = max(2, lv - 1)
        out.append(nb)
    return out


def detect_is_pure_zh(blocks, unit_data: dict, default_pure_zh: bool) -> bool:
    if "pure_zh" in unit_data:
        return bool(unit_data["pure_zh"])
    # 如果没有任何 paragraph/list 带英文翻译，则自动判定为纯中文单栏阅读
    for b in blocks:
        if b.get("type") in ("paragraph", "p") and (b.get("en") or "").strip():
            return False
        if b.get("type") == "list":
            for it in b.get("items") or []:
                if isinstance(it, dict) and (it.get("en") or "").strip():
                    return False
    return default_pure_zh


def build():
    config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    categories = config.get("categories") or []
    core_cat_id = categories[0]["id"] if categories else "core_chapters"
    app_version = str(config.get("version", "1.0.0"))
    use_flashcards = config.get("quiz", {}).get("enable_flashcards", True)
    default_pure_zh = (config.get("reading_defaults", {}).get("default_lang_mode", "zh") == "zh")

    proc_files = sorted(PROC_DIR.glob("*.json"))
    units_raw = [json.loads(p.read_text(encoding="utf-8")) for p in proc_files]
    units_raw.sort(key=lambda u: u.get("order", 999))

    course_items = []
    unit_nodes_map = {}
    sections_seen = {}
    sections_list = []

    global_order = 0
    total_blocks = 0

    for u in units_raw:
        u = walk_soften(u)
        unit_id = u["id"]
        unit_code = u.get("code") or unit_id.upper()
        cat_id = u.get("category_id") or core_cat_id
        if not any(c["id"] == cat_id for c in categories):
            cat_id = core_cat_id

        letter = u.get("syllabus_letter") or unit_code
        module_name = u.get("module") or f"{letter} 模块"
        module_en = u.get("module_en") or ""
        if letter not in sections_seen:
            sections_seen[letter] = True
            sections_list.append({
                "letter": letter,
                "name_zh": module_name,
                "name_en": module_en or letter,
            })

        page_range = u.get("page_range") or ""
        unit_title_zh = strip_unit_code_prefix(u.get("title_zh") or "", unit_code)
        unit_title_en = strip_unit_code_prefix(u.get("title_en") or "", unit_code)
        unit_mc = u.get("mission_clear") or []
        unit_inter = u.get("interactive") or {}

        blocks = normalize_blocks(u.get("content_blocks") or [])
        if not blocks:
            raise ValueError(f"{unit_id}: content_blocks 不能为空")
        total_blocks += len(blocks)
        is_pure_zh = detect_is_pure_zh(blocks, u, default_pure_zh)

        h2_indices = [i for i, b in enumerate(blocks) if b.get("type") == "heading" and b.get("level") == 2]
        if not h2_indices:
            h2_indices = [0]

        knowledge_slices = []
        recap_slices = []
        for k, start in enumerate(h2_indices):
            end = h2_indices[k + 1] if k + 1 < len(h2_indices) else len(blocks)
            sl = blocks[start:end]
            head_zh = (sl[0].get("zh") or sl[0].get("en") or "") if sl else ""
            if RECAP_H2_PAT.search(head_zh):
                recap_slices.append(sl)
            else:
                knowledge_slices.append(sl)

        if not knowledge_slices:
            knowledge_slices = recap_slices
            recap_slices = []

        quiz_id = f"{unit_id}_quiz"
        this_unit_ids = []
        node_total = len(knowledge_slices)
        preface = blocks[:h2_indices[0]]

        for idx, sl in enumerate(knowledge_slices, 1):
            global_order += 1
            head_block = sl[0]
            body_blocks = sl[1:] if head_block.get("type") == "heading" else sl
            clean_zh = strip_num_prefix(head_block.get("zh") or head_block.get("en") or f"知识点 {idx}")
            clean_en = strip_num_prefix(head_block.get("en") or "")
            clean_zh_plain = re.sub(r"\[\[[RB]:([^\]]+)\]\]", r"\1", clean_zh)
            clean_en_plain = re.sub(r"\[\[[RB]:([^\]]+)\]\]", r"\1", clean_en)

            node_code = f"{unit_code}.{idx}"
            node_id = f"{unit_id}_n{idx:02d}"
            this_unit_ids.append(node_id)
            if idx == 1:
                body_blocks = preface + body_blocks
            promoted_blocks = renumber_and_promote(body_blocks)

            # 匹配或继承星级
            node_mc = unit_mc if idx == 1 else []
            prio_lvl = "memorize" if any(m.get("priority_level") == "memorize" for m in unit_mc) else "familiar"
            prio_lbl = "★★ 核心" if prio_lvl == "memorize" else "★ 熟悉"

            course_items.append({
                "id": node_id,
                "order": global_order,
                "category_id": cat_id,
                "resource_type": "course_node",
                "mode": "full",
                "translated": True,
                "pure_zh": is_pure_zh,
                "syllabus_letter": letter,
                "module": module_name,
                "unit_id": unit_id,
                "unit_code": unit_code,
                "unit_title_zh": unit_title_zh,
                "unit_title_en": unit_title_en,
                "node_code": node_code,
                "node_index": idx,
                "node_total": node_total,
                "quiz_id": quiz_id,
                "title_zh": f"{node_code} {clean_zh_plain}",
                "title_en": f"{node_code} {clean_en_plain}" if clean_en_plain else "",
                "page_range": page_range,
                "session_zh": f"{unit_code} · {page_range}" if page_range else unit_code,
                "priority": prio_lbl,
                "priority_level": prio_lvl,
                "reading_time_min": estimate_reading_min(promoted_blocks),
                "summary_zh": u.get("summary_zh") if idx == 1 else "",
                "exam_tips_zh": u.get("exam_tips_zh") if idx == 1 else [],
                "key_terms": u.get("key_terms") if idx == 1 else [],
                "mission_clear": node_mc,
                "content_blocks": promoted_blocks,
            })

        # 生成该章独立闯关节点
        global_order += 1
        this_unit_ids.append(quiz_id)
        recap_blocks = []
        bid = 0
        for sl in recap_slices:
            for b in sl:
                bid += 1
                nb = dict(b)
                nb["block_id"] = bid
                recap_blocks.append(nb)

        fc_n = len(unit_inter.get("flashcards") or []) if use_flashcards else 0
        bg_n = len((unit_inter.get("bucket_game") or {}).get("items") or [])
        sm_n = len(unit_inter.get("scenario_matches") or [])
        qz_n = len(unit_inter.get("quizzes") or [])

        course_items.append({
            "id": quiz_id,
            "order": global_order,
            "category_id": cat_id,
            "resource_type": "course_quiz",
            "mode": "full",
            "translated": True,
            "pure_zh": is_pure_zh,
            "syllabus_letter": letter,
            "module": module_name,
            "unit_id": unit_id,
            "unit_code": unit_code,
            "unit_title_zh": unit_title_zh,
            "unit_title_en": unit_title_en,
            "node_code": f"{unit_code} 闯关",
            "first_node_id": this_unit_ids[0] if this_unit_ids else None,
            "title_zh": f"🎮 {unit_code} 复盘与闯关 · {unit_title_zh}",
            "title_en": f"{unit_code} Interactive Self-Test Hub" if unit_title_en else "",
            "page_range": page_range,
            "session_zh": (f"闪卡{fc_n} · " if use_flashcards else "") + f"归类{bg_n} · 情境{sm_n} · 测验{qz_n}",
            "quiz_counts": {"fc": fc_n, "bucket": bg_n, "sm": sm_n, "qz": qz_n},
            "reading_time_min": max(4, round(fc_n * 0.7 + bg_n * 0.5 + sm_n * 1.0 + qz_n * 1.2)),
            "summary_zh": u.get("summary_zh") or "",
            "exam_tips_zh": u.get("exam_tips_zh") or [],
            "key_terms": u.get("key_terms") or [],
            "mission_clear": unit_mc,
            "content_blocks": recap_blocks,
            "interactive": unit_inter,
        })
        unit_nodes_map[unit_id] = this_unit_ids

    # 读取可选的 extra_items (思维模型、案例、外部链接等)
    extra_items = []
    if EXTRA_DIR.exists():
        for ef in sorted(EXTRA_DIR.glob("*.json")):
            ed = json.loads(ef.read_text(encoding="utf-8"))
            if isinstance(ed, list):
                extra_items.extend(ed)
            elif isinstance(ed, dict):
                extra_items.append(ed)

    now_str = datetime.now().strftime("%Y-%m-%d %H:%M")

    # 1. 写入 web/data/course_db.js
    course_payload = {
        "generated_at": now_str,
        "version": app_version,
        "syllabus_sections": sections_list,
        "unit_nodes_map": unit_nodes_map,
        "category": categories[0] if categories else {
            "id": "core_chapters",
            "icon": "book",
            "name_zh": "📘 核心章节精讲",
            "name_en": "Core Book Chapters",
            "blurb_zh": "按章节拆解的知识节点与四合一互动闯关舱。",
        },
        "items": course_items,
    }
    OUT_COURSE_JS.parent.mkdir(parents=True, exist_ok=True)
    OUT_COURSE_JS.write_text(
        "// Auto-generated by scripts/03_build_db.py\nwindow.SBL_COURSE_DB = "
        + json.dumps(course_payload, ensure_ascii=False, separators=(",", ":"))
        + ";\n",
        encoding="utf-8",
    )

    # 2. 写入 web/data/db.js (包含 WORKBENCH_CONFIG + SBL_DATABASE)
    db_payload = {
        "meta": {
            "title": config.get("brand", {}).get("title", "Study Workbench"),
            "subtitle": config.get("brand", {}).get("subtitle", ""),
            "last_updated": now_str,
            "version": app_version,
            "source_url": config.get("brand", {}).get("source_url", "#"),
            "epsm_fact_zh": config.get("hero", {}).get("callout_tip", ""),
            "syllabus_sections": sections_list,
            "stats": {
                "articles": len(extra_items),
                "pdfs": 0,
                "videos": 0,
                "blocks": total_blocks,
            },
        },
        "categories": categories,
        "items": extra_items,
    }
    OUT_DB_JS.write_text(
        "// Auto-generated by scripts/03_build_db.py\n"
        "window.WORKBENCH_CONFIG = " + json.dumps(config, ensure_ascii=False, indent=2) + ";\n"
        "window.SBL_DATABASE = " + json.dumps(db_payload, ensure_ascii=False, separators=(",", ":")) + ";\n",
        encoding="utf-8",
    )

    # 3. 写入 PWA manifest.webmanifest 与 offline_manifest.json
    brand = config.get("brand", {})
    pwa_manifest = {
        "name": brand.get("title", "Study Workbench"),
        "short_name": brand.get("logo_text", "SWB"),
        "start_url": "./index.html",
        "display": "standalone",
        "background_color": "#f5f3ef",
        "theme_color": brand.get("accent_color", "#2563eb"),
        "icons": [
            {"src": f"assets/icons/icon-{size}.png", "sizes": f"{size}x{size}", "type": "image/png"}
            for size in (192, 512)
        ],
    }
    OUT_MANIFEST.write_text(json.dumps(pwa_manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    imgs = sorted(quote(p.relative_to(WEB_DIR).as_posix()) for p in (WEB_DIR / "assets" / "img" / "course").glob("*.*") if not p.name.startswith("."))
    pdfs = sorted(quote(p.relative_to(WEB_DIR).as_posix()) for p in (WEB_DIR / "assets" / "pdfs").glob("*.pdf"))
    OUT_OFFLINE.parent.mkdir(parents=True, exist_ok=True)
    OUT_OFFLINE.write_text(
        json.dumps({"core": ["./", "./index.html", "./data/db.js", "./data/course_db.js"], "images": imgs, "pdfs": pdfs}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    print(f"[SUCCESS] Built Study Workbench DB:")
    print(f"  - {OUT_DB_JS} ({OUT_DB_JS.stat().st_size / 1024:.1f} KB)")
    print(f"  - {OUT_COURSE_JS} ({OUT_COURSE_JS.stat().st_size / 1024:.1f} KB, {len(course_items)} nodes)")


if __name__ == "__main__":
    build()
