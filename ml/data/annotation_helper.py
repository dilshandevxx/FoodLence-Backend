#!/usr/bin/env python3
"""
Interactive annotation helper for reviewing OCR samples.

Usage:
    python annotation_helper.py --start 0 --count 50

This will:
1. Load ocr_samples.csv and existing annotations (if any)
2. Show each OCR sample with its text
3. Let you assign: label (database slug), fl_class_id, entity_type, notes
4. Save to ml/data/annotated/ocr_ingredients.csv

Controls:
- Enter: accept suggestion / next
- 's': skip this sample
- 'q': quit and save progress
- 'b': go back one sample
"""

import argparse
import csv
import sys
from pathlib import Path
from datetime import datetime

# Add path for taxonomy import
sys.path.insert(0, str(Path(__file__).parent / "v4"))
from taxonomy import TAXONOMY

# Load crosswalk
CROSSWALK_PATH = Path(__file__).parent / "annotated" / "fl_to_slug_crosswalk.csv"
crosswalk = {}
with open(CROSSWALK_PATH, 'r', encoding='utf-8') as f:
    reader = csv.DictReader(f)
    for row in reader:
        crosswalk[row['fl_class_id']] = row['database_slug']

# Build lookup: slug -> (fl_class_id, canonical_name, type, category)
SLUG_LOOKUP = {}
for item in TAXONOMY:
    slug = crosswalk.get(item.class_id, '')
    if slug:
        SLUG_LOOKUP[slug] = {
            'fl_class_id': item.class_id,
            'canonical_name': item.canonical_name,
            'type': item.type,
            'category': item.category,
        }

OCR_PATH = Path(__file__).parent / "raw" / "ocr_samples.csv"
ANNOTATED_PATH = Path(__file__).parent / "annotated" / "ocr_ingredients.csv"

def load_existing_annotations():
    """Load already-annotated sample_ids to avoid re-doing."""
    annotated = {}
    if ANNOTATED_PATH.exists():
        with open(ANNOTATED_PATH, 'r', encoding='utf-8-sig', newline='') as f:
            reader = csv.DictReader(f)
            for row in reader:
                annotated[row['sample_id']] = row
    return annotated

def load_ocr_samples():
    with open(OCR_PATH, 'r', encoding='utf-8-sig', newline='') as f:
        reader = csv.DictReader(f)
        rows = list(reader)
    # Add sample_id from image_path if not present
    for row in rows:
        if 'sample_id' not in row:
            row['sample_id'] = Path(row['image_path']).stem
    return rows

def find_best_match(ocr_text: str):
    """Simple keyword matching to suggest a label."""
    text_lower = ocr_text.lower()
    best_score = 0
    best_slug = None
    for slug, info in SLUG_LOOKUP.items():
        # Score based on word overlap
        slug_words = slug.replace('_', ' ').split()
        score = sum(1 for w in slug_words if w in text_lower)
        if score > best_score:
            best_score = score
            best_slug = slug
    return best_slug, best_score

def get_annotation_fields():
    return [
        'sample_id', 'source_id', 'text', 'label', 'fl_class_id',
        'entity_type', 'is_precautionary', 'annotation_status',
        'annotator', 'notes', 'rationale'
    ]

def write_annotations(annotations):
    ANNOTATED_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(ANNOTATED_PATH, 'w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=get_annotation_fields())
        writer.writeheader()
        writer.writerows(annotations)

def print_sample(idx, total, sample, existing):
    print(f"\n{'='*70}")
    print(f"Sample {idx+1}/{total}  |  ID: {sample['sample_id']}")
    print(f"{'='*70}")
    print(f"Image: {sample['image_path']}")
    print(f"OCR Text:")
    print(f"  {sample['raw_ocr_text']}")
    print()

    if existing:
        print(f"[EXISTING ANNOTATION]")
        print(f"  Label: {existing['label']} ({existing['fl_class_id']})")
        print(f"  Type: {existing['entity_type']}")
        print(f"  Notes: {existing['notes']}")
        print(f"  Rationale: {existing['rationale']}")
        print()

    # Suggest match
    suggested_slug, score = find_best_match(sample['raw_ocr_text'])
    if suggested_slug and suggested_slug in SLUG_LOOKUP:
        info = SLUG_LOOKUP[suggested_slug]
        print(f"[SUGGESTION] {suggested_slug}  (FL: {info['fl_class_id']}, {info['canonical_name']}, score: {score})")
    print()

def prompt_field(field, current='', suggestion=''):
    """Prompt for a field with optional current value and suggestion."""
    prompt = f"  {field}"
    if suggestion:
        prompt += f" [suggested: {suggestion}]"
    if current:
        prompt += f" (current: {current})"
    prompt += ": "

    val = input(prompt).strip()
    if not val and current:
        return current
    if not val and suggestion:
        return suggestion
    return val

def main():
    parser = argparse.ArgumentParser(description="Interactive OCR annotation helper")
    parser.add_argument('--start', type=int, default=0, help='Start index')
    parser.add_argument('--count', type=int, default=50, help='Number of samples to review')
    parser.add_argument('--annotator', type=str, default='reviewer_1', help='Annotator ID')
    args = parser.parse_args()

    print("Loading data...")
    samples = load_ocr_samples()
    existing_annotations = load_existing_annotations()

    print(f"Total OCR samples: {len(samples)}")
    print(f"Already annotated: {len(existing_annotations)}")
    print(f"Annotator: {args.annotator}")

    # Filter to range
    end = min(args.start + args.count, len(samples))
    review_samples = samples[args.start:end]

    # Load all annotations to preserve existing ones
    all_annotations = list(existing_annotations.values())
    annotated_ids = set(existing_annotations.keys())

    print(f"\nReviewing samples {args.start} to {end-1} ({len(review_samples)} samples)")
    print("Commands: Enter=accept/next, s=skip, b=back, q=quit+save")

    i = 0
    while i < len(review_samples):
        sample = review_samples[i]

        if sample['sample_id'] in annotated_ids:
            print(f"\n[SKIP] {sample['sample_id']} already annotated")
            i += 1
            continue

        existing = existing_annotations.get(sample['sample_id'])
        print_sample(i, len(review_samples), sample, existing)

        suggested_slug, _ = find_best_match(sample['raw_ocr_text'])
        suggestion_info = SLUG_LOOKUP.get(suggested_slug, {})

        print("--- Annotation ---")
        text = prompt_field("text (clean ingredient text)", current=sample['raw_ocr_text'][:200])

        label = prompt_field("label (database slug)", suggestion=suggested_slug or '')
        if not label:
            print("  Label required. Skipping.")
            i += 1
            continue

        info = SLUG_LOOKUP.get(label, {})
        fl_class_id = info.get('fl_class_id', '')
        entity_type = info.get('type', 'ingredient')

        if fl_class_id:
            print(f"  → FL Class: {fl_class_id} ({info.get('canonical_name', '')})")
            print(f"  → Entity type: {entity_type}")

        # Allow override
        fl_class_id = prompt_field("fl_class_id", current=fl_class_id)
        entity_type = prompt_field("entity_type", current=entity_type)

        is_precautionary = prompt_field("is_precautionary (true/false)", current='false')
        notes = prompt_field("notes", current='')
        rationale = prompt_field("rationale (why this label)", current='')

        annotation = {
            'sample_id': sample['sample_id'],
            'source_id': sample['sample_id'],  # Could be improved with real product IDs
            'text': text,
            'label': label,
            'fl_class_id': fl_class_id,
            'entity_type': entity_type,
            'is_precautionary': is_precautionary,
            'annotation_status': 'reviewed',
            'annotator': args.annotator,
            'notes': notes,
            'rationale': rationale,
        }

        # Add to list (replace if exists)
        if sample['sample_id'] in annotated_ids:
            # Update existing
            for j, a in enumerate(all_annotations):
                if a['sample_id'] == sample['sample_id']:
                    all_annotations[j] = annotation
                    break
        else:
            all_annotations.append(annotation)
            annotated_ids.add(sample['sample_id'])

        # Save progress after each annotation
        write_annotations(all_annotations)
        print(f"  ✓ Saved ({len(annotated_ids)} total annotated)")

        cmd = input("\nNext? [Enter/s/b/q]: ").strip().lower()
        if cmd == 'q':
            break
        elif cmd == 's':
            i += 1
            continue
        elif cmd == 'b':
            i = max(0, i - 1)
            continue
        else:
            i += 1

    print(f"\n{'='*50}")
    print(f"Session complete. Total annotated: {len(annotated_ids)}")
    print(f"Saved to: {ANNOTATED_PATH}")

if __name__ == '__main__':
    main()