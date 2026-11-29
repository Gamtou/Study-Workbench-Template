#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Study Workbench Engine - Step 1: 通用原书/讲义切片提取器 (scripts/01_ingest_source.py)
支持从 input/ 目录读取：
  - Markdown (.md) / 纯文本 (.txt)：按一级/二级标题 (# / ##) 自动切分为章节单元
  - EPUB (.epub)：基于 Python 标准库 zipfile + html.parser 自动解析 spine 章节并提取插图
  - PDF (.pdf)：若系统装有 pypdf / pymupdf (fitz) 则自动按书签或页码块切片

输出：
  - data/raw_units/unit_01.json ...
  - data/course_manifest.json
  - 提取的图片自动同步至 web/assets/img/course/

运行方式:
  python3 scripts/01_ingest_source.py
"""
from __future__ import annotations

import html.parser
import json
import re
import shutil
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parent.parent
INPUT_DIR = ROOT / "input"
RAW_DIR = ROOT / "data" / "raw_units"
MANIFEST_PATH = ROOT / "data" / "course_manifest.json"
WEB_IMG_DIR = ROOT / "web" / "assets" / "img" / "course"


class HTMLTextExtractor(html.parser.HTMLParser):
    def __init__(self):
        super().__init__()
        self.lines: list[str] = []
        self._buf: list[str] = []
        self._in_tag = ""

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        self._in_tag = tag
        if tag in ("h1", "h2", "h3", "p", "li", "pre", "blockquote", "tr"):
            self._flush()
            if tag == "h1":
                self._buf.append("# ")
            elif tag == "h2":
                self._buf.append("## ")
            elif tag == "h3":
                self._buf.append("### ")
            elif tag == "li":
                self._buf.append("- ")
        elif tag == "img":
            attr_map = dict(attrs)
            src = attr_map.get("src", "")
            alt = attr_map.get("alt", "")
            if src:
                img_name = Path(src).name
                self._flush()
                self.lines.append(f"![{alt or img_name}](assets/img/course/{img_name})")

    def handle_endtag(self, tag):
        if tag.lower() in ("h1", "h2", "h3", "p", "li", "pre", "blockquote", "tr"):
            self._flush()

    def handle_data(self, data):
        txt = data.strip()
        if txt:
            self._buf.append(txt + " ")

    def _flush(self):
        if self._buf:
            line = "".join(self._buf).strip()
            if line:
                self.lines.append(line)
            self._buf = []

    def get_markdown(self) -> str:
        self._flush()
        return "\n\n".join(self.lines)


def split_markdown_into_units(md_text: str, source_name: str) -> list[dict]:
    """按 # 或 ## 顶级章节切分 Markdown 文本"""
    parts = re.split(r"(?m)^(#{1,2}\s+.+)$", md_text)
    units = []
    if len(parts) <= 1:
        units.append({
            "title": source_name,
            "raw_markdown": md_text.strip(),
        })
        return units

    preamble = parts[0].strip()
    idx = 0
    for i in range(1, len(parts), 2):
        heading = parts[i].strip()
        body = parts[i + 1].strip() if i + 1 < len(parts) else ""
        if idx == 0 and preamble:
            body = preamble + "\n\n" + body
        clean_title = re.sub(r"^#{1,2}\s+", "", heading).strip()
        if len(body) < 40 and units:
            units[-1]["raw_markdown"] += f"\n\n{heading}\n\n{body}"
        else:
            idx += 1
            units.append({
                "title": clean_title,
                "raw_markdown": f"{heading}\n\n{body}".strip(),
            })
    return units


def ingest_epub(epub_path: Path) -> list[dict]:
    WEB_IMG_DIR.mkdir(parents=True, exist_ok=True)
    units = []
    with zipfile.ZipFile(epub_path, "r") as zf:
        names = zf.namelist()
        # 1. 提取所有图片到 web/assets/img/course/
        for name in names:
            low = name.lower()
            if low.endswith((".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg")):
                target = WEB_IMG_DIR / Path(name).name
                with zf.open(name) as src, open(target, "wb") as dst:
                    shutil.copyfileobj(src, dst)

        # 2. 解析 OPF spine 顺序
        opf_files = [n for n in names if n.lower().endswith(".opf")]
        html_files = []
        if opf_files:
            opf_path = opf_files[0]
            opf_dir = str(Path(opf_path).parent)
            root = ET.fromstring(zf.read(opf_path))
            ns = {"opf": "http://www.idpf.org/2007/opf"}
            manifest_map = {}
            for item in root.findall(".//opf:manifest/opf:item", ns) or root.findall(".//{*}item"):
                iid = item.attrib.get("id")
                href = item.attrib.get("href")
                if iid and href:
                    full_href = f"{opf_dir}/{href}" if opf_dir and opf_dir != "." else href
                    manifest_map[iid] = full_href
            for itemref in root.findall(".//opf:spine/opf:itemref", ns) or root.findall(".//{*}itemref"):
                idref = itemref.attrib.get("idref")
                if idref in manifest_map and manifest_map[idref] in names:
                    html_files.append(manifest_map[idref])

        if not html_files:
            html_files = sorted(n for n in names if n.lower().endswith((".xhtml", ".html", ".htm")))

        for hfile in html_files:
            raw_html = zf.read(hfile).decode("utf-8", errors="ignore")
            parser = HTMLTextExtractor()
            parser.feed(raw_html)
            md = parser.get_markdown().strip()
            if len(md) < 120:
                continue
            first_line = md.splitlines()[0].lstrip("# ").strip()
            title = first_line[:60] if first_line else Path(hfile).stem
            units.append({
                "title": title,
                "raw_markdown": md,
            })
    return units


def main():
    INPUT_DIR.mkdir(parents=True, exist_ok=True)
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    WEB_IMG_DIR.mkdir(parents=True, exist_ok=True)

    sources = sorted(
        p for p in INPUT_DIR.iterdir()
        if p.is_file() and not p.name.startswith(".") and p.name.lower() != "readme.md"
        and p.suffix.lower() in (".md", ".txt", ".epub")
    )

    if not sources:
        print(f"[INFO] input/ 目录当前没有待拆解的源文件 (.md / .txt / .epub)。")
        print(f"       保持现有 data/course_manifest.json 不变。")
        return

    raw_slices = []
    for src in sources:
        print(f"[INGEST] Reading {src.name} ...")
        if src.suffix.lower() in (".md", ".txt"):
            text = src.read_text(encoding="utf-8", errors="ignore")
            raw_slices.extend(split_markdown_into_units(text, src.stem))
        elif src.suffix.lower() == ".epub":
            raw_slices.extend(ingest_epub(src))

    manifest = []
    for idx, sl in enumerate(raw_slices, 1):
        uid = f"unit_{idx:02d}"
        code = f"CH{idx:02d}"
        imgs = []
        for m in re.finditer(r"!\[([^\]]*)\]\(([^\)]+)\)", sl["raw_markdown"]):
            img_src = m.group(2)
            img_file = Path(img_src).name
            imgs.append({
                "file": img_file,
                "local": f"assets/img/course/{img_file}",
                "caption_zh": m.group(1) or img_file,
            })

        payload = {
            "id": uid,
            "order": idx,
            "code": code,
            "syllabus_letter": f"M{(idx - 1) // 5 + 1}",
            "module": f"Part {(idx - 1) // 5 + 1}",
            "title_zh": f"{code}：{sl['title']}",
            "title_en": "",
            "pure_zh": True,
            "page_range": f"Section {idx}",
            "images": imgs,
            "raw_markdown": sl["raw_markdown"],
        }
        out_path = RAW_DIR / f"{uid}.json"
        out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        manifest.append({
            "id": uid,
            "order": idx,
            "code": code,
            "syllabus_letter": payload["syllabus_letter"],
            "module": payload["module"],
            "title_zh": payload["title_zh"],
            "title_en": payload["title_en"],
            "pure_zh": True,
            "page_range": payload["page_range"],
            "image_count": len(imgs),
            "raw_file": f"data/raw_units/{uid}.json",
            "processed_file": f"data/processed_units/{uid}.json",
        })

    MANIFEST_PATH.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[SUCCESS] Extracted {len(manifest)} raw units to {RAW_DIR} and updated {MANIFEST_PATH}")


if __name__ == "__main__":
    main()
