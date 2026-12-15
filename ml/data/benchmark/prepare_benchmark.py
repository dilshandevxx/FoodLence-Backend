"""Build a blind OCR review queue and screen for possible duplicate products."""
import argparse
import csv
import hashlib
import json
import os
import re
import shutil
import subprocess
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from itertools import combinations
from pathlib import Path

from PIL import Image, ImageOps

DATA = Path(__file__).resolve().parents[1]


def read(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def group(name):
    return re.sub(r"_(?:jpg|png|jpeg)\.rf\..*$|\.rf\..*$", "", name.casefold())


def fingerprint(path):
    with Image.open(path) as img:
        gray = ImageOps.exif_transpose(img).convert("L")
        box = gray.point(lambda x: 255 if x < 210 else 0).getbbox()
        pixels = gray.crop(box).resize((17, 16)).tobytes()
    bits = 0
    for i in range(len(pixels)):
        if i % 17 != 16:
            bits = bits * 2 + int(pixels[i] > pixels[i+1])
    return hashlib.sha256(path.read_bytes()).hexdigest(), bits


def signature(path, text):
    words = re.findall(r"\w+", unicodedata.normalize("NFKC", text).casefold())
    return (*fingerprint(path), set(zip(words, words[1:], words[2:])))


def ocr(path):
    binary = shutil.which("tesseract") or r"C:\Program Files\Tesseract-OCR\tesseract.exe"
    for mode in ("6", "11"):
        text = subprocess.check_output(
            [binary, str(path), "stdout", "--psm", mode, "-l", "eng"],
            env={**os.environ, "OMP_THREAD_LIMIT": "1"}, timeout=90
        ).decode("utf-8").strip()
        if text:
            break
    return text, mode


def review_page(folder, out):
    rows = read(out / "captures.csv")
    labels = {r["slug"]: r["canonical_name"] for r in read(DATA / "entities.csv")
              if r["in_db_seed"].casefold() == "true"}
    for row in rows:
        row["url"] = (folder / row["image"]).resolve().as_uri()
    data = json.dumps([rows, labels]).replace("<", r"\u003c")
    template = Path(__file__).with_name("benchmark_review.html").read_text(encoding="utf-8")
    with (out / "review.html").open("x", encoding="utf-8") as f:
        f.write(template.replace("/*DATA*/null", data))


def build(folder, out):
    out.mkdir(parents=True, exist_ok=False)
    files = sorted(p for p in folder.iterdir() if p.suffix.lower() in {".jpg", ".jpeg", ".png"})
    if not files:
        raise ValueError("No images found")
    groups = {s: {group(r["source_id"]) for r in read(DATA / "splits" / f"{s}.csv")}
              for s in ("train", "val", "test")}
    known = {}
    for row in read(DATA / "raw/ocr_samples.csv"):
        path = Path(row["image_path"])
        known[path] = signature(path, row["raw_ocr_text"])
    prior_count = len(known)
    records = []
    with ThreadPoolExecutor(max_workers=3) as pool:
        for path, (text, mode) in zip(files, pool.map(ocr, files)):
            sha, bits, grams = signature(path, text)
            flags = []
            for other, (ref, image, words) in known.items():
                distance = (bits ^ image).bit_count()
                shared = len(grams & words)
                if sha == ref or group(path.stem) == group(other.stem):
                    flags.append(("same hash or source name", other.name))
                elif distance <= 32:
                    flags.append(("similar image", other.name))
                elif shared >= 4 and shared >= 0.5 * min(len(grams), len(words)):
                    flags.append(("similar OCR", other.name))
            known[path] = sha, bits, grams
            records.append(dict(image=path.name, sha256=sha, raw_ocr_text=text, tesseract_psm=mode,
                                screening="check_overlap" if flags else "pending_product_check",
                                possible_duplicates=json.dumps(flags), product_id="", origin="",
                                reviewer="", review_status="pending_review"))
    with (out / "captures.csv").open("x", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)
    report = dict(images=len(records), reference_images=prior_count,
                  nonempty_ocr=sum(bool(r["raw_ocr_text"]) for r in records),
                  flagged=sum(r["screening"] == "check_overlap" for r in records),
                  base_name_groups={s: len(g) for s, g in groups.items()},
                  shared_base_names={a+"_"+b: sorted(groups[a] & groups[b])
                                     for a,b in combinations(groups, 2)},
                  confirmed_independent_products=0, reviewed_labels=0)
    (out / "screening.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print({k:v for k,v in report.items() if k!="shared_base_names"})
    print({k:len(v) for k,v in report["shared_base_names"].items()})
    review_page(folder, out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--page-only", action="store_true")
    parser.add_argument("--output", type=Path, default=DATA / "annotated/benchmark_pilot")
    args = parser.parse_args()
    (review_page if args.page_only else build)(args.folder, args.output)
