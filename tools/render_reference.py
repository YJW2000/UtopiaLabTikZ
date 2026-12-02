"""Render a native TikZ file and compare it on a reference figure's pixel grid."""
import argparse
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import pymupdf
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]


def render_drawing(source, width, height, output):
    source = Path(source).resolve()
    env = os.environ.copy()
    env["TEXINPUTS"] = os.pathsep.join([str(source.parent), str(ROOT / "tex"), env.get("TEXINPUTS", "")])
    with TemporaryDirectory(prefix="utopialab-render-") as tmp:
        tmp = Path(tmp)
        (tmp / "sample.tex").write_bytes(source.read_bytes())
        proc = subprocess.run(["xelatex", "-no-shell-escape", "-interaction=nonstopmode",
                               "-halt-on-error", "-file-line-error", "sample.tex"], cwd=tmp,
                              capture_output=True, env=env, timeout=90)
        if proc.returncode:
            raise ValueError(proc.stdout.decode("utf-8", "replace")[-2400:])
        with pymupdf.open(tmp / "sample.pdf") as pdf:
            if len(pdf) != 1:
                raise ValueError("验收图必须单独形成一页。")
            raster_page(pdf[0], width, height, output)


def raster_page(page, width, height, output):
    scale = width / page.rect.width
    if abs(page.rect.height * scale - height) > 1:
        raise ValueError(f"页面宽高比与原图不符：{page.rect.width:g} × {page.rect.height:g}")
    pix = page.get_pixmap(matrix=pymupdf.Matrix(scale, scale), alpha=False, colorspace=pymupdf.csRGB)
    canvas = Image.new("RGB", (width, height), "white")
    canvas.paste(Image.frombytes("RGB", (pix.width, pix.height), pix.samples), (0, 0))
    canvas.save(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("reference", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    with Image.open(args.reference) as ref:
        render_drawing(args.source, *ref.size, args.output)
