"""Select district mock examinations with paper-body evidence for each year and subject."""
import argparse
import json
from pathlib import Path

import pymupdf

from corpus_collect import DISTRICTS
from corpus_index import REPO, SUBJECTS, csv_out, ocr_pages, read_inventory

TERMS = {
    "数学": ("集合","函数","数列","向量","椭圆","概率","导数","抛物线"),
    "物理": ("电场","磁场","电流","电路","速度","小球","动量","加速度"),
    "化学": ("反应","溶液","电解","化学","元素","离子","有机物","催化剂"),
    "生物": ("细胞","基因","遗传","种群","生物","蛋白质","实验组","染色体"),
}
QUESTION_CUES = ("下列","每小题","考试时长","选出","选择题","考试时间","本试卷","本部分")


def select(root):
    candidates = {}
    for r in read_inventory(root):
        if r["category"] != "mock" or r.get("year_basis") or not r.get("sha256") or r["pdf_pages"] < 6:
            continue
        overlay = ocr_pages(root, r["sha256"])
        with pymupdf.open(root / "papers" / (r["sha256"] + ".pdf")) as document:
            pages = [page.get_text().replace(" ", "") + "".join(t for _,t in overlay.get(page.number+1, []))
                     for page in document]
        first = "".join(pages[:2])
        if not any(word in first for word in QUESTION_CUES):
            continue
        body = "".join(pages[:max(3,round(len(pages)*0.75))])
        for subject in r["subjects"]:
            words = [word for word in TERMS[subject] if word in body]
            if len(words) < 3:
                continue
            locations = [str(i+1) for i,p in enumerate(pages) if subject in p or any(word in p for word in words)]
            seen_district = any(r["region"] in p for p in pages[:3])
            score = (r["region"] not in DISTRICTS, seen_district, subject in first, len(words), r["pdf_pages"] >= 9, r["status"]=="pdf_opened", r["id"])
            output = dict(year=r["year"],subject=subject,region=r["region"],
                          region_basis="北京市辖区" if r["region"] in DISTRICTS else ("学校所在地" if "山东省实验中学" in r["title"] else "地级市"),paper_id=r["id"],pdf_pages=r["pdf_pages"],
                          district_seen_in_first_3_pages=int(seen_district),subject_tokens="/".join(words),
                          subject_candidate_pdf_pages="/".join(locations),title=r["title"],page_url=r["page_url"],sha256=r["sha256"])
            candidates.setdefault((r["year"],subject),[]).append((score,output))
    result = []
    for year in range(2017,2027):
        for subject in SUBJECTS:
            seen = set()
            for score,r in sorted(candidates.get((year,subject),[]),key=lambda pair:pair[0],reverse=True):
                if r["region"] in seen:
                    continue
                result.append(r)
                seen.add(r["region"])
                if len(seen) == 3:
                    break
            if len(seen) < 2:
                print("Insufficient source regions",year,subject,len(seen))
    csv_out(REPO/"sources/selected-mocks.csv",list(result[0]),result)
    print("Year-subject-paper records",len(result),"distinct PDFs",len({r["sha256"] for r in result}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("private",type=Path)
    select(parser.parse_args().private.resolve())
