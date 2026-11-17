#!/usr/bin/env python3
"""偵測 .drawio 裡會互相蓋住的標籤。

drawio MCP 沒有輸出圖片的工具，本機也沒有 drawio CLI，所以「畫完看一眼」這件事
做不到。這支腳本改成算的：把每個標籤的外框估出來，兩兩比對。

量的方式：
- 寬度用真實字型度量（Pillow ＋ DejaVu Sans／Droid Sans Fallback），不是 em 估計。
  缺字型時直接停下並給安裝指令，因為 em 估計會少算英文寬度而漏報重疊；
  缺 Pillow 時改用 uv 帶上 Pillow 重跑
- 行高用 mxGraph 的 1.2 加一點餘裕
- 邊的標籤預設置中於邊的中點；verticalAlign=bottom 代表標籤底緣貼著線

順便檢查字級：有文字的元素字級小於 MIN_FONT_SIZE 就報出來。沒寫 fontSize 的
元素吃 drawio 預設的 12，一樣算太小。

用法：
    python3 check-drawio-overlap.py <file.drawio> [...]

回傳碼 1 代表有重疊或字級太小，3 代表缺字型或 Pillow，什麼都沒檢查。
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import unicodedata
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path
from typing import Any

# 由 main() 綁定；import 不到時 main() 會改用 uv 重跑這支腳本。
ImageFont: Any = None

# mxGraph 的 mxConstants.LINE_HEIGHT 是 1.2，留一點餘裕
LINE_HEIGHT = 1.25
# 縮放到 wiki 頁寬時，小於這個字級就讀不清楚
MIN_FONT_SIZE = 15
# 用真實字型度量，而不是 em 估計。drawio 預設字型是 Helvetica，瀏覽器解析成
# 系統 sans；DejaVu Sans 的字身略寬，估出來偏保守（寧可多報）。CJK 走 Droid
# Sans Fallback，那是真正的全形度量。依序是 Debian/Ubuntu 與 Alpine 的位置。
LATIN_FONTS = ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
               "/usr/share/fonts/dejavu/DejaVuSans.ttf")
CJK_FONTS = ("/usr/share/fonts/truetype/droid/DroidSansFallbackFull.ttf",
             "/usr/share/fonts/droid-nonlatin/DroidSansFallbackFull.ttf")
OS_RELEASE = ("/etc/os-release", "/usr/lib/os-release")
# os-release 的 ID 與 ID_LIKE → 用哪一行裝字型。Alpine 預設沒有 sudo，
# 所以指令不帶 sudo，由訊息說要以 root 執行。
DISTRO_FAMILY = {"debian": "debian", "ubuntu": "debian", "alpine": "alpine"}
INSTALL_FONTS = {
    "debian": "apt install fonts-dejavu-core fonts-droid-fallback",
    "alpine": "apk add font-dejavu font-droid-nonlatin",
}
# 套件已經裝了、字型檔卻讀不出來時，install 不會重裝，要用這些。
REINSTALL_FONTS = {
    "debian": "apt install --reinstall fonts-dejavu-core fonts-droid-fallback",
    "alpine": "apk fix font-dejavu font-droid-nonlatin",
}

# 在 uv 底下重跑時設定，重跑後還是缺 Pillow 就停下，不會無限重跑。
RERUN_ENV = "CHECK_DRAWIO_RERUN_WITH_PILLOW"

# 缺字型或 Pillow 時的回傳碼。1 是有重疊或字級太小，兩者不會混淆。
EXIT_MISSING_DEPS = 3
# main() 找到字型之後才填上。
_LATIN = _CJK = ""
_font_cache: dict[tuple[str, int], object] = {}


def _font(path: str, size: int):
    key = (path, size)
    if key not in _font_cache:
        _font_cache[key] = ImageFont.truetype(path, size)
    return _font_cache[key]


def _measured_width(line: str, font_size: float) -> float:
    """用字型度量算一行的寬度。"""
    size = max(1, int(round(font_size)))
    latin, cjk = _font(_LATIN, size), _font(_CJK, size)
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
        widest = max(widest, _measured_width(line, font_size))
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


def find_font(paths: tuple[str, ...]) -> str | None:
    return next((p for p in paths if os.path.exists(p)), None)


def distro_family() -> str | None:
    """`debian` 或 `alpine`（INSTALL_FONTS 的 key），認不出來時回 None。"""
    for path in OS_RELEASE:
        try:
            with open(path, encoding="utf-8") as f:
                lines = f.read().splitlines()
            break
        except OSError:
            continue
    else:
        return None
    fields = dict(line.split("=", 1) for line in lines if "=" in line)
    ids = " ".join(fields.get(k, "").strip("\"'") for k in ("ID", "ID_LIKE")).split()
    return next((DISTRO_FAMILY[i] for i in ids if i in DISTRO_FAMILY), None)


def install_fonts_hint(commands: dict[str, str] = INSTALL_FONTS) -> str:
    command = commands.get(distro_family() or "")
    if command:
        return f"Ask the user to run this as root:\n  {command}"
    return ("Ask the user to install DejaVu Sans and Droid Sans Fallback, and to say\n"
            f"where they are: this script looks in {', '.join(LATIN_FONTS + CJK_FONTS)}.")


def missing_fonts_message(missing: list[str]) -> str:
    return f"""\
error: the overlap check measures labels with DejaVu Sans and Droid Sans
Fallback (missing: {", ".join(missing)}). Without them the widths would be
guesses that miss overlaps, so nothing was checked.
{install_fonts_hint()}
Then run this again."""


def unreadable_font_message(path: str, err: OSError) -> str:
    return f"""\
error: Pillow cannot read the font {path} ({err}), so nothing was checked.
{install_fonts_hint(REINSTALL_FONTS)}
Then run this again."""


# The uv fallback below has twins in this plugin's writing-obsidian-markdown/pdf-rect.py
# and in problem-router's linting-a-manual/check-links.py: the plugins are
# installed separately, so a fix to one belongs in the others too.
def uv_run_with_pillow(uv: str) -> list[str]:
    """The uv command that runs Python with Pillow available.

    Pillow lands in uv's cache, not in the calling repo: --no-project keeps uv
    from creating a .venv or uv.lock there, and --python keeps the interpreter
    this script was started with, whatever a .python-version file says.

    The floor matters because uv counts a Pillow already installed for that
    interpreter as meeting a bare `pillow`, and releases before 8.0 have no
    FreeTypeFont.getlength.
    """
    return [uv, "run", "-q", "--no-project", "--python", sys.executable,
            "--with", "pillow>=8.0"]


# main() 在自己的 Python 上 exec 這段，uv 也拿它試 import，兩邊判斷同一件事。
PILLOW_PROBE = """\
from PIL import ImageFont, features
ImageFont.FreeTypeFont.getlength  # Pillow 8.0 才有
if not features.check("freetype2"):
    raise ImportError("Pillow was built without FreeType")
"""


def rerun_with_pillow(argv: list[str]) -> str:
    """Replace this process with the same command under uv, with Pillow.

    Returns only when that is impossible, with the reason. uv is tried first
    on a bare import, because when uv cannot fetch Pillow (offline, say) it
    fails before running the script, with its own exit code.
    """
    if os.environ.get(RERUN_ENV):
        return "it is still missing after rerunning under uv"
    uv = shutil.which("uv")
    if uv is None:
        return "uv, which would fetch it, is not on PATH"
    run = uv_run_with_pillow(uv)
    probe = subprocess.run(run + ["python", "-c", PILLOW_PROBE],
                           capture_output=True, text=True)
    if probe.returncode != 0:
        lines = probe.stderr.strip().rstrip(".").splitlines()
        return "uv could not provide it:\n" + "\n".join("  " + l if l.strip() else "" for l in lines)
    os.environ[RERUN_ENV] = "1"
    os.execv(uv, run + ["python", str(Path(__file__).resolve()), *argv])


def missing_pillow_message(why: str) -> str:
    return f"""\
error: Pillow 8.0 or later, built with FreeType, is needed to measure the
labels, and {why}.
Ask the user how to get Pillow: install uv, let uv reach the network, or
install Pillow for {sys.executable}. Then run this again."""


def main(argv: list[str] | None = None) -> int:
    global _LATIN, _CJK
    argv = sys.argv[1:] if argv is None else argv
    latin, cjk = find_font(LATIN_FONTS), find_font(CJK_FONTS)
    missing = [name for name, path in (("DejaVu Sans", latin), ("Droid Sans Fallback", cjk))
               if path is None]
    if latin is None or cjk is None:
        print(missing_fonts_message(missing), file=sys.stderr)
        return EXIT_MISSING_DEPS
    _LATIN, _CJK = latin, cjk
    try:
        exec(PILLOW_PROBE, globals())  # 綁定 ImageFont
    except (ImportError, AttributeError):
        print(missing_pillow_message(rerun_with_pillow(argv)), file=sys.stderr)
        return EXIT_MISSING_DEPS
    for path in (latin, cjk):
        try:
            ImageFont.truetype(path, MIN_FONT_SIZE)
        except OSError as err:
            print(unreadable_font_message(path, err), file=sys.stderr)
            return EXIT_MISSING_DEPS
    total = sum(check(p) for p in argv)
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main())
