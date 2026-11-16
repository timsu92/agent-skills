#!/usr/bin/env python3
"""偵測 .drawio 裡會互相蓋住的標籤。

drawio MCP 沒有輸出圖片的工具，本機也沒有 drawio CLI，所以「畫完看一眼」這件事
做不到。這支腳本改成算的：把每個標籤的外框估出來，兩兩比對。

量的方式：
- 寬度用真實字型度量（PIL ＋ DejaVu Sans／Droid Sans Fallback），不是 em 估計
- 行高用 mxGraph 的 1.2 加一點餘裕
- 邊的標籤預設置中於邊的中點；verticalAlign=bottom 代表標籤底緣貼著線

順便檢查字級：有文字的元素字級小於 MIN_FONT_SIZE 就報出來。沒寫 fontSize 的
元素吃 drawio 預設的 12，一樣算太小。

用法：
    python3 check-drawio-overlap.py <file.drawio> [...]

回傳碼 1 代表有重疊或字級太小。
"""
from __future__ import annotations

import re
import sys
import unicodedata
import xml.etree.ElementTree as ET
from dataclasses import dataclass

# mxGraph 的 mxConstants.LINE_HEIGHT 是 1.2，留一點餘裕
LINE_HEIGHT = 1.25
# 縮放到 wiki 頁寬時，小於這個字級就讀不清楚
MIN_FONT_SIZE = 15
# 沒有字型可用時的退路：全形 1.0 em、其餘 0.55 em
FULLWIDTH = 1.0
HALFWIDTH = 0.55

# 用真實字型度量，而不是 em 估計。drawio 預設字型是 Helvetica，瀏覽器解析成
# 系統 sans；DejaVu Sans 的字身略寬，估出來偏保守（寧可多報）。CJK 走 Droid
# Sans Fallback，那是真正的全形度量。
_LATIN = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
_CJK = "/usr/share/fonts/truetype/droid/DroidSansFallbackFull.ttf"
_font_cache: dict[tuple[str, int], object] = {}


def _font(path: str, size: int):
    key = (path, size)
    if key not in _font_cache:
        from PIL import ImageFont
        _font_cache[key] = ImageFont.truetype(path, size)
    return _font_cache[key]


def _measured_width(line: str, font_size: float) -> float | None:
    """用字型度量算一行的寬度；缺 PIL 或缺字型時回 None。"""
    import os
    if not (os.path.exists(_LATIN) and os.path.exists(_CJK)):
        return None
    try:
        size = max(1, int(round(font_size)))
        latin, cjk = _font(_LATIN, size), _font(_CJK, size)
    except Exception:
        return None
    total = 0.0
    run, run_cjk = "", None
    for ch in line:
        is_cjk = unicodedata.east_asian_width(ch) in ("W", "F")
        if run_cjk is None or is_cjk == run_cjk:
            run, run_cjk = run + ch, is_cjk
        else:
            total += (cjk if run_cjk else latin).getlength(run)
            run, run_cjk = ch, is_cjk
    if run:
        total += (cjk if run_cjk else latin).getlength(run)
    # 字級是四捨五入過的，補一點比例誤差
    return total * (font_size / max(1, round(font_size)))


def parse_style(style: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for part in (style or "").split(";"):
        if not part:
            continue
        k, _, v = part.partition("=")
        out[k.strip()] = v.strip()
    return out


def visible_lines(value: str) -> list[str]:
    """把 HTML 標籤拆掉，<br> 當換行。"""
    if not value:
        return []
    text = re.sub(r"<br\s*/?>", "\n", value, flags=re.I)
    text = re.sub(r"<[^>]+>", "", text)
    text = (text.replace("&lt;", "<").replace("&gt;", ">")
                .replace("&amp;", "&").replace("&nbsp;", " "))
    return [ln for ln in text.split("\n") if ln.strip()]


def text_extent(value: str, font_size: float) -> tuple[float, float]:
    lines = visible_lines(value)
    if not lines:
        return 0.0, 0.0
    widest = 0.0
    for line in lines:
        measured = _measured_width(line, font_size)
        if measured is None:
            measured = font_size * sum(
                FULLWIDTH if unicodedata.east_asian_width(ch) in ("W", "F") else HALFWIDTH
                for ch in line)
        widest = max(widest, measured)
    return widest, len(lines) * font_size * LINE_HEIGHT


@dataclass
class Box:
    cid: str
    x0: float
    y0: float
    x1: float
    y1: float
    label: str

    def overlaps(self, other: "Box") -> bool:
        return not (self.x1 <= other.x0 or other.x1 <= self.x0
                    or self.y1 <= other.y0 or other.y1 <= self.y0)

    def area(self) -> float:
        return (self.x1 - self.x0) * (self.y1 - self.y0)


def label_boxes(root: ET.Element) -> list[Box]:
    boxes: list[Box] = []
    for cell in root.iter("mxCell"):
        value = cell.get("value") or ""
        if not visible_lines(value):
            continue  # 沒有文字的形狀（底色帶、生命線）不參與
        style = parse_style(cell.get("style", ""))
        font_size = float(style.get("fontSize", 12))
        geom = cell.find("mxGeometry")
        if geom is None:
            continue
        tw, th = text_extent(value, font_size)

        if cell.get("edge") == "1":
            src = geom.find("./mxPoint[@as='sourcePoint']")
            tgt = geom.find("./mxPoint[@as='targetPoint']")
            if src is None or tgt is None:
                continue
            sx, sy = float(src.get("x", 0)), float(src.get("y", 0))
            tx, ty = float(tgt.get("x", 0)), float(tgt.get("y", 0))
            cx, cy = (sx + tx) / 2, (sy + ty) / 2
            align = style.get("align", "center")
            if align == "left":
                x0 = cx + float(style.get("spacingLeft", 0))
            elif align == "right":
                x0 = cx - tw - float(style.get("spacingRight", 0))
            else:
                x0 = cx - tw / 2
            valign = style.get("verticalAlign", "middle")
            if valign == "bottom":
                y0 = cy - th          # 標籤坐在線上方
            elif valign == "top":
                y0 = cy
            else:
                y0 = cy - th / 2
            boxes.append(Box(cell.get("id", "?"), x0, y0, x0 + tw, y0 + th, value))
        else:
            x = float(geom.get("x", 0))
            y = float(geom.get("y", 0))
            w = float(geom.get("width", 0))
            h = float(geom.get("height", 0))
            # 容器（有子元素的框）只算它自己的標題列，不算整個框
            is_container = style.get("verticalAlign") == "top"
            if is_container:
                boxes.append(Box(cell.get("id", "?"), x, y, x + tw + 12, y + th + 4, value))
            else:
                # 文字可能撐出宣告的寬度；取兩者的聯集
                boxes.append(Box(cell.get("id", "?"), x, y,
                                 x + max(w, tw), y + max(h, th), value))
    return boxes


def small_fonts(root: ET.Element) -> list[tuple[str, float, str]]:
    """有文字、但字級（style 的 fontSize 或值裡的 inline font-size）小於下限的元素。"""
    out: list[tuple[str, float, str]] = []
    for cell in root.iter("mxCell"):
        value = cell.get("value") or ""
        if not visible_lines(value):
            continue
        sizes = [float(parse_style(cell.get("style", "")).get("fontSize", 12))]
        sizes += [float(m) for m in re.findall(r"font-size:\s*([\d.]+)px", value)]
        if min(sizes) < MIN_FONT_SIZE:
            out.append((cell.get("id", "?"), min(sizes), value))
    return out


def check(path: str) -> int:
    tree = ET.parse(path)
    problems = 0
    for diagram in tree.getroot().iter("diagram"):
        model = diagram.find("mxGraphModel")
        if model is None:
            continue
        boxes = label_boxes(model)
        for i, a in enumerate(boxes):
            for b in boxes[i + 1:]:
                if not a.overlaps(b):
                    continue
                ox = min(a.x1, b.x1) - max(a.x0, b.x0)
                oy = min(a.y1, b.y1) - max(a.y0, b.y0)
                if ox * oy < 0.04 * min(a.area(), b.area()):
                    continue  # 擦邊，估算誤差內
                problems += 1
                print(f"  OVERLAP {a.cid} × {b.cid}  ({ox:.0f}×{oy:.0f} px)")
                print(f"     {a.cid}: {visible_lines(a.label)[0][:58]}")
                print(f"     {b.cid}: {visible_lines(b.label)[0][:58]}")
        for cid, size, label in small_fonts(model):
            problems += 1
            print(f"  SMALL FONT {cid}  ({size:g} < {MIN_FONT_SIZE})")
            print(f"     {cid}: {visible_lines(label)[0][:58]}")
    print(f"{path}: {problems} problem(s)")
    return problems


if __name__ == "__main__":
    total = sum(check(p) for p in sys.argv[1:])
    sys.exit(1 if total else 0)
