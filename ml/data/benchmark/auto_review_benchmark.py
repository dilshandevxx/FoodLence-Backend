"""Screen the local benchmark captures using a second OCR pass and seed lookups."""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import unicodedata
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

if __package__:
    from .prepare_benchmark import DATA, read
    from ..preannotate_ocr import extract_mentions, json_list, write_csv
else:
    from prepare_benchmark import DATA, read
    import sys
    sys.path.insert(0, str(DATA))
    from preannotate_ocr import extract_mentions, json_list, write_csv


def second_pass(row, folder, cache):
    image = folder / row["image"]
    if hashlib.sha256(image.read_bytes()).hexdigest() != row["sha256"]:
        raise ValueError(f"Changed image: {image.name}")
    path = cache / (row["sha256"] + ".txt")
    if not path.exists():
        binary = shutil.which("tesseract") or r"C:\Program Files\Tesseract-OCR\tesseract.exe"
        text = subprocess.check_output(
            [binary, str(image), "stdout", "--psm", "3", "-l", "eng"],
            env={**os.environ, "OMP_THREAD_LIMIT": "1"}, timeout=90
        ).decode("utf-8")
        path.write_text(text, encoding="utf-8")
    return path.read_text(encoding="utf-8")


def key(text):
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split())


def screen(rows, base):
    terms = defaultdict(set)
    names = {}
    for entity in read(DATA / "entities.csv"):
        if entity["in_db_seed"].lower() != "true":
            continue
        slug = entity["slug"]
        names[slug] = entity["canonical_name"]
        for name in [names[slug], *json_list(entity["aliases"]), entity["e_number"]]:
            if name.strip():
                terms[key(name)].add(slug)

    flagged = {r["image"] for r in rows if r["screening"] == "check_overlap"}
    for row in rows:
        flagged.update(name for _, name in json.loads(row["possible_duplicates"]))
    results = []
    for row in rows:
        row["suggestions"] = []
        row["overlap"] = row["image"] in flagged
        second = Counter((key(t), flag) for t, flag, _ in extract_mentions(row["second_ocr"]))
        for i, (phrase, precaution, _) in enumerate(extract_mentions(row["raw_ocr_text"]), 1):
            observed = re.search(r"\s+".join(map(re.escape, phrase.split())), row["raw_ocr_text"])
            raw = observed.group() if observed else ""
            token = key(phrase)
            lookup = re.sub(r"\s*\(\d+(?:[.,]\d+)?\s*%\)$", "", token)
            lookup = re.sub(r"^e\s+(\d{3,4}[a-z]*)$", r"e\1", lookup)
            candidates = terms.get(lookup, set())
            slug = next(iter(candidates)) if len(candidates) == 1 and raw else ""
            agreement = second[token, precaution] > 0
            if agreement:
                second[token, precaution] -= 1
            if not raw:
                reason = "check_segmentation"
            elif len(candidates) > 1:
                reason = "ambiguous_seed"
            elif not slug:
                reason = "no_exact_seed_match"
            elif not agreement:
                reason = "single_pass_match"
            else:
                reason = "two_pass_match"
            record = dict(image=row["image"], image_sha256=row["sha256"], segment=i,
                          text=raw, parsed_phrase=phrase, suggested_label=slug,
                          suggested_declaration="precautionary" if precaution else "ingredient_or_contains",
                          screening=reason, second_pass_agrees=agreement, overlap_flag=row["overlap"],
                          product_check="pending", origin="unknown", label="", reviewer="",
                          annotation_status="pending_review")
            results.append(record)
            row["suggestions"].append(record)
    out = base / "assisted_review"
    out.mkdir(exist_ok=False)
    write_csv(out / "suggestions.csv", results, list(results[0]))
    groups = defaultdict(list)
    for record in results:
        groups[key(record["parsed_phrase"]), record["suggested_declaration"], record["suggested_label"]].append(record)
    queue = []
    for (phrase, declaration, label), group in sorted(groups.items(), key=lambda pair: -len(pair[1])):
        queue.append(dict(phrase=phrase, declaration=declaration, suggested_label=label,
                          occurrences=len(group), images=" | ".join(sorted({x["image"] for x in group})),
                          both_passes=sum(x["second_pass_agrees"] for x in group),
                          annotation_status="pending_review"))
    write_csv(out / "phrase_queue.csv", queue, list(queue[0]))
    summary = [dict(image=r["image"], overlap=r["overlap"], raw_ocr_text=r["raw_ocr_text"],
                    second_ocr=r["second_ocr"], segments=len(r["suggestions"]),
                    suggestions=sum(bool(x["suggested_label"]) for x in r["suggestions"]),
                    possible_duplicates=r["possible_duplicates"]) for r in rows]
    write_csv(out / "images.csv", summary, list(summary[0]))
    counts = Counter(x["screening"] for x in results)
    totals = dict(images=len(rows), images_flagged=sum(r["overlap"] for r in rows),
                  images_without_segments=sum(not r["suggestions"] for r in rows),
                  segments=len(results), phrase_groups=len(queue), categories=counts,
                  images_with_suggestions=sum(bool(r["suggestions"]) for r in summary),
                  suggested=sum(r["suggestions"] for r in summary),
                  unique_suggested_slugs=len({r["suggested_label"] for r in results if r["suggested_label"]}),
                  human_reviewed=0, confirmed_independent=0)
    (out / "summary.json").write_text(json.dumps(totals, indent=2), encoding="utf-8")
    template = Path(__file__).with_name("benchmark_review.html").read_text(encoding="utf-8")
    data = json.dumps([rows, names]).replace("<", r"\u003c")
    (out / "review.html").write_text(template.replace("/*DATA*/null", data), encoding="utf-8")
    print(json.dumps(totals, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--base", type=Path, default=DATA / "annotated/benchmark_review")
    args = parser.parse_args()
    rows = read(args.base / "captures.csv")
    cache = args.base / "psm3"
    cache.mkdir(exist_ok=True)
    with ThreadPoolExecutor(max_workers=3) as pool:
        for row, text in zip(rows, pool.map(lambda r: second_pass(r, args.folder, cache), rows)):
            row["second_ocr"] = text
            row["url"] = (args.folder / row["image"]).resolve().as_uri()
    return rows, args.base


if __name__ == "__main__":
    screen(*main())
