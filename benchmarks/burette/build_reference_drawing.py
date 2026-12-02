"""Transcribe the public-domain Mysid burette to editable TikZ geometry."""
from pathlib import Path
import re
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent


def number(value):
    return f"{float(value):.5f}".rstrip("0").rstrip(".") or "0"


def point(x, y):
    return f"({number(x)},{number(y)})"


def curve(data):
    tokens = iter(re.findall(r"[A-Za-z]|[-+]?(?:\d+(?:\.\d+)?|\.\d+)(?:[Ee][-+]?\d+)?", data))
    result = []
    for command in tokens:
        if command == "M":
            result.append(point(next(tokens), next(tokens)))
        elif command == "L":
            result.append("--" + point(next(tokens), next(tokens)))
        elif command == "C":
            a, b, c = (point(next(tokens), next(tokens)) for _ in range(3))
            result.append(f"..controls {a} and {b}..{c}")
        elif command.upper() == "Z":
            result.append("--cycle")
        else:
            raise ValueError(f"Unrecognised original geometry {command}")
    return " ".join(result)


def rectangle(el):
    x, y, w, h = (float(el.get(k)) for k in ("x", "y", "width", "height"))
    rx, ry = min(float(el.get("rx", 0)), w / 2), min(float(el.get("ry", 0)), h / 2)
    if not rx or not ry:
        return point(x, y) + " rectangle " + point(x + w, y + h)
    return (point(x + rx, y) + "--" + point(x + w - rx, y)
            + f" arc[start angle=-90,end angle=0,x radius={number(rx)},y radius={number(ry)}]--"
            + point(x+w, y+h-ry) + f" arc[start angle=0,end angle=90,x radius={number(rx)},y radius={number(ry)}]--"
            + point(x+rx, y+h) + f" arc[start angle=90,end angle=180,x radius={number(rx)},y radius={number(ry)}]--"
            + point(x,y+ry) + f" arc[start angle=180,end angle=270,x radius={number(rx)},y radius={number(ry)}]--cycle")


def make():
    svg = ET.parse(ROOT / "reference.svg").getroot()
    elements = list(svg[-1])
    start = [r"\documentclass[border=0pt]{standalone}", r"\usepackage{tikz,fontspec}",
             (ROOT / "digits.tex").read_text(encoding="utf-8"),
             r"\newfontfamily\BuretteDigits{TeX Gyre Heros}", r"\begin{document}",
             r"\begin{tikzpicture}[x=1bp,y=-1bp,line join=miter,line cap=butt]",
             r"\path[use as bounding box] (0,0) rectangle (100,680);",
             r"\definecolor{leftglass}{RGB}{154,164,255}",
             r"\definecolor{midglass}{RGB}{206,255,251}",
             r"\definecolor{rightglass}{RGB}{160,158,255}",
             r"\definecolor{tapblue}{HTML}{cfd5ee}", r"\definecolor{stemgrey}{HTML}{efefef}"]
    lines = list(start)
    for i, el in enumerate(elements):
        tag = el.tag.split("}")[-1]
        style = dict(piece.split(":", 1) for piece in el.get("style").split(";"))
        if i == 0: lines.append("% Glass tube, followed by 51 individually editable scale graduations.")
        if i == 52: lines.append("% Number labels in millilitres, anchored at the original baselines.")
        if i == 58: lines.append("% Outlet tube, stopcock spindle, handle and seals.")
        if tag == "text":
            label = el[0]
            if label.text == "10":
                # The original has a distinct lower serif on its numeral one.
                for offset, digit in enumerate(label.text):
                    at = point(float(label.get("x")) + 4.995 * offset, label.get("y"))
                    lines.append(r"\pic at " + at + "{burette digit " + digit + "};")
            else:
                lines.append(r"\node[anchor=base west,inner sep=0pt,outer sep=0pt,font={\BuretteDigits\fontsize{9bp}{9bp}\selectfont}] at "
                             + point(label.get("x"), label.get("y")) + "{" + label.text + "};")
            continue
        path = curve(el.get("d")) if tag == "path" else rectangle(el)
        width = number(style["stroke-width"])
        if style["fill"].startswith("url("):
            x0, x1 = (24.159016,63.03495) if i == 0 else (35.482986,53.03476)
            lines.extend([r"\begin{scope}", r"\clip " + path + ";",
                          r"\shade[left color=leftglass,right color=rightglass,middle color=midglass] "
                          + point(x0,0) + " rectangle " + point(x1,680) + ";", r"\end{scope}"])
        fill = {"#cfd5ee": "tapblue", "#efefef": "stemgrey"}.get(style["fill"])
        opts = ["line width=" + width + "bp", "line cap=" + style["stroke-linecap"],
"line join=" + style.get("stroke-linejoin", "miter")]
        if fill:
            opts.extend(["fill=" + fill, "fill opacity=" + number(style["fill-opacity"])])
        if style.get("opacity", "1") != "1":
            lines.append(r"\begin{scope}[transparency group,opacity=" + number(style["opacity"]) + "]")
        lines.append(r"\draw[" + ",".join(opts) + "] " + path + ";")
        if style.get("opacity", "1") != "1":
            lines.append(r"\end{scope}")
    lines.extend([r"\end{tikzpicture}", r"\end{document}"])
    (ROOT / "drawing.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    make()
