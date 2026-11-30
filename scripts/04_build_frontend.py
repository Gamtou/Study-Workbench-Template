#!/usr/bin/env python3
"""检查已提交的页面与构建产物，不写入文件。"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from urllib.parse import unquote

WEB = Path(__file__).resolve().parent.parent / "web"
SHELL_FILES = ("index.html", "sw.js", "manifest.webmanifest", "assets/offline_manifest.json", "data/db.js", "data/course_db.js")


def main() -> int:
    errors = []
    for name in SHELL_FILES:
        if not (WEB / name).is_file():
            errors.append(f"缺少 web/{name}，先运行 scripts/03_build_db.py")
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1

    page = (WEB / "index.html").read_text(encoding="utf-8")
    for anchor in ('id="reader"', 'src="data/db.js"', 'src="data/course_db.js"', 'serviceWorker.register'):
        if anchor not in page:
            errors.append(f"页面缺少 {anchor}")
    if not page.rstrip().endswith("</html>"):
        errors.append("页面缺少结束标签")

    try:
        manifest = json.loads((WEB / "manifest.webmanifest").read_text(encoding="utf-8"))
        offline = json.loads((WEB / "assets/offline_manifest.json").read_text(encoding="utf-8"))
        assets = [icon["src"] for icon in manifest["icons"]] + offline["images"] + offline["pdfs"]
        for asset in assets:
            if not (WEB / unquote(asset)).is_file():
                errors.append(f"缺少清单资源 web/{asset}")
    except (ValueError, KeyError, TypeError) as exc:
        errors.append(f"离线清单格式错误: {exc}")

    node = shutil.which("node")
    if node:
        sources = {name: (WEB / name).read_text(encoding="utf-8") for name in SHELL_FILES if name.endswith(".js")}
        sources.update({f"index.html 内联脚本 {i}": code for i, code in enumerate(re.findall(r"<script>(.*?)</script>", page, re.S), 1)})
        for name, code in sources.items():
            checked = subprocess.run([node, "--check", "-"], input=code, encoding="utf-8", text=True, capture_output=True)
            if checked.returncode:
                errors.append(f"{name}: {checked.stderr.strip()}")
    else:
        print("未找到 Node.js，已跳过 JavaScript 语法检查")

    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    print("前端和离线资源校验通过")
    return 0


if __name__ == "__main__":
    sys.exit(main())
