"""Recover editable Bézier paths from a vector PDF figure on its native page grid.

The rectangle is in unrotated PDF page points (left, top, right, bottom).
Text or bitmap content requires its own editable transcription and is reported.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import pymupdf


def label_paths(page, bounds):
    import xml.etree.ElementTree as ET
    from fontTools.pens.basePen import BasePen
    from fontTools.pens.transformPen import TransformPen
    from fontTools.svgLib.path import parse_path

    root = ET.fromstring(page.get_svg_image(text_as_path=True))
    objects = {node.get("id"): node for node in root.iter() if node.get("id")}
    output = []
    class LabelPen(BasePen):
        def __init__(self):
            super().__init__(None)
            self.path = []
        def point(self, p):
            return f"({p[0]-bounds.x0:.5f},{p[1]-bounds.y0:.5f})"
        def _moveTo(self,p): self.path.append(self.point(p))
        def _lineTo(self,p): self.path.append("--" + self.point(p))
        def _curveToOne(self,p,q,r):
            self.path.append("..controls " + self.point(p) + " and " + self.point(q) + ".." + self.point(r))
        def _closePath(self): self.path.append("--cycle")
        def _endPath(self): pass
    for use in root.iter("{http://www.w3.org/2000/svg}use"):
        mv = re.fullmatch(r"matrix\(([^)]+)\)",use.get("transform", ""))
        if not mv or not use.get("data-text"):
            continue
        nums = tuple(float(x) for x in re.split(r"[, ]+",mv[1]))
        if not bounds.contains(pymupdf.Point(nums[4], nums[5])):
            continue
        glyph = objects[use.get("{http://www.w3.org/1999/xlink}href")[1:]]
        pen = LabelPen()
        parse_path(glyph.get("d"), TransformPen(pen, nums))
        ink = use.get("fill", "#000000").lstrip("#")
        if len(ink) == 3:
            ink = "".join(c*2 for c in ink)
        if len(ink) != 6:
            raise ValueError("文字颜色需要独立核对。")
        if pen.path:
            output.extend(["% Editable glyph outline: " + use.get("data-text").replace("\n"," "),
                           r"\definecolor{glyphink}{HTML}{" + ink + "}",
                           r"\fill[glyphink] " + " ".join(pen.path) + ";"])
    return output


def transcribe(pdf_path, number, box, output, scale=2, outline_labels=False):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    bounds = pymupdf.Rect(box)
    if bounds.is_empty or not all(float(v * scale).is_integer() for v in bounds):
        raise ValueError("裁框须在目标像素网格上。")
    with pymupdf.open(pdf_path) as doc:
        page = doc[number - 1]
        if page.rotation or not page.rect.contains(bounds):
            raise ValueError("请先规范化旋转并使用页内裁框。")
        page.get_pixmap(matrix=pymupdf.Matrix(scale, scale), clip=bounds,
                        alpha=False, colorspace=pymupdf.csRGB).save(output / "original.png")
        unsupported = {"fill-image","fill-shade","stroke-text"}
        if not outline_labels:
            unsupported.add("fill-text")
        extra = [t for t,b in page.get_bboxlog() if t in unsupported
                 and pymupdf.Rect(b).intersects(bounds)]
        if "fill-image" in extra:
            # Some word processors emit fully transparent fallback bitmaps underneath text.
            infos = [info for info in page.get_image_info(xrefs=True) if pymupdf.Rect(info["bbox"]).intersects(bounds)]
            masks = {row[0]:row[1] for row in page.get_images()}
            if infos and all(masks.get(info["xref"]) and not any(pymupdf.Pixmap(doc, masks[info["xref"]]).samples)
                             for info in infos):
                extra = [kind for kind in extra if kind != "fill-image"]
            elif infos and all(info["xref"] for info in infos):
                # A page-sized transparent background may have ink outside the crop.
                # Prove invisibility in this rectangle on the requested output grid.
                with pymupdf.open(pdf_path) as scratch:
                    check = scratch[number - 1]
                    options = dict(matrix=pymupdf.Matrix(scale, scale), clip=bounds,
                                   alpha=False, colorspace=pymupdf.csRGB)
                    before = check.get_pixmap(**options).samples
                    for xref in {info["xref"] for info in infos}:
                        check.delete_image(xref)
                    if check.get_pixmap(**options).samples == before:
                        extra = [kind for kind in extra if kind != "fill-image"]
        if extra:
            raise ValueError("图含需要单独转录的文字、渐变或位图：" + ", ".join(sorted(set(extra))))
        labels = label_paths(page, bounds) if outline_labels else []
        shapes = [s for s in page.get_drawings() if not (s["rect"].x1 < bounds.x0 or s["rect"].x0 > bounds.x1
                                                          or s["rect"].y1 < bounds.y0 or s["rect"].y0 > bounds.y1)]
    if not shapes:
        raise ValueError("该裁框没有原生矢量路径。")
    def fmt(n):
        return f"{n:.5f}".rstrip("0").rstrip(".") or "0"
    def point(p):
        return "(" + fmt(p.x - bounds.x0) + "," + fmt(p.y - bounds.y0) + ")"
    lines = [r"\documentclass[border=0pt]{standalone}", r"\usepackage{tikz}", r"\begin{document}",
             r"\begin{tikzpicture}[x=1bp,y=-1bp,line join=miter,line cap=butt]",
             f"\\path[use as bounding box] (0,0) rectangle ({fmt(bounds.width)},{fmt(bounds.height)});",
             f"\\clip (0,0) rectangle ({fmt(bounds.width)},{fmt(bounds.height)});"]
    for i, shape in enumerate(shapes, 1):
        options = []
        for key, tikz in (("fill","fill"), ("color","draw")):
            rgb = shape.get(key)
            if rgb is not None:
                col = f"ink{tikz}{i}"
                lines.append(r"\definecolor{" + col + "}{rgb}{" + ",".join(fmt(n) for n in rgb) + "}")
                options.append(tikz + "=" + col)
        for key, name in (("fill_opacity","fill opacity"),("stroke_opacity","draw opacity")):
            opacity = shape.get(key)
            if opacity is not None and opacity != 1:
                options.append(name + "=" + fmt(opacity))
        if shape.get("even_odd"):
            options.append("even odd rule")
        if shape.get("width") is not None:
            options.append("line width=" + fmt(shape["width"]) + "bp")
        if shape.get("lineCap"):
            options.append("line cap=" + ["butt","round","rect"][max(shape["lineCap"])])
        if shape.get("lineJoin") is not None:
            options.append("line join=" + ["miter","round","bevel"][int(shape["lineJoin"])])
        dash = re.fullmatch(r"\[\s*([0-9. \-]*)\s*\]\s*([0-9.\-]+)", shape.get("dashes") or "")
        if dash and dash[1].strip():
            values = dash[1].split()
            if len(values) % 2:
                values += values[:]
            options.append("dash pattern=" + " ".join(("on " if j%2==0 else "off ") + v+"bp"
                                                      for j,v in enumerate(values)))
            options.append("dash phase="+dash[2]+"bp")
        path, cursor = [], None
        for segment in shape["items"]:
            kind, *args = segment
            if kind in ("l", "c"):
                if cursor != args[0]:
                    path.append(point(args[0]))
                if kind == "l":
                    path.append("--" + point(args[1]))
                else:
                    path.append("..controls " + point(args[1]) + " and " + point(args[2]) + ".." + point(args[3]))
                cursor = args[-1]
            elif kind == "re":
                rect = args[0]
                corners = (rect.tl, rect.tr, rect.br, rect.bl) if args[1] < 0 else (rect.bl, rect.br, rect.tr, rect.tl)
                path.append("--".join(point(p) for p in corners) + "--cycle")
                cursor = None
            elif kind == "qu":
                quad = args[0]
                path.append("--".join(point(p) for p in (quad.ul,quad.ur,quad.lr,quad.ll)) + "--cycle")
                cursor = None
            else:
                raise ValueError(f"未知矢量图元 {kind}")
        if shape.get("closePath") and cursor is not None:
            path.append("--cycle")
        lines.extend([f"% Editable PDF path {i}", r"\path[" + ",".join(options) + "] " + "\n  ".join(path) + ";"])
    lines += labels + [r"\end{tikzpicture}", r"\end{document}"]
    (output/"drawing.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")
    metadata = dict(pdf_sha256=hashlib.sha256(Path(pdf_path).read_bytes()).hexdigest(), page=number,
                    box=list(box), dpi=72*scale, native_paths=len(shapes))
    (output/"source.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2)+"\n",encoding="utf-8")
    return metadata


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path)
    parser.add_argument("page", type=int)
    parser.add_argument("bbox", nargs=4, type=float)
    parser.add_argument("output", type=Path)
    parser.add_argument("--scale", type=int, default=2)
    parser.add_argument("--outline-labels", action="store_true", help="preserve each original PDF glyph as a labelled editable shape")
    args = parser.parse_args()
    print(transcribe(args.pdf, args.page, args.bbox, args.output, args.scale, args.outline_labels))
