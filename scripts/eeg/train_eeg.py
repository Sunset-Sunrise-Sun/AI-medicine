"""Train and evaluate the EEG archive-label classifier (NEMAR nm000114, EC).

Model: Logistic Regression on 76 relative band-power features
(19 scalp channels x delta/theta/alpha/beta), standardised with statistics
fitted on the **training subjects only**.

Validation protocol (frozen for round 1):

* Unit of analysis = subject.  nm000114 has one eyes-closed recording per
  subject, so a subject contributes exactly one row; the split is therefore
  subject-level by construction and asserted explicitly.
* One stratified subject-level hold-out split (25 % test, ``random_state=42``).
* Hyper-parameter ``C`` is chosen by 5-fold stratified cross-validation on the
  training subjects only.  No test subject influences scaling or selection.
* Metrics on the held-out test subjects: accuracy, balanced accuracy,
  sensitivity (archive_MDD recall), specificity (archive_HC recall), AUC,
  confusion matrix, plus a bootstrap 95 % CI.

Also runs an exploratory *within-format* check: restrict to the 20-channel
files only and cross-validate subject-wise.  This is the only subset where the
acquisition format is (nearly) constant, so any remaining discrimination is
not explained by the 20-vs-22 channel confound.  It is reported as exploratory
because that subset has only a few archive_HC recordings.

Outputs
-------
models/eeg/logreg_eeg.joblib        fitted sklearn pipeline
models/eeg/model_metadata.json      feature names, params, metrics, split summary
data/eeg/processed/split.json       subject IDs per split (local only)
data/eeg/processed/test_predictions.csv  per-test-subject predictions (local only)
reports/generated/metrics.json      aggregate metrics (safe to commit)
"""

from __future__ import annotations

import csv
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    confusion_matrix,
    roc_auc_score,
)
from sklearn.model_selection import GridSearchCV, StratifiedKFold, StratifiedShuffleSplit
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))

PROCESSED = REPO_ROOT / "data" / "eeg" / "processed"
MODEL_DIR = REPO_ROOT / "models" / "eeg"
REPORT_DIR = REPO_ROOT / "reports" / "generated"

RANDOM_STATE = 42
TEST_SIZE = 0.25
C_GRID = (0.01, 0.1, 1.0, 10.0)
N_BOOTSTRAP = 2000

LABEL_TO_Y = {"archive_HC": 0, "archive_MDD": 1}
Y_TO_LABEL = {v: k for k, v in LABEL_TO_Y.items()}


def load_dataset() -> dict:
    feats = np.load(PROCESSED / "features.npz", allow_pickle=False)
    X = feats["X"]
    subject_ids = [str(s) for s in feats["subject_ids"]]
    labels = [str(s) for s in feats["labels"]]
    feature_names = [str(s) for s in feats["feature_names"]]

    tech: dict[str, dict] = {}
    with (PROCESSED / "manifest.csv").open(encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            tech[row["subject_id"]] = row

    y = np.array([LABEL_TO_Y[lab] for lab in labels], dtype=int)
    metadata = {
        "n_channels_raw": np.array([float(tech[s]["n_channels_raw"]) for s in subject_ids]),
        "file_size_bytes": np.array([float(tech[s]["file_size_bytes"]) for s in subject_ids]),
        "bytes_per_sec": np.array([float(tech[s]["bytes_per_sec"]) for s in subject_ids]),
        "duration_sec": np.array([float(tech[s]["duration_sec"]) for s in subject_ids]),
    }
    return {
        "X": X,
        "y": y,
        "subject_ids": subject_ids,
        "labels": labels,
        "feature_names": feature_names,
        "tech": tech,
        "metadata": metadata,
    }


def make_pipeline() -> Pipeline:
    return Pipeline(
        steps=[
            ("scaler", StandardScaler()),
            (
                "clf",
                LogisticRegression(
                    class_weight="balanced",
                    max_iter=5000,
                    solver="lbfgs",
                    random_state=RANDOM_STATE,
                ),
            ),
        ]
    )


def metric_block(y_true: np.ndarray, y_pred: np.ndarray, y_score: np.ndarray) -> dict:
    tn, fp, fn, tp = confusion_matrix(y_true, y_pred, labels=[0, 1]).ravel()
    out = {
        "n": int(len(y_true)),
        "accuracy": float(accuracy_score(y_true, y_pred)),
        "balanced_accuracy": float(balanced_accuracy_score(y_true, y_pred)),
        "sensitivity_archive_MDD": float(tp / (tp + fn)) if (tp + fn) else None,
        "specificity_archive_HC": float(tn / (tn + fp)) if (tn + fp) else None,
        "auc": float(roc_auc_score(y_true, y_score)) if len(set(y_true)) == 2 else None,
        "confusion_matrix": {
            "labels": ["archive_HC", "archive_MDD"],
            "tn_archive_HC": int(tn),
            "fp_archive_MDD": int(fp),
            "fn_archive_MDD": int(fn),
            "tp_archive_MDD": int(tp),
        },
    }
    return out


def bootstrap_ci(
    y_true: np.ndarray, y_pred: np.ndarray, y_score: np.ndarray, n: int = N_BOOTSTRAP
) -> dict:
    rng = np.random.default_rng(RANDOM_STATE)
    baccs, aucs = [], []
    idx_all = np.arange(len(y_true))
    for _ in range(n):
        idx = rng.choice(idx_all, size=len(idx_all), replace=True)
        if len(np.unique(y_true[idx])) < 2:
            continue
        baccs.append(balanced_accuracy_score(y_true[idx], y_pred[idx]))
        aucs.append(roc_auc_score(y_true[idx], y_score[idx]))
    out = {}
    if baccs:
        out["balanced_accuracy_95ci"] = [
            float(np.percentile(baccs, 2.5)),
            float(np.percentile(baccs, 97.5)),
        ]
    if aucs:
        out["auc_95ci"] = [float(np.percentile(aucs, 2.5)), float(np.percentile(aucs, 97.5))]
    out["n_bootstrap_valid"] = len(baccs)
    return out


def _composition(channels: np.ndarray, y: np.ndarray, train_idx: np.ndarray, test_idx: np.ndarray) -> dict:
    """Aggregate label x channel-config counts per split (no subject IDs)."""
    def block(idx: np.ndarray) -> dict:
        out: dict[str, int] = {}
        for label, code in (("archive_HC", 0), ("archive_MDD", 1)):
            for n_ch in (20, 22):
                key = f"{label}_{n_ch}ch"
                out[key] = int(((y[idx] == code) & (channels[idx] == n_ch)).sum())
        out["total"] = int(len(idx))
        return out
    return {"train": block(train_idx), "test": block(test_idx)}


def within_format_cv(
    X: np.ndarray, y: np.ndarray, subject_ids: list[str], n_channels: np.ndarray
) -> dict:
    """Exploratory: subject-wise CV restricted to 20-channel recordings only."""
    mask = n_channels == 20.0
    Xs, ys = X[mask], y[mask]
    ids = [s for s, m in zip(subject_ids, mask) if m]
    counts = {"archive_HC": int((ys == 0).sum()), "archive_MDD": int((ys == 1).sum())}
    if counts["archive_HC"] < 2 or counts["archive_MDD"] < 2:
        return {"status": "skipped", "reason": "not both classes present", "counts": counts}
    n_splits = min(5, counts["archive_HC"], counts["archive_MDD"])
    cv = StratifiedKFold(n_splits=n_splits, shuffle=True, random_state=RANDOM_STATE)
    preds = np.zeros_like(ys)
    scores = np.zeros_like(ys, dtype=float)
    for train_idx, test_idx in cv.split(Xs, ys):
        pipe = make_pipeline().fit(Xs[train_idx], ys[train_idx])
        preds[test_idx] = pipe.predict(Xs[test_idx])
        scores[test_idx] = pipe.predict_proba(Xs[test_idx])[:, 1]
    block = metric_block(ys, preds, scores)
    block.update(
        {
            "status": "ok",
            "method": f"{n_splits}-fold subject-level CV on 20-channel recordings only",
            "counts": counts,
            # NOTE: subject IDs are deliberately NOT written here; they stay in
            # data/eeg/processed/split.json which is local-only (data/ is ignored).
            "caveat": (
                "archive_HC count in this subset is very small; treat as exploratory "
                "only, not as an estimate of disease-specific signal"
            ),
        }
    )
    return block


def main() -> int:
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    data = load_dataset()
    X, y = data["X"], data["y"]
    subject_ids = data["subject_ids"]
    labels = data["labels"]
    print(f"[1/5] dataset: X={X.shape}  MDD={int(y.sum())}  HC={int((y == 0).sum())}",
          flush=True)

    # ---------------- subject-level split ----------------
    splitter = StratifiedShuffleSplit(
        n_splits=1, test_size=TEST_SIZE, random_state=RANDOM_STATE
    )
    train_idx, test_idx = next(splitter.split(X, y))
    assert set(train_idx).isdisjoint(set(test_idx)), "train/test subject overlap"
    train_subjects = [subject_ids[i] for i in train_idx]
    test_subjects = [subject_ids[i] for i in test_idx]
    assert not (set(train_subjects) & set(test_subjects))
    split = {
        "unit": "subject (one eyesClosed recording per subject)",
        "random_state": RANDOM_STATE,
        "test_size": TEST_SIZE,
        "train": {"n": len(train_idx),
                  "archive_MDD": int(y[train_idx].sum()),
                  "archive_HC": int((y[train_idx] == 0).sum()),
                  "subject_ids_internal": sorted(train_subjects)},
        "test": {"n": len(test_idx),
                 "archive_MDD": int(y[test_idx].sum()),
                 "archive_HC": int((y[test_idx] == 0).sum()),
                 "subject_ids_internal": sorted(test_subjects)},
    }
    (PROCESSED / "split.json").write_text(
        json.dumps(split, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(f"[2/5] split: train n={len(train_idx)} test n={len(test_idx)}", flush=True)

    # ---------------- hyper-parameter search on training subjects only ----------
    inner_cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=RANDOM_STATE + 1)
    search = GridSearchCV(
        make_pipeline(),
        param_grid={"clf__C": list(C_GRID)},
        scoring="balanced_accuracy",
        cv=inner_cv,
        refit=True,
        n_jobs=1,
        return_train_score=False,
    )
    search.fit(X[train_idx], y[train_idx])
    best_c = float(search.best_params_["clf__C"])
    print(f"[3/5] inner 5-fold CV balanced accuracy={search.best_score_:.4f} "
          f"-> best C={best_c}", flush=True)
    model = search.best_estimator_

    # ---------------- evaluation on held-out subjects ----------------
    y_pred = model.predict(X[test_idx])
    y_score = model.predict_proba(X[test_idx])[:, 1]
    decision = model.decision_function(X[test_idx])
    test_metrics = metric_block(y[test_idx], y_pred, y_score)
    test_metrics.update(bootstrap_ci(y[test_idx], y_pred, y_score))
    print(f"[4/5] test metrics: acc={test_metrics['accuracy']:.4f} "
          f"bacc={test_metrics['balanced_accuracy']:.4f} "
          f"auc={test_metrics['auc']:.4f} sens={test_metrics['sensitivity_archive_MDD']:.4f} "
          f"spec={test_metrics['specificity_archive_HC']:.4f}", flush=True)

    # ---------------- exploratory within-format check ----------------
    within = within_format_cv(
        X, y, subject_ids, data["metadata"]["n_channels_raw"]
    )
    if within.get("status") == "ok":
        print(f"      within-format (20ch) CV bacc={within['balanced_accuracy']:.4f} "
              f"auc={within['auc']}", flush=True)

    # ---------------- persist model + metadata ----------------
    import joblib

    model_path = MODEL_DIR / "logreg_eeg.joblib"
    joblib.dump(model, model_path)
    coef = model.named_steps["clf"].coef_.ravel().tolist()
    intercept = float(model.named_steps["clf"].intercept_[0])
    metadata = {
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "model_type": "sklearn Pipeline(StandardScaler, LogisticRegression)",
        "module": "eeg",
        "task": "archive label classification (NEMAR nm000114 eyesClosed)",
        "label_space": ["archive_HC", "archive_MDD"],
        "positive_class": "archive_MDD",
        "feature_names": data["feature_names"],
        "n_features": len(data["feature_names"]),
        "class_weight": "balanced",
        "solver": "lbfgs",
        "best_C": best_c,
        "c_grid": list(C_GRID),
        "inner_cv": {
            "n_splits": 5,
            "scoring": "balanced_accuracy",
            "mean_best_score": float(search.best_score_),
        },
        "split": {
            "unit": "subject",
            "random_state": RANDOM_STATE,
            "test_size": TEST_SIZE,
            "n_train": int(len(train_idx)),
            "n_test": int(len(test_idx)),
            "test_archive_MDD": int(y[test_idx].sum()),
            "test_archive_HC": int((y[test_idx] == 0).sum()),
        },
        "test_metrics": test_metrics,
        "within_format_exploratory": within,
        "coef": coef,
        "intercept": intercept,
        "preprocessing": (
            "Welch PSD per 2 s epoch (hann, nperseg=512, 50% overlap), mean over "
            "clean epochs, band power integrated over delta 1-4 / theta 4-8 / "
            "alpha 8-13 / beta 13-30 Hz, relative to 1-45 Hz total power per "
            "channel; 19 scalp channels"
        ),
        "score_definition": (
            "decision_function = logit(P(archive_MDD)) - logit(P(archive_HC)) + "
            "class-weight prior; sign gives the predicted label, 0 is the boundary; "
            "not a calibrated probability of disease"
        ),
        "sklearn_version": __import__("sklearn").__version__,
        "numpy_version": np.__version__,
    }
    (MODEL_DIR / "model_metadata.json").write_text(
        json.dumps(metadata, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(f"[5/5] saved model -> {model_path.relative_to(REPO_ROOT)}", flush=True)

    # per-test-subject predictions (local only)
    with (PROCESSED / "test_predictions.csv").open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(
            ["subject_id", "true_label", "predicted_label", "decision_score",
             "p_archive_MDD", "correct", "n_channels_raw"]
        )
        for i, sid in enumerate(test_subjects):
            writer.writerow([
                sid, labels[test_idx[i]], Y_TO_LABEL[int(y_pred[i])],
                round(float(decision[i]), 6), round(float(y_score[i]), 6),
                int(y_pred[i] == y[test_idx[i]]),
                int(data["metadata"]["n_channels_raw"][test_idx[i]]),
            ])

    # aggregate metrics for the report (no subject IDs)
    aggregate = {
        "model": "LogisticRegression",
        "dataset": "NEMAR nm000114 v1.0.0, task-eyesClosed",
        "n_subjects_total_usable": int(len(subject_ids)),
        "n_train": int(len(train_idx)),
        "n_test": int(len(test_idx)),
        "test_archive_MDD": int(y[test_idx].sum()),
        "test_archive_HC": int((y[test_idx] == 0).sum()),
        "best_C": best_c,
        "inner_cv_balanced_accuracy": float(search.best_score_),
        "test": test_metrics,
        "within_format_exploratory_20ch": within,
        "composition_by_channel_count": _composition(
            data["metadata"]["n_channels_raw"], y, train_idx, test_idx
        ),
        "reproducibility_note": (
            "C selection is deterministic only if the feature-matrix row order is "
            "preserved: rebuilding features.npz with a different subject order can "
            "change which C wins the inner CV and slightly change coefficients. "
            "Re-run build_manifest.py before train_eeg.py to reproduce exactly."
        ),
        "label_counts_usable": {
            "archive_MDD": int(y.sum()),
            "archive_HC": int((y == 0).sum()),
        },
    }
    (REPORT_DIR / "metrics.json").write_text(
        json.dumps(aggregate, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print("      wrote reports/generated/metrics.json", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
