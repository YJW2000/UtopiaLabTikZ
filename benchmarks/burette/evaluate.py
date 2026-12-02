"""Re-render the source SVG through Chromium and the transcription through XeLaTeX."""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

import pymupdf

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "tools"))
from compare import compare
from render_reference import raster_page, render_drawing


def render_svg(browser, output):
    image = base64.b64encode((HERE / "reference.svg").read_bytes()).decode("ascii")
    # 300 pt resolves to exactly 400 CSS pixels and an integer printer grid.
    html = ("<style>@page{size:300pt 2040pt;margin:0}body{margin:0}img{display:block;width:300pt;height:2040pt}</style>"
            f'<img src="data:image/svg+xml;base64,{image}">')
    with TemporaryDirectory(prefix="utopia-svg-") as tmp:
        tmp = Path(tmp)
        source = tmp / "reference.html"
        source.write_text(html, encoding="utf-8")
        pdf = tmp / "reference.pdf"
        subprocess.run([browser, "--headless", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
                        "--disable-background-networking", "--no-pdf-header-footer", f"--user-data-dir={tmp/'profile'}",
                        f"--print-to-pdf={pdf}", source.as_uri()], capture_output=True, check=True, timeout=35)
        with pymupdf.open(pdf) as document:
            raster_page(document[0], 100, 680, output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--browser", default=shutil.which("chromium") or shutil.which("google-chrome")
                        or os.path.expandvars(r"%ProgramFiles%\Google\Chrome\Application\chrome.exe"))
    parser.add_argument("--output", type=Path, default=HERE / "measurements")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    reference, drawing = args.output / "original.png", args.output / "rendered.png"
    render_svg(args.browser, reference)
    render_drawing(HERE / "drawing.tex", 100, 680, drawing)
    spec = json.loads((HERE / "review.json").read_text(encoding="utf-8"))
    if hashlib.sha256(reference.read_bytes()).hexdigest() != spec["reference_sha256"]:
        raise ValueError("原始 SVG 的渲染指纹与基准不同，请检查光栅化环境或来源文件。")
    checkfile = args.output / "comparison.json"
    checkfile.write_text(json.dumps(spec, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(compare(reference, drawing, checkfile, args.output))
