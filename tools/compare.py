"""Compare a rendered instrument to its source on the original pixel grid."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageCms, ImageOps
from io import BytesIO


def rgb_image(path):
    with Image.open(path) as raw:
        raw.load()
        frame = ImageOps.exif_transpose(raw)
        rgba = frame.convert("RGBA")
        if frame.info.get("icc_profile"):
            source_profile = ImageCms.ImageCmsProfile(BytesIO(frame.info["icc_profile"]))
            converted = ImageCms.profileToProfile(frame.convert("RGB"), source_profile,
                                                   ImageCms.createProfile("sRGB"), outputMode="RGB")
            converted.putalpha(rgba.getchannel("A"))
            rgba = converted
        background = Image.new("RGB", frame.size, "white")
        background.paste(rgba, mask=rgba.getchannel("A"))
        return np.asarray(background)


def shifted_neighbors(values):
    """Union of nearest samples at Euclidean distance at most one pixel."""
    result = values.copy()
    result[:-1] |= values[1:]
    result[1:] |= values[:-1]
    result[:, :-1] |= values[:, 1:]
    result[:, 1:] |= values[:, :-1]
    return result


def edges(rgb):
    data = rgb.astype(np.int16)
    result = np.zeros(data.shape[:2], dtype=bool)
    result[:, 1:] |= np.max(np.abs(data[:, 1:] - data[:, :-1]), axis=2) >= 24
    result[1:, :] |= np.max(np.abs(data[1:] - data[:-1]), axis=2) >= 24
    return result


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def compare(reference, candidate, manifest_path, destination):
    manifest_path = Path(manifest_path)
    manifest = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    ref, actual = rgb_image(reference), rgb_image(candidate)
    if ref.shape != actual.shape:
        raise ValueError("两幅图必须使用相同原始尺寸；请按原图像素网格重新渲染。")
    height, width = ref.shape[:2]
    declared = manifest["reference_sha256"]
    if digest(reference) != declared:
        raise ValueError("原图指纹与验收记录不同。")
    if manifest.get("foreground_mask"):
        with Image.open(manifest_path.parent / manifest["foreground_mask"]) as im:
            if im.size != (width, height):
                raise ValueError("前景蒙版尺寸与原图不符。")
            foreground = np.asarray(im.convert("L")) > 0
    elif manifest["kind"] == "line":
        foreground = shifted_neighbors((ref.min(axis=2) < 247) | (actual.min(axis=2) < 247))
    elif manifest["kind"] == "photo":
        foreground = np.ones((height, width), dtype=bool)
    else:
        raise ValueError("kind 必须为 line 或 photo。")
    delta = np.max(np.abs(ref.astype(np.int16) - actual.astype(np.int16)), axis=2)
    ref_edges, actual_edges = edges(ref), edges(actual)
    displaced = ((ref_edges & ~shifted_neighbors(actual_edges))
                 | (actual_edges & ~shifted_neighbors(ref_edges)))

    def evaluate(name, area, critical=False):
        pixels = int(area.sum())
        if not pixels:
            raise ValueError(f"空白验收区域：{name}")
        within = int(np.count_nonzero(area & (delta <= 8)))
        unresolved_edges = int(np.count_nonzero(displaced & area))
        ok = within * 100 >= 95 * pixels and (not critical or unresolved_edges == 0)
        return dict(name=name, pixels=pixels, matching_pixels=within, fraction=within / pixels,
                    displaced_edge_pixels=unresolved_edges, passed=ok)

    regions = [evaluate("仪器前景", foreground)]
    for part in manifest["regions"]:
        x0, y0, x1, y1 = part["box"]
        if not (0 <= x0 < x1 <= width and 0 <= y0 < y1 <= height):
            raise ValueError("局部裁框必须位于原图内。")
        area = np.zeros((height, width), dtype=bool)
        area[y0:y1, x0:x1] = True
        regions.append(evaluate(part["name"], area & foreground, critical=True))
    semantic = manifest.get("semantic_checks", [])
    semantic_ok = bool(semantic and all(check.get("passed") is True and check.get("detail")
                                        for check in semantic))
    pixel_ok = len(regions) > 1 and all(item["passed"] for item in regions)
    candidate_sha = digest(candidate)
    # A visual reviewer signs off on exactly the candidate which was inspected.
    reviewed = manifest.get("reviewed_candidate_sha256") == candidate_sha
    verified = pixel_ok and semantic_ok and reviewed
    report = dict(status="verified" if verified else "unverified", pixel_pass=pixel_ok,
                  semantic_pass=semantic_ok and reviewed, reference_sha256=declared,
                  candidate_sha256=candidate_sha, dimensions=[width, height],
                  regions=regions, semantic_checks=semantic)
    for filename, data in (("original.png", ref), ("rendered.png", actual),
                           ("overlay.png", ((ref.astype(np.uint16) + actual) // 2).astype(np.uint8))):
        Image.fromarray(data).save(destination / filename)
    # Red is channel error above the chosen tolerance. Blue marks missing or displaced edges.
    heat = np.full((height, width, 3), 255, dtype=np.uint8)
    heat[delta > 8] = [200, 55, 35]
    heat[displaced & foreground] = [42, 72, 190]
    Image.fromarray(heat).save(destination / "difference.png")
    (destination / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                                             encoding="utf-8")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("reference", "candidate", "manifest", "destination"):
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    result = compare(args.reference, args.candidate, args.manifest, args.destination)
    print(result["status"])
    raise SystemExit(0 if result["status"] == "verified" else 1)
