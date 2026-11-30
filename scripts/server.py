#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Study Workbench Engine - 本地学习工作台服务（零第三方依赖，Python 标准库）：
1. 静态托管 web/ 目录（正确输出 .webmanifest / .svg / .png / .pdf MIME，sw.js 与 index.html 禁止强缓存）
2. 提供 Mac ↔ iPad / 多端双向进度同步接口：
   - GET  /api/health : 健康检查
   - GET  /api/state  : 拉取服务端合并后的最新学习状态
   - POST /api/state  : 按条目级时间戳合并客户端状态（支持已掌握、收藏、笔记、闪卡与闯关通关记录、自定义导入）并原子落盘至 data/user_state.json

运行方式: python3 scripts/server.py --host 127.0.0.1 --port 8766
"""
from __future__ import annotations

import argparse
import json
import mimetypes
import os
import threading
import time
import webbrowser
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent
WEB_DIR = ROOT / "web"
STATE_PATH = Path(os.environ.get("SWB_STATE_PATH") or ROOT / "data" / "user_state.json")
STATE_LOCK = threading.Lock()

mimetypes.add_type("application/manifest+json", ".webmanifest")
mimetypes.add_type("image/svg+xml", ".svg")


def empty_state() -> dict:
    return {
        "version": 1,
        "updated_at": 0,
        "mastered": {},      # { id: { v: 1|0, ts: ms } }
        "starred": {},       # { id: { v: 1|0, ts: ms } }
        "notes": {},         # { id: { v: str, ts: ms } }
        "course_prog": {},   # { key: { v: any|None, ts: ms } }
        "recent": {"v": [], "ts": 0},
        "custom": {},        # { id: { v: obj|None, ts: ms } }
    }


def load_state() -> dict:
    if not STATE_PATH.exists():
        return empty_state()
    try:
        data = json.loads(STATE_PATH.read_text(encoding="utf-8"))
        if isinstance(data, dict) and data.get("version") == 1:
            base = empty_state()
            base.update(data)
            return base
    except Exception:
        pass
    return empty_state()


def save_state(state: dict) -> None:
    STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp = STATE_PATH.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, STATE_PATH)


def merge_map(server_map: dict, client_map: dict) -> dict:
    out = dict(server_map or {})
    for k, entry in (client_map or {}).items():
        if not isinstance(entry, dict) or "ts" not in entry:
            continue
        ts = int(entry.get("ts") or 0)
        cur = out.get(k)
        if cur is None or ts > int(cur.get("ts") or 0):
            out[k] = {"v": entry.get("v"), "ts": ts}
    return out


def merge_states(server_st: dict, client_st: dict) -> dict:
    merged = empty_state()
    merged["mastered"] = merge_map(server_st.get("mastered"), client_st.get("mastered"))
    merged["starred"] = merge_map(server_st.get("starred"), client_st.get("starred"))
    merged["notes"] = merge_map(server_st.get("notes"), client_st.get("notes"))
    merged["course_prog"] = merge_map(server_st.get("course_prog"), client_st.get("course_prog"))
    merged["custom"] = merge_map(server_st.get("custom"), client_st.get("custom"))

    s_rec = server_st.get("recent") or {"v": [], "ts": 0}
    c_rec = client_st.get("recent") or {"v": [], "ts": 0}
    merged["recent"] = c_rec if int(c_rec.get("ts") or 0) > int(s_rec.get("ts") or 0) else s_rec
    merged["updated_at"] = max(
        int(server_st.get("updated_at") or 0),
        int(client_st.get("updated_at") or 0),
        int(time.time() * 1000),
    )
    return merged


class WorkbenchHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(WEB_DIR), **kwargs)

    def log_message(self, format, *args):
        pass

    def _send_json(self, payload: dict, status: int = 200):
        body = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def end_headers(self):
        path = urlparse(self.path).path
        if path in ("/", "/index.html", "/sw.js", "/manifest.webmanifest", "/assets/offline_manifest.json"):
            self.send_header("Cache-Control", "no-cache")
        elif path.startswith("/data/"):
            self.send_header("Cache-Control", "no-cache")
        super().end_headers()

    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/api/health":
            self._send_json({"ok": True, "server_time": int(time.time() * 1000)})
            return
        if path == "/api/state":
            with STATE_LOCK:
                st = load_state()
            self._send_json({"ok": True, "state": st, "server_time": int(time.time() * 1000)})
            return
        super().do_GET()

    def do_POST(self):
        path = urlparse(self.path).path
        if path != "/api/state":
            self._send_json({"ok": False, "error": "not_found"}, HTTPStatus.NOT_FOUND)
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length < 0:
                self._send_json({"ok": False, "error": "invalid_content_length"}, HTTPStatus.BAD_REQUEST)
                return
            if length > 10 * 1024 * 1024:
                self._send_json({"ok": False, "error": "payload_too_large"}, HTTPStatus.REQUEST_ENTITY_TOO_LARGE)
                return
            raw = self.rfile.read(length) if length > 0 else b"{}"
            payload = json.loads(raw.decode("utf-8"))
            client_st = payload.get("state") if isinstance(payload, dict) and "state" in payload else payload
            if not isinstance(client_st, dict):
                self._send_json({"ok": False, "error": "invalid_state"}, HTTPStatus.BAD_REQUEST)
                return
            with STATE_LOCK:
                server_st = load_state()
                merged = merge_states(server_st, client_st)
                save_state(merged)
            self._send_json({"ok": True, "state": merged, "server_time": int(time.time() * 1000)})
        except Exception as exc:
            self._send_json({"ok": False, "error": str(exc)}, HTTPStatus.BAD_REQUEST)


def main():
    parser = argparse.ArgumentParser(description="Study Workbench Local Server + Sync Engine")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8766)
    parser.add_argument("--open", action="store_true", help="Automatically open browser")
    args = parser.parse_args()
    httpd = ThreadingHTTPServer((args.host, args.port), WorkbenchHandler)
    url = f"http://{args.host}:{httpd.server_address[1]}/index.html"
    print(f"[Study Workbench Engine] Listening on {url}", flush=True)
    if args.open:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()


if __name__ == "__main__":
    main()
