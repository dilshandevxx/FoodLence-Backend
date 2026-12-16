"""Run from the project root with python -m ml.training.train_temperature_model."""
import argparse
import json
import random
from collections import Counter, defaultdict
from pathlib import Path

import joblib
import numpy as np
import sklearn
from scipy.special import softmax
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import log_loss, f1_score, recall_score
from sklearn.pipeline import make_pipeline
from sklearn.svm import LinearSVC

from ml.training.calibrate_approved_model import (
    APPROVAL_CSV, APPROVAL_JSON, DATA, TRAIN, VAL, TEST, SEED, read_csv, sha256,
)
from ml.data.benchmark.prepare_benchmark import group
from ml.data.create_splits import normalize_for_leakage
from ml.temperature import TemperatureClassifier
from ml.evaluation.generate_final_evaluation import main as evaluate

VERSION = "0.4.0-taxonomy116-temperature-linearsvc"
MODELS = DATA.parent / "models"
THRESHOLD = 0.90


def partition(rows):
    """Reserve about 20% by family, skipping any removal that erases a class."""
    families = defaultdict(list)
    remaining = Counter(r["label"] for r in rows)
    for r in rows:
        families[group(r["source_id"])].append(r)
    order = sorted(families)
    random.Random(SEED).shuffle(order)
    calibration = []
    for name in order:
        counts = Counter(r["label"] for r in families[name])
        if all(remaining[k] > n for k, n in counts.items()):
            calibration.extend(families.pop(name))
            remaining.subtract(counts)
        if len(calibration) >= len(rows) * 0.2:
            break
    fit = [r for name in sorted(families) for r in families[name]]
    if not calibration or {group(r["sample_id"]) for r in fit} & {group(r["sample_id"]) for r in calibration}:
        raise ValueError("Invalid calibration split")
    return fit, calibration


def xy(rows):
    return [r["text"] for r in rows], [r["label"] for r in rows]


def diagnostics(model, rows, approved):
    known = [r for r in rows if r["label"] in approved]
    outside = [r for r in rows if r["label"] not in approved]
    texts, y = xy(known)
    p = model.predict_proba(texts)
    pred = model.classes_[p.argmax(axis=1)]
    if not np.allclose(p.sum(axis=1), 1) or not np.array_equal(pred, model.predict(texts)):
        raise ValueError("Invalid probabilities or changed predictions")
    accepted = p.max(axis=1) >= THRESHOLD
    return dict(rows=len(y), accuracy=float(np.mean(pred == y)),
                macro_f1=f1_score(y, pred, labels=sorted(set(y)), average="macro", zero_division=0),
                log_loss_before=log_loss(y, softmax(model.estimator.decision_function(texts), axis=1), labels=model.classes_),
                log_loss_after=log_loss(y, p, labels=model.classes_),
                accepted=int(accepted.sum()), accepted_errors=int(((pred != y) & accepted).sum()),
                outside_rows=len(outside), outside_accepted=int((model.predict_proba(xy(outside)[0]).max(axis=1)
                                                               >= THRESHOLD).sum()) if outside else 0)


def fit_temperature(fit, cal, approved):
    estimator = make_pipeline(TfidfVectorizer(analyzer="char_wb", ngram_range=(3,5), sublinear_tf=True),
                              LinearSVC(class_weight="balanced", random_state=SEED))
    estimator.fit(*xy(fit))
    model = TemperatureClassifier(estimator, *xy(cal))
    if set(model.classes_) != approved:
        raise ValueError("Missing approved classes")
    return model


def main(out):
    approval = json.loads(APPROVAL_JSON.read_text(encoding="utf-8-sig"))
    approved = set(approval["approved_slugs"])
    if (approval["status"] != "approved_by_deemantha" or approval["confirmed_label_contract"] != "kb.ingredients.slug"
            or len(approved) != 116 or approved != {r["slug"] for r in read_csv(APPROVAL_CSV)
            if r["in_db_seed"].lower() == r["approved_for_model"].lower() == "true"}):
        raise ValueError("Approval records disagree")
    splits = [[r for r in read_csv(path) if r["annotation_status"] == "reviewed"
               and r["label"] and r["text"].strip()] for path in (TRAIN, VAL, TEST)]
    train, val, test = splits
    for field in ("source_id", "sample_id"):
        ids = [set(r[field].strip() for r in rows) for rows in splits]
        if "" in set.union(*ids) or sum(map(len, ids)) != len(set.union(*ids)):
            raise ValueError(f"Missing or overlapping {field}")
    fit, cal = partition([r for r in train if r["label"] in approved])
    model = fit_temperature(fit, cal, approved)
    metadata = dict(version=VERSION, label_contract="kb.ingredients.slug", taxonomy_classes=sorted(approved),
                    confidence_is_calibrated=True, temperature=model.temperature, calibration="global temperature",
                    sklearn_version=sklearn.__version__, seed=SEED, threshold=THRESHOLD,
                    fit_rows=len(fit), calibration_rows=len(cal), synthetic_rows=0,
                    calibration_support=dict(Counter(r["label"] for r in cal)),
                    hashes={p.name: sha256(p) for p in [TRAIN, APPROVAL_JSON, APPROVAL_CSV]})
    out.mkdir(parents=True, exist_ok=False)
    artifact = out / "ingredient_classifier.joblib"
    joblib.dump(dict(pipeline=model, classes=sorted(approved), metadata=metadata), artifact)
    (out / "VERSION").write_text(VERSION + "\n", encoding="utf-8")
    model = joblib.load(artifact)["pipeline"]
    report = dict(metadata=metadata, validation=diagnostics(model, val, approved),
                  test=diagnostics(model, test, approved))
    seen = {group(r["source_id"]) for r in train + val}
    novel = [r for r in test if group(r["source_id"]) not in seen]
    if any(r["label"] in approved for r in novel):
        report["unseen_filename_families"] = diagnostics(model, novel, approved)
    train_text = {normalize_for_leakage(r["text"]) for r in train}
    report["approved_test_rows_seen_in_train"] = sum(normalize_for_leakage(r["text"]) in train_text
                                                    for r in test if r["label"] in approved)
    report["comparison"] = {}
    x, y = xy([r for r in test if r["label"] in approved])
    allergens = {r["slug"] for r in read_csv(DATA / "entities.csv") if
                 r["ingredient_type"] == "allergen_source" or json.loads(r["allergen_groups"] or "[]")}
    for path in [MODELS / "legacy" / f"ingredient_classifier_116_recall_{kind}.joblib" for kind in ("tuned","calibrated")] + [artifact]:
        bundle = joblib.load(path)
        pred = bundle["pipeline"].predict(x)
        report["comparison"][bundle["metadata"]["version"]] = dict(
            macro_f1=f1_score(y, pred, labels=sorted(set(y)), average="macro", zero_division=0),
            allergen_recall=recall_score(y, pred, labels=sorted(set(y) & allergens), average="macro", zero_division=0))
    (out / "diagnostics.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(len(fit), len(cal), len(metadata["calibration_support"]), model.temperature)
    print(json.dumps({k:v for k,v in report.items() if k!="metadata"}))
    evaluate(artifact, out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=MODELS / "v0_4_0")
    main(parser.parse_args().output.resolve())
