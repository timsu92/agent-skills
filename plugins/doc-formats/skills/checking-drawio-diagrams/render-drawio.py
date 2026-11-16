#!/usr/bin/env python3
"""把 .drawio 包成可以用瀏覽器打開的 HTML，用來真的看一眼排版。

drawio MCP 沒有輸出圖片的工具，多數環境也沒裝 drawio CLI。但如果目前的
Obsidian vault 裝了 drawio-editor plugin，它自帶完整的 drawio webapp，裡面有
`js/viewer-static.min.js`。這支腳本把圖塞進那個 viewer，產生一個 HTML 頁面；
再用瀏覽器（或 playwright）開來看，就能看到真正的渲染結果，不必靠估算。

這條路是否可行取決於兩件事：這裡是不是 Obsidian vault、vault 裡有沒有裝這顆
plugin——不是每個專案都有。腳本會自動從第一個 .drawio 檔案所在目錄往上找
.obsidian，兩種「找不到」的原因會分開報：根本不是 vault，跟是 vault 但沒裝 plugin。

用法：
    python3 render-drawio.py <file.drawio> [<file.drawio> ...] [-o OUTDIR] [--viewer PATH] [--serve [--port N]]

輸出是一個資料夾：index.html（每個檔案的每一頁各一張圖）加上一份 viewer 的副本。
不給 -o 時放在系統暫存目錄，不會落進 repo。加 --serve 會在 127.0.0.1 起一個
HTTP server 並印出網址，程式會一直跑到被中止，所以要放背景執行。
"""
from __future__ import annotations

import argparse
import base64
import functools
import html
import http.server
import json
import os
import shutil
import sys
import tempfile
import urllib.parse
import xml.etree.ElementTree as ET
import zlib

VIEWER_RELPATH = os.path.join(
    ".obsidian", "plugins", "drawio-editor", "webapp", "js", "viewer-static.min.js"
)
VIEWER_NAME = "viewer-static.min.js"

PAGE = """<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>drawio preview</title>
<style>body{{margin:0;background:#fff;font-family:sans-serif;}}
h3{{margin:16px 8px 4px;font-size:14px;color:#444;}}
.mxgraph{{border:1px solid #ddd;margin:0 8px;}}</style>
</head><body>
{sections}
<script src="{viewer}"></script>
</body></html>
"""


def find_viewer(start_dir: str) -> tuple[str | None, bool]:
    """從 start_dir 往上找最近的 .obsidian 目錄，回傳 (viewer 路徑或 None, 有沒有找到 vault)。

    只認 .obsidian/plugins/drawio-editor 這個相對路徑——這是 Obsidian plugin
    的安裝結構，不是隨便猜的常見路徑清單。找到 .obsidian 就代表這裡確實是個
    vault；vault 裡沒有這顆 plugin，跟這裡根本不是 vault，是兩種不同的情況，
    呼叫端要分開處理。
    """
    cur = os.path.abspath(start_dir)
    while True:
        if os.path.isdir(os.path.join(cur, ".obsidian")):
            candidate = os.path.join(cur, VIEWER_RELPATH)
            return (candidate if os.path.exists(candidate) else None), True
        parent = os.path.dirname(cur)
        if parent == cur:
            return None, False
        cur = parent


def page_models(path: str) -> list[tuple[str, str]]:
    """回傳檔案裡每一頁的 (頁名, mxGraphModel XML)。

    drawio 桌面版與網頁版預設把頁面內容壓縮成 base64(raw deflate(URL-encoded XML))，
    直接放在 <diagram> 的文字裡；沒壓縮時則是一個 <mxGraphModel> 子元素。兩種都認。
    """
    diagrams = list(ET.parse(path).getroot().iter("diagram"))
    if not diagrams:
        raise SystemExit(f"{path}: 找不到 <diagram>")
    pages = []
    for i, d in enumerate(diagrams):
        name = d.get("name") or f"page {i + 1}"
        model = d.find("mxGraphModel")
        if model is not None:
            pages.append((name, ET.tostring(model, encoding="unicode")))
            continue
        text = (d.text or "").strip()
        if not text:
            raise SystemExit(f"{path}: 第 {i + 1} 頁是空的")
        raw = zlib.decompress(base64.b64decode(text), -15)
        pages.append((name, urllib.parse.unquote(raw.decode("utf-8"))))
    return pages


def section(title: str, model_xml: str) -> str:
    payload = json.dumps({"xml": model_xml, "zoom": 1, "highlight": "#0000ff",
                          "nav": False, "toolbar": None})
    # payload 放在 HTML 屬性裡，瀏覽器解析屬性時會把 &lt; 之類的實體先解碼一次。
    # 只轉單引號的話，XML 裡已轉義的 &lt;br&gt; 會變回裸的 <br>，viewer 就解析失敗。
    return (f"<h3>{html.escape(title)}</h3>\n"
            f"<div class=\"mxgraph\" data-mxgraph=\"{html.escape(payload, quote=True)}\"></div>")


def resolve_viewer(first_src: str, override: str | None) -> str:
    if override:
        if not os.path.exists(override):
            raise SystemExit(f"--viewer 指定的檔案不存在：{override}")
        return override
    viewer, in_vault = find_viewer(os.path.dirname(os.path.abspath(first_src)))
    if viewer:
        return viewer
    if not in_vault:
        raise SystemExit(
            "這個檔案不在任何 Obsidian vault 裡（往上找不到 .obsidian）——"
            "這條 render 路徑完全不適用，別假設裝了 plugin"
        )
    raise SystemExit(
        "找到 vault，但沒裝 drawio-editor plugin（.obsidian/plugins/drawio-editor "
        "底下沒有 webapp/js/viewer-static.min.js）；用 --viewer <path> 手動指定"
        "其他地方的同一支檔案"
    )


def serve(outdir: str, port: int) -> None:
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=outdir)
    handler.log_message = lambda *a, **k: None
    with http.server.ThreadingHTTPServer(("127.0.0.1", port), handler) as httpd:
        print(f"http://127.0.0.1:{httpd.server_address[1]}/index.html", flush=True)
        httpd.serve_forever()


def main() -> None:
    ap = argparse.ArgumentParser(description="把 .drawio 渲染成可用瀏覽器預覽的 HTML")
    ap.add_argument("files", nargs="+", help=".drawio 檔案，可以多個")
    ap.add_argument("-o", "--out", help="輸出資料夾（預設：系統暫存目錄下新開一個）")
    ap.add_argument("--viewer", help="手動指定 viewer-static.min.js 的路徑")
    ap.add_argument("--serve", action="store_true", help="在 127.0.0.1 起 HTTP server 並印出網址")
    ap.add_argument("--port", type=int, default=0, help="--serve 用的 port（預設 0：自動挑空的）")
    args = ap.parse_args()

    stray = [f for f in args.files if f.endswith(".html")]
    if stray:
        raise SystemExit(f"{stray[0]}：輸出位置改用 -o <資料夾> 指定，不再接受 .html 檔名")

    viewer = resolve_viewer(args.files[0], args.viewer)
    outdir = os.path.abspath(args.out) if args.out else tempfile.mkdtemp(prefix="drawio-preview-")
    os.makedirs(outdir, exist_ok=True)
    # viewer 跟頁面放同一個資料夾、用相對路徑引用：playwright 擋 file:// 網址，
    # 而從 http:// 頁面也不能載入 file:// 的 script，兩者都只能靠同源的相對路徑解決。
    shutil.copyfile(viewer, os.path.join(outdir, VIEWER_NAME))

    sections = []
    for src in args.files:
        pages = page_models(src)
        for name, model in pages:
            title = os.path.basename(src) if len(pages) == 1 else f"{os.path.basename(src)} — {name}"
            sections.append(section(title, model))
    index = os.path.join(outdir, "index.html")
    with open(index, "w", encoding="utf-8") as fh:
        fh.write(PAGE.format(sections="\n".join(sections), viewer=VIEWER_NAME))
    print(index, flush=True)

    if args.serve:
        serve(outdir, args.port)


if __name__ == "__main__":
    main()
