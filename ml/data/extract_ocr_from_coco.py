#!/usr/bin/env python3
"""
Extract ingredient list crops from COCO dataset and run OCR.

Outputs: ml/data/raw/ocr_samples.csv with columns:
- image_path: full path to source image
- raw_ocr_text: OCR output from ingredient list crop
- capture_timestamp: ISO timestamp (uses file mtime)
- device_info: OCR tool used
- location: empty (unknown for this dataset)

Requirements: pip install opencv-python pytesseract pillow
Tesseract binary must be installed: https://github.com/UB-Mannheim/tesseract/wiki
"""

import csv
import json
import os
from datetime import datetime
from pathlib import Path

import cv2
import pytesseract
from PIL import Image

# ===================== CONFIG =====================
COCO_ROOT = Path(os.environ.get("COCO_ROOT") or Path(__file__).resolve().parent / "raw" / "coco")
OUTPUT_CSV = Path("ml/data/raw/ocr_samples.csv")
TESSERACT_CMD = os.environ.get("TESSERACT_CMD") or "tesseract"

# OCR config: single block of text, English
TESSERACT_CONFIG = "--psm 6 --oem 3 -l eng"
# ===================== END CONFIG =====================

pytesseract.pytesseract.tesseract_cmd = TESSERACT_CMD


def crop_image(image_path: Path, bbox: list[float]) -> Image.Image:
    """Crop image to bounding box [x, y, w, h] and return PIL Image."""
    img = cv2.imread(str(image_path))
    if img is None:
        raise ValueError(f"Could not read image: {image_path}")

    x, y, w, h = map(int, bbox)
    x, y = max(0, x), max(0, y)
    w, h = min(w, img.shape[1] - x), min(h, img.shape[0] - y)

    crop = img[y:y+h, x:x+w]
    # Convert BGR to RGB for PIL
    crop_rgb = cv2.cvtColor(crop, cv2.COLOR_BGR2RGB)
    return Image.fromarray(crop_rgb)


def run_ocr(pil_image: Image.Image) -> str:
    """Run Tesseract OCR on PIL image, return raw text."""
    try:
        text = pytesseract.image_to_string(pil_image, config=TESSERACT_CONFIG)
        return text.strip()
    except pytesseract.TesseractNotFoundError:
        raise RuntimeError(
            "Tesseract not found. Install from https://github.com/UB-Mannheim/tesseract/wiki "
            "and set TESSERACT_CMD or add Tesseract to PATH."
        )
    except Exception as e:
        return f"OCR_ERROR: {e}"


def process_split(split_dir: Path, split_name: str, rows: list[dict]) -> int:
    """Process one split (train/valid/test)."""
    annotations_file = split_dir / "_annotations.coco.json"
    if not annotations_file.exists():
        print(f"  WARNING: {annotations_file} not found, skipping")
        return 0

    with open(annotations_file, 'r') as f:
        coco = json.load(f)

    # Build image_id -> file_name mapping
    images = {img['id']: img for img in coco['images']}

    processed = 0
    for ann in coco['annotations']:
        image_info = images[ann['image_id']]
        image_path = split_dir / image_info['file_name']

        if not image_path.exists():
            print(f"  WARNING: Image not found: {image_path}")
            continue

        # Crop to bounding box
        try:
            crop = crop_image(image_path, ann['bbox'])
        except Exception as e:
            print(f"  WARNING: Crop failed for {image_path}: {e}")
            continue

        # Run OCR
        ocr_text = run_ocr(crop)

        # Capture timestamp from file modification time
        mtime = datetime.fromtimestamp(image_path.stat().st_mtime).isoformat()

        rows.append({
            "image_path": str(image_path.resolve()),
            "raw_ocr_text": ocr_text,
            "capture_timestamp": mtime,
            "device_info": "Tesseract OCR (pytesseract)",
            "location": f"{split_name}_split",
        })
        processed += 1

        if processed % 50 == 0:
            print(f"  {split_name}: processed {processed}/{len(coco['annotations'])}")

    return processed


def main():
    print(f"COCO root: {COCO_ROOT}")
    print(f"Output CSV: {OUTPUT_CSV}")
    print(f"Tesseract: {TESSERACT_CMD}")
    print()

    if not COCO_ROOT.exists():
        print(f"ERROR: COCO root not found: {COCO_ROOT}")
        return 1

    OUTPUT_CSV.parent.mkdir(parents=True, exist_ok=True)

    all_rows = []
    total = 0

    for split_name in ['train', 'valid', 'test']:
        split_dir = COCO_ROOT / split_name
        if not split_dir.exists():
            print(f"WARNING: {split_dir} not found, skipping")
            continue

        print(f"Processing {split_name} split...")
        count = process_split(split_dir, split_name, all_rows)
        total += count
        print(f"  {split_name}: {count} images processed")

    # Write CSV
    fieldnames = ["image_path", "raw_ocr_text", "capture_timestamp", "device_info", "location"]
    with open(OUTPUT_CSV, 'w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(all_rows)

    print(f"\n{'='*50}")
    print(f"DONE: {total} OCR samples written to {OUTPUT_CSV}")
    print(f"{'='*50}")

    # Quick preview
    print("\nFirst 3 rows:")
    for row in all_rows[:3]:
        print(f"  {row['image_path']}")
        print(f"    OCR: {row['raw_ocr_text'][:80]}...")
        print()

    return 0


if __name__ == "__main__":
    exit(main())