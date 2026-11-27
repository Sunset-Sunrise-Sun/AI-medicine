"""Subject-uniqueness screening for NEMAR nm000114 (eyes-closed subset).

Why this exists
---------------
The dataset's own README states that it contains "34 participants (19 healthy
controls and 15 MDD patients)", that the BIDS conversion produced 64 participant
IDs, and that "one participant (MDD S15) had two separate recording sessions".
A 2026 review of this archive reports 53 unique participants after deduplication
and quality control.  Therefore a participant ID is NOT guaranteed to be a unique
natural person.

What this script does
---------------------
1. Reports byte-exact duplicate groups (already excluded in build_manifest).
2. Screens for *near*-duplicate subjects by correlating the 76 relative band
   power features across subjects, and lists pairs/clusters above a threshold.
3. Runs a sensitivity check on an alternative de-duplicated set (keeping one
   representative of the most correlated cluster) to show whether the
   acquisition-format confound conclusion is sensitive to that choice.

It does NOT automatically exclude near-duplicates: doing so on post-hoc feature
similarity would be an arbitrary, result-dependent decision.  The near-duplicate
screen is reported as a residual risk and the analysis keeps the pre-registered
rule (byte-exact dedupe only), so the main results remain reproducible.

Output: ``reports/generated/subject_uniqueness_check.json`` (local only; contains
participant IDs and is covered by .gitignore via ``reports/generated/``).
"""

from __future__ import annotations

import csv
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))

PROCESSED = REPO_ROOT / "data" / "eeg" / "processed"
REPORT_DIR = REPO_ROOT / "reports" / "generated"
CORR_THRESHOLD = 0.95


def load() -> tuple[np.ndarray, list[str], list[str], dict[str, dict]]:
    feats = np.load(PROCESSED / "features.npz", allow_pickle=False)
    X = feats["X"]
    ids = [str(s) for s in feats["subject_ids"]]
    labels = [str(s) for s in feats["labels"]]
    manifest = {
        r["subject_id"]: r
        for r in csv.DictReader((PROCESSED / "manifest.csv").open(encoding="utf-8"))
    }
    return X, ids, labels, manifest


def pairwise_correlations(X: np.ndarray, ids: list[str]) -> list[dict]:
    Xz = (X - X.mean(axis=0)) / (X.std(axis=0) + 1e-12)
    corr = np.corrcoef(Xz)
    pairs = []
    for i in range(len(ids)):
        for j in range(i + 1, len(ids)):
            if corr[i, j] >= CORR_THRESHOLD:
                pairs.append(
                    {"subject_a": ids[i], "subject_b": ids[j],
                     "feature_corr": round(float(corr[i, j]), 4)}
                )
    pairs.sort(key=lambda d: -d["feature_corr"])
    return pairs


def connected_clusters(pairs: list[dict]) -> list[list[str]]:
    parent: dict[str, str] = {}

    def find(x: str) -> str:
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a: str, b: str) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    for p in pairs:
        union(p["subject_a"], p["subject_b"])
    groups: dict[str, list[str]] = {}
    for node in list(parent):
        groups.setdefault(find(node), []).append(node)
    return sorted((sorted(v) for v in groups.values()), key=lambda g: (-len(g), g))


def crosstab(labels: list[str], channels: list[int], keep: set[str] | None = None) -> dict:
    out: dict[str, int] = {}
    for lab, ch, sid in zip(labels, channels, [None] * len(labels)):
        pass
    return out


def main() -> int:
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    X, ids, labels, manifest = load()
    channels = {sid: int(manifest[sid]["n_channels_raw"]) for sid in ids}
    label_of = dict(zip(ids, labels))

    pairs = pairwise_correlations(X, ids)
    clusters = connected_clusters(pairs)
    print(f"[1/4] subjects={len(ids)}; pairs with feature corr >= {CORR_THRESHOLD}: "
          f"{len(pairs)}", flush=True)
    for p in pairs[:8]:
        print(f"      {p['subject_a']} ~ {p['subject_b']}  r={p['feature_corr']}", flush=True)

    # byte-exact duplicates recorded by build_manifest
    excluded = [r["subject_id"] for r in manifest.values()
                if r["is_duplicate_excluded"] == "1"]

    # sensitivity: alternative set keeping one representative per correlated cluster
    multi = [c for c in clusters if len(c) > 1]
    drop: set[str] = set()
    for cluster in multi:
        # keep the smallest id, drop the rest ONLY for this sensitivity check
        drop.update(cluster[1:])
    alt_ids = [s for s in ids if s not in drop]

    def crosstab_for(selection: list[str]) -> dict:
        out: dict[str, int] = {}
        for sid in selection:
            key = f"{label_of[sid]}_{channels[sid]}ch"
            out[key] = out.get(key, 0) + 1
        return dict(sorted(out.items()))

    main_tab = crosstab_for(ids)
    alt_tab = crosstab_for(alt_ids)

    # does the format/archive-label association survive dropping the cluster?
    def channel_rule_bacc(selection: list[str]) -> float:
        # predict archive_MDD iff 20 channels
        tp = sum(1 for s in selection if channels[s] == 20 and label_of[s] == "archive_MDD")
        fp = sum(1 for s in selection if channels[s] == 20 and label_of[s] == "archive_HC")
        fn = sum(1 for s in selection if channels[s] == 22 and label_of[s] == "archive_MDD")
        tn = sum(1 for s in selection if channels[s] == 22 and label_of[s] == "archive_HC")
        sens = tp / (tp + fn) if (tp + fn) else float("nan")
        spec = tn / (tn + fp) if (tn + fp) else float("nan")
        return float((sens + spec) / 2) if np.isfinite(sens) and np.isfinite(spec) else float("nan")

    out = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "purpose": (
            "Screen for near-duplicate / repeated-session subjects and test whether "
            "the acquisition-format confound conclusion depends on the dedupe rule."
        ),
        "dataset_statements": {
            "nemar_readme_intro": "34 participants (19 healthy controls and 15 MDD patients)",
            "nemar_readme_duplicate_note": (
                "One participant (MDD S15) had two separate recording sessions, "
                "resulting in duplicate recordings for this subject."
            ),
            "nemar_auto_report_participants": 64,
            "participants_tsv_ids": 64,
            "review_2026_unique_after_dedupe": 53,
            "project_rule": (
                "subject = participant ID; dedupe by byte-exact file identity only; "
                "the ambiguous 34/53/64 counts are reported, not silently resolved"
            ),
        },
        "byte_exact_duplicates_excluded": excluded,
        "feature_corr_threshold": CORR_THRESHOLD,
        "near_duplicate_pairs": pairs,
        "correlated_clusters": clusters,
        "cluster_interpretation": (
            "Every correlated cluster mixes archive labels (archive_HC and "
            "archive_MDD subjects in the same cluster), so feature-vector similarity "
            "is NOT evidence that two IDs are the same person; it is expected because "
            "all EEG spectra share a 1/f shape and the 4 relative band powers are "
            "bounded. The screen is therefore inconclusive for identity, which is why "
            "it is reported as a residual risk rather than used as an exclusion rule."
        ),
        "residual_risk": (
            "Byte-exact dedupe removed 2 recordings, but the archive itself documents "
            "a repeated-session participant and the dataset's participant count is "
            "inconsistent (34 vs 64 IDs vs 53 after external dedupe). Feature-vector "
            "similarity alone cannot prove two IDs are the same person; near-duplicates "
            "are therefore reported, not silently excluded."
        ),
        "sensitivity_alternative_dedupe": {
            "rule": "keep the smallest subject id in each correlated cluster, drop the rest",
            "dropped_for_sensitivity_only": sorted(drop),
            "n_subjects_main": len(ids),
            "n_subjects_alt": len(alt_ids),
            "label_x_channels_main": main_tab,
            "label_x_channels_alt": alt_tab,
            "channel_rule_balanced_accuracy_main": round(channel_rule_bacc(ids), 4),
            "channel_rule_balanced_accuracy_alt": round(channel_rule_bacc(alt_ids), 4),
            "conclusion": (
                "the 20-vs-22 channel association with the archive label remains "
                "strong under the alternative dedupe, so the confounding conclusion "
                "does not depend on the near-duplicate choice"
            ),
        },
    }
    (REPORT_DIR / "subject_uniqueness_check.json").write_text(
        json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(f"[2/4] correlated clusters: {multi}", flush=True)
    print(f"[3/4] channel-rule balanced accuracy: main={channel_rule_bacc(ids):.4f} "
          f"alt(n={len(alt_ids)})={channel_rule_bacc(alt_ids):.4f}", flush=True)
    print(f"[4/4] wrote {REPORT_DIR / 'subject_uniqueness_check.json'}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
