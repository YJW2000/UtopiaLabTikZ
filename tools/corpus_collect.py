"""Discover four-subject examination papers. Save acquired documents outside the repository."""
import argparse
import csv
import hashlib
import io
import json
import re
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import quote, urljoin, urlsplit

import pymupdf
import requests
from bs4 import BeautifulSoup


REPO = Path(__file__).resolve().parents[1]
GITHUB = "https://raw.githubusercontent.com/qingshuo/China-Gaokao-Papers-Collection/main/"
SITE = "https://www.gaokzx.com"
INDEXES = {
    "exam": ["/c/201805/30058.html", "/c/202008/45262.html"],
    "mock": ["/c/201703/23002.html", "/c/202102/49641.html", "/c/202202/58924.html",
             "/gk/shitiku/136325.html", "/gk/shitiku/153215.html"],
}
SUBJECTS = ("数学", "物理", "化学", "生物")
DISTRICTS = ("海淀", "西城", "东城", "朝阳", "丰台", "石景山", "房山", "通州", "顺义", "昌平", "门头沟")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def fetch(url, private, extension="html"):
    f = private / "cache" / (digest(url.encode()) + "." + extension)
    if f.is_file():
        return f.read_bytes()
    for attempt in range(3):
        try:
            r = requests.get(url, timeout=(6, 35))
            r.raise_for_status()
            if "text/html" in r.headers.get("content-type", "") and extension == "pdf":
                raise ValueError("HTML response for PDF")
            if len(r.content) < 80:
                raise ValueError("empty response")
            f.write_bytes(r.content)
            return r.content
        except (requests.RequestException, ValueError):
            if attempt == 2:
                raise
            time.sleep(0.5 + attempt)


def make_record(kind, year, subjects, region, title, publisher, page, document, indexed_by):
    key = kind + "-" + str(year) + "-" + digest((page + title).encode())[:12]
    return dict(id=key, category=kind, year=int(year), subjects=subjects, region=region,
                title=title, host=publisher, page_url=page, file_url=document,
                discovery_url=indexed_by)


def github_papers(private):
    url = GITHUB + "data/exams.csv"
    data = fetch(url, private, "csv").decode("utf-8-sig")
    rows = []
    for r in csv.DictReader(io.StringIO(data)):
        if r["subject"] not in SUBJECTS or r["year"] not in map(str, range(2017, 2027)):
            continue
        if r["material_type"] != "完整试卷" or not r["local_path"].endswith(".pdf"):
            continue
        path = quote(r["local_path"], safe="/")
        file_url = GITHUB + path
        page = "https://github.com/qingshuo/China-Gaokao-Papers-Collection/blob/main/" + path
        row = make_record("exam", r["year"], [r["subject"]], r["region"], r["title"],
                          "China-Gaokao-Papers-Collection（转载）", page, file_url, url)
        row["expected_sha256"] = r["sha256"]
        rows.append(row)
    return rows


def parse_table(index_url, private):
    soup = BeautifulSoup(fetch(index_url, private), "html.parser")
    found = {}
    for table in soup.select("#content table"):
        for tr in table.select("tr"):
            cells = tr.find_all(["td", "th"], recursive=False)
            text = tr.get_text(strip=True)
            if not cells or not any(x in text for x in (*SUBJECTS, "理综", "理科综合")):
                continue
            for a in tr.select("a[href]"):
                link = a.get("href", "")
                if not re.search(r"/(?:c/20\d{4}|gk/shitiku)/\d+(?:_\d+)?\.html", link):
                    continue
                u = re.sub(r"_\d+\.html$", ".html", urljoin(index_url, link))
                if urlsplit(u).netloc == "www.gaokzx.com":
                    found[u] = index_url
    return found


def article(args):
    url, index, kind, private = args
    s = BeautifulSoup(fetch(url, private), "html.parser")
    title = s.title.get_text(strip=True).split("_北京高考在线")[0] if s.title else ""
    year = re.search(r"(20(?:1[7-9]|2[0-6]))", title)
    subjects = [name for name in SUBJECTS if name in title]
    if "理综" in title or "理科综合" in title:
        subjects = list(SUBJECTS[1:])
    if not year or not subjects or any(k in title for k in ("汇总", "题型分析", "成绩", "真题评价")):
        return None
    if kind == "mock" and not re.search(r"[一二三零]模|诊断|质量检测", title):
        return None
    region = next((k for k in DISTRICTS if k in title), "")
    if kind == "exam":
        region = next((k for k in ("北京", "浙江", "江苏", "上海", "天津", "全国") if k in title), "")
    if not region:
        return None
    body = s.select_one("#content")
    if body is None:
        return None
    links = [urljoin(url, a["href"]) for a in body.select("a[href]") if
             re.search(r"\.pdf(?:$|[?#])", a["href"], re.I)]
    # Prefer a combined source or a question paper when an answer key is linked separately.
    links.sort(key=lambda u: ("答案" in u and not ("试" in u or "及" in u)))
    row = make_record(kind, year[1], subjects, region, title, "北京高考在线（转载）",
                      url, links[0] if links else "", index)
    row["other_file_urls"] = list(dict.fromkeys(links[1:]))
    if not links:
        row["website_image_pages"] = int(s.select_one(".el-pagination input[max]")["max"]
                                         if s.select_one(".el-pagination input[max]") else 1)
    return row


def persist_pdf(row, data, private):
    sha = digest(data)
    if row.get("expected_sha256") and row["expected_sha256"] != sha:
        raise ValueError("upstream SHA-256 mismatch")
    destination = private / "papers" / (sha + ".pdf")
    with pymupdf.open(stream=data, filetype="pdf") as doc:
        if not len(doc):
            raise ValueError("zero-page document")
        row.update(pdf_pages=len(doc), bytes=len(data), sha256=sha, status="pdf_opened")
    if not destination.is_file():
        destination.write_bytes(data)


def obtain_images(row, private):
    urls = []
    for i in range(1, row["website_image_pages"] + 1):
        url = row["page_url"] if i == 1 else re.sub(r"\.html$", f"_{i}.html", row["page_url"])
        soup = BeautifulSoup(fetch(url, private), "html.parser")
        if not soup.title or row["title"] not in soup.title.get_text():
            raise ValueError(f"unexpected article on page {i}")
        images = [urljoin(url, x["src"]) for x in soup.select("#content img[src]")
                  if re.search(r"\.(jpg|jpeg|png|webp)(?:$|[?#])", x["src"], re.I)]
        for u in images:
            if u not in urls:
                urls.append(u)
    if not urls:
        raise ValueError("no public page image")
    with pymupdf.open() as out:
        kept = []
        for u in urls:
            data = fetch(u, private, "image")
            with pymupdf.open(stream=data) as image:
                if image[0].rect.width < 280 or image[0].rect.height < 380:
                    continue
                with pymupdf.open(stream=image.convert_to_pdf(), filetype="pdf") as pdf:
                    out.insert_pdf(pdf)
                kept.append(u)
        if not kept:
            raise ValueError("no full-size page images")
        row["public_image_urls"] = kept
        persist_pdf(row, out.tobytes(garbage=3, deflate=True), private)
        row["status"] = "public_page_images_opened"


def acquire(args):
    row, private = args
    cache = private / "inventory" / (row["id"] + ".json")
    if cache.is_file():
        old = json.loads(cache.read_text(encoding="utf-8"))
        if old.get("sha256") and (private / "papers" / (old["sha256"] + ".pdf")).is_file():
            return old
    try:
        if row["file_url"]:
            persist_pdf(row, fetch(row["file_url"], private, "pdf"), private)
        elif row.get("website_image_pages"):
            obtain_images(row, private)
        else:
            row["status"] = "source_page_only"
    except (requests.RequestException, ValueError, RuntimeError, OSError) as err:
        row["status"] = "unavailable"
        row["issue"] = str(err)[:150]
    cache.write_text(json.dumps(row, ensure_ascii=False, indent=2), encoding="utf-8")
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("private", type=Path, help="Private working archive outside the source checkout")
    parser.add_argument("--stage", choices=["discover", "acquire"], default="discover")
    parser.add_argument("--group", choices=["github", "mock", "exam", "extra"], required=True)
    parser.add_argument("--workers", type=int, default=5)
    args = parser.parse_args()
    private = args.private.resolve()
    if private.is_relative_to(REPO):
        parser.error("private archive must be outside this checkout")
    for sub in ("cache", "papers", "inventory"):
        (private / sub).mkdir(exist_ok=True, parents=True)
    output = private / ("discovered-" + args.group + ".json")
    if args.stage == "acquire":
        rows = json.loads(output.read_text(encoding="utf-8"))
        with ThreadPoolExecutor(args.workers) as pool:
            done = list(pool.map(acquire, ((r, private) for r in rows)))
        print(len(done), "sources processed")
        return
    if args.group == "github":
        rows = github_papers(private)
    elif args.group == "extra":
        parser.error("Provide a local discovered-extra.json, then run --stage acquire")
    else:
        candidates = {}
        for path in INDEXES[args.group]:
            candidates.update(parse_table(urljoin(SITE, path), private))
        def inspect(pair):
            try:
                return article((*pair, args.group, private))
            except (requests.RequestException, ValueError) as err:
                print(pair[0], err, flush=True)
                return None
        with ThreadPoolExecutor(args.workers) as pool:
            rows = [r for r in pool.map(inspect, candidates.items()) if r is not None]
    output.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    print(len(rows), output)


if __name__ == "__main__":
    main()
