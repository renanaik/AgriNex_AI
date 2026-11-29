"""
AgriNex Real-World Soil Imagery Acquisition, Manual Review & Curation Workflow.

Directory Structure:
backend/dataset/
    staging/          <- Place newly downloaded candidate images here for manual review
    review_queue.csv  <- Reviewer assigns soil_class, source, licence, attribution, verification_status
    raw/              <- Verified real photos organized by the 7 soil classes
    processed/        <- OpenCV-preprocessed copies (gentle LAB L-channel CLAHE, no WB)
    train/            <- Leak-free training split (grouped by source_group / source_url)
    validation/       <- Leak-free validation split
    test/             <- Leak-free test split
    metadata.csv      <- Complete provenance, licence, attribution, SHA-256 & dhash registry
    dataset_summary.json <- Counts by class, source, licence, split & real-vs-unverified
"""

import argparse
import csv
import hashlib
import json
import logging
import os
import shutil
from collections import Counter
from datetime import date
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from PIL import Image, UnidentifiedImageError

from preprocessing import PreprocessingConfig, preprocess_soil_image
from soil_classifier import classifier_service

logger = logging.getLogger(__name__)

VALID_SOIL_CLASSES = [
    "Alluvial_Soil",
    "Arid_Soil",
    "Black_Soil",
    "Laterite_Soil",
    "Mountain_Soil",
    "Red_Soil",
    "Yellow_Soil",
]

METADATA_FIELDS = [
    "image_filename",
    "soil_class",
    "source_name",
    "source_url",
    "licence",
    "attribution",
    "commercial_use_permitted",
    "is_real_photo",
    "collection_date",
    "verification_status",
    "source_group",
    "split",
    "sha256",
    "dhash",
]

REVIEW_QUEUE_FIELDS = [
    "image_filename",
    "soil_class",
    "source_name",
    "source_url",
    "licence",
    "attribution",
    "commercial_use_permitted",
    "is_real_photo",
    "collection_date",
    "verification_status",
    "source_group",
    "sha256",
    "dhash",
    "quality_note",
]

ALLOWED_EXTS = {".jpg", ".jpeg", ".png", ".webp"}


def init_dataset_structure(dataset_root: str) -> Dict[str, str]:
    """Create the standardized dataset folder hierarchy and metadata files if missing."""
    subdirs = ["staging", "raw", "processed", "train", "validation", "test"]
    paths: Dict[str, str] = {"root": dataset_root}
    for sub in subdirs:
        sub_path = os.path.join(dataset_root, sub)
        os.makedirs(sub_path, exist_ok=True)
        paths[sub] = sub_path
        if sub != "staging":
            for cls_name in VALID_SOIL_CLASSES:
                os.makedirs(os.path.join(sub_path, cls_name), exist_ok=True)

    meta_path = os.path.join(dataset_root, "metadata.csv")
    if not os.path.exists(meta_path):
        with open(meta_path, "w", newline="", encoding="utf-8") as f:
            csv.DictWriter(f, fieldnames=METADATA_FIELDS).writeheader()
    paths["metadata_csv"] = meta_path

    queue_path = os.path.join(dataset_root, "review_queue.csv")
    if not os.path.exists(queue_path):
        with open(queue_path, "w", newline="", encoding="utf-8") as f:
            csv.DictWriter(f, fieldnames=REVIEW_QUEUE_FIELDS).writeheader()
    paths["review_queue_csv"] = queue_path
    paths["summary_json"] = os.path.join(dataset_root, "dataset_summary.json")
    return paths


def compute_sha256(file_path: str) -> str:
    h = hashlib.sha256()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()


def compute_dhash(image: Image.Image, hash_size: int = 8) -> str:
    """Compute a 64-bit difference hash (dhash) to detect near-duplicate soil photographs."""
    gray = image.convert("L").resize((hash_size + 1, hash_size), Image.Resampling.LANCZOS)
    arr = np.asarray(gray, dtype=np.int16)
    diff = arr[:, 1:] > arr[:, :-1]
    bits = "".join("1" if v else "0" for v in diff.flatten())
    return f"{int(bits, 2):016x}"


def hamming_distance_hex(h1: str, h2: str) -> int:
    return bin(int(h1, 16) ^ int(h2, 16)).count("1")


def validate_candidate_image(
    file_path: str,
    min_dim: int = 64,
    check_quality: bool = True,
) -> Tuple[bool, str, Optional[Image.Image]]:
    """
    Validate that a candidate image is non-corrupt, meets minimum resolution,
    and passes blur/exposure quality checks.
    """
    ext = os.path.splitext(file_path)[1].lower()
    if ext not in ALLOWED_EXTS:
        return False, f"Unsupported extension: {ext}", None

    try:
        with Image.open(file_path) as img:
            img.verify()
        img = Image.open(file_path).convert("RGB")
    except (UnidentifiedImageError, Exception) as exc:
        return False, f"Corrupted or unreadable image: {exc}", None

    if img.width < min_dim or img.height < min_dim:
        return False, f"Resolution {img.width}x{img.height} below minimum {min_dim}x{min_dim}", None

    if check_quality:
        q = classifier_service.assess_image_quality(img)
        if not q["is_usable"]:
            return False, f"Quality rejected: {q['warning']}", None

    return True, "quality_ok", img


def prepare_review_queue(dataset_root: str, check_quality: bool = True) -> Dict[str, Any]:
    """
    Scan `dataset_root/staging/` and generate `review_queue.csv` for manual human review.
    Never silently assigns a soil class or marks an image as verified.
    """
    paths = init_dataset_structure(dataset_root)
    staging_dir = paths["staging"]
    rows: List[Dict[str, str]] = []
    rejected: List[Dict[str, str]] = []

    for fname in sorted(os.listdir(staging_dir)):
        fpath = os.path.join(staging_dir, fname)
        if not os.path.isfile(fpath):
            continue
        ok, note, pil_img = validate_candidate_image(fpath, check_quality=check_quality)
        if not ok or pil_img is None:
            rejected.append({"image_filename": fname, "reason": note})
            continue
        rows.append({
            "image_filename": fname,
            "soil_class": "",  # Reviewer must explicitly assign one of VALID_SOIL_CLASSES
            "source_name": "",
            "source_url": "",
            "licence": "",
            "attribution": "",
            "commercial_use_permitted": "",
            "is_real_photo": "true",
            "collection_date": str(date.today()),
            "verification_status": "pending_manual_review",
            "source_group": "",
            "sha256": compute_sha256(fpath),
            "dhash": compute_dhash(pil_img),
            "quality_note": note,
        })

    with open(paths["review_queue_csv"], "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=REVIEW_QUEUE_FIELDS)
        writer.writeheader()
        writer.writerows(rows)

    return {
        "review_queue_csv": paths["review_queue_csv"],
        "pending_review_count": len(rows),
        "rejected_count": len(rejected),
        "rejected": rejected,
    }


def ingest_reviewed_queue(dataset_root: str) -> Dict[str, Any]:
    """
    Move manually verified rows from `review_queue.csv` & `staging/` into `raw/<soil_class>/`
    and update `sources_manifest.json`. Skips uncertain, unlabelled, or unclear-licence entries.
    """
    paths = init_dataset_structure(dataset_root)
    manifest_path = os.path.join(dataset_root, "sources_manifest.json")
    manifest: Dict[str, Dict[str, Any]] = {}
    if os.path.exists(manifest_path):
        with open(manifest_path, "r", encoding="utf-8") as mf:
            manifest = json.load(mf)

    ingested = 0
    skipped: List[Dict[str, str]] = []

    with open(paths["review_queue_csv"], "r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            fname = row.get("image_filename", "").strip()
            cls_name = row.get("soil_class", "").strip()
            vstatus = row.get("verification_status", "").strip()
            licence = row.get("licence", "").strip()
            src_path = os.path.join(paths["staging"], fname)

            if vstatus != "verified_real":
                skipped.append({"image_filename": fname, "reason": f"verification_status='{vstatus}' != 'verified_real'"})
                continue
            if cls_name not in VALID_SOIL_CLASSES:
                skipped.append({"image_filename": fname, "reason": f"Invalid or unassigned soil_class='{cls_name}'"})
                continue
            if not licence or licence.lower() in ("unknown", "unclear", "none"):
                skipped.append({"image_filename": fname, "reason": "Missing or unclear licence"})
                continue
            if not os.path.isfile(src_path):
                skipped.append({"image_filename": fname, "reason": "Staging file not found"})
                continue

            dest = os.path.join(paths["raw"], cls_name, fname)
            shutil.move(src_path, dest)
            manifest[fname] = {
                "source_name": row.get("source_name", "").strip(),
                "source_url": row.get("source_url", "").strip(),
                "licence": licence,
                "attribution": row.get("attribution", "").strip(),
                "commercial_use_permitted": row.get("commercial_use_permitted", "").strip() or "unknown",
                "is_real_photo": str(row.get("is_real_photo", "true")).lower() == "true",
                "collection_date": row.get("collection_date", "").strip() or str(date.today()),
                "verification_status": "verified_real",
                "source_group": row.get("source_group", "").strip(),
            }
            ingested += 1

    with open(manifest_path, "w", encoding="utf-8") as mf:
        json.dump(manifest, mf, indent=2)

    return {"ingested_count": ingested, "skipped_count": len(skipped), "skipped": skipped, "manifest_path": manifest_path}


def _is_verified_real(src_info: Dict[str, Any]) -> Tuple[bool, str]:
    vstatus = str(src_info.get("verification_status", "")).strip()
    is_real = src_info.get("is_real_photo", False)
    licence = str(src_info.get("licence", "")).strip()
    if vstatus != "verified_real":
        return False, f"Not verified real photograph (verification_status='{vstatus or 'missing'}')"
    if not is_real:
        return False, "Marked as synthetic or non-real (is_real_photo=False)"
    if not licence or licence.lower() in ("unknown", "unclear", "verify before redistribution"):
        return False, f"Missing or unclear licence ('{licence}')"
    return True, "ok"


def generate_dataset_summary(
    rows: List[Dict[str, str]],
    rejected: List[Dict[str, str]],
    summary_path: str,
) -> Dict[str, Any]:
    """Generate counts per class, source, licence, split, and real-vs-unverified breakdown."""
    by_class = Counter(r["soil_class"] for r in rows)
    by_source = Counter(r["source_name"] for r in rows)
    by_licence = Counter(r["licence"] for r in rows)
    by_split = Counter(r["split"] for r in rows)
    real_count = sum(1 for r in rows if str(r.get("is_real_photo")).lower() == "true" and r.get("verification_status") == "verified_real")
    unverified_count = len(rows) - real_count

    summary = {
        "total_curated_images": len(rows),
        "verified_real_photographs": real_count,
        "unverified_or_synthetic_in_curated": unverified_count,
        "rejected_count": len(rejected),
        "counts_by_class": {c: by_class.get(c, 0) for c in VALID_SOIL_CLASSES},
        "counts_by_source": dict(by_source),
        "counts_by_licence": dict(by_licence),
        "counts_by_split": {"train": by_split.get("train", 0), "validation": by_split.get("validation", 0), "test": by_split.get("test", 0)},
        "rejected": rejected,
    }
    with open(summary_path, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    return summary


def curate_dataset(
    dataset_root: str,
    sources_manifest: Optional[Dict[str, Dict[str, Any]]] = None,
    preprocess_cfg: Optional[PreprocessingConfig] = None,
    train_ratio: float = 0.70,
    val_ratio: float = 0.15,
    seed: int = 42,
    check_quality: bool = True,
    require_verified_real: bool = True,
) -> Dict[str, Any]:
    """
    Curate images placed in `dataset_root/raw/<soil_class>/`:
    1. Validate integrity, resolution, and visual quality.
    2. Enforce verified-real & clear-licence checks when `require_verified_real=True`.
    3. Deduplicate exact (SHA-256) and near-duplicate (dhash <= 4) images.
    4. Save OpenCV-preprocessed copies into `processed/<soil_class>/`.
    5. Group by `source_group` / `source_url` to prevent data leakage across `train/validation/test`.
    6. Write `metadata.csv` and `dataset_summary.json`.
    """
    paths = init_dataset_structure(dataset_root)
    manifest = sources_manifest or {}
    if not manifest:
        auto_manifest = os.path.join(dataset_root, "sources_manifest.json")
        if os.path.exists(auto_manifest):
            with open(auto_manifest, "r", encoding="utf-8") as mf:
                manifest = json.load(mf)

    cfg = preprocess_cfg or PreprocessingConfig(enable_color_correction=True, enable_white_balance=False, clahe_clip_limit=1.0)

    seen_sha = set()
    seen_dhashes: List[str] = []
    accepted: List[Dict[str, Any]] = []
    rejected: List[Dict[str, str]] = []

    for cls_name in VALID_SOIL_CLASSES:
        raw_cls_dir = os.path.join(paths["raw"], cls_name)
        if not os.path.isdir(raw_cls_dir):
            continue

        for fname in sorted(os.listdir(raw_cls_dir)):
            fpath = os.path.join(raw_cls_dir, fname)
            if not os.path.isfile(fpath):
                continue

            src_info = manifest.get(fname, {})
            if require_verified_real:
                ok_real, real_reason = _is_verified_real(src_info)
                if not ok_real:
                    rejected.append({"image_filename": fname, "soil_class": cls_name, "reason": real_reason})
                    continue

            ok, reason, pil_img = validate_candidate_image(fpath, check_quality=check_quality)
            if not ok or pil_img is None:
                rejected.append({"image_filename": fname, "soil_class": cls_name, "reason": reason})
                continue

            sha = compute_sha256(fpath)
            if sha in seen_sha:
                rejected.append({"image_filename": fname, "soil_class": cls_name, "reason": "Exact duplicate (SHA-256)"})
                continue

            dh = compute_dhash(pil_img)
            if any(hamming_distance_hex(dh, prev) <= 4 for prev in seen_dhashes):
                rejected.append({"image_filename": fname, "soil_class": cls_name, "reason": "Near-duplicate (dhash <= 4)"})
                continue

            seen_sha.add(sha)
            seen_dhashes.append(dh)

            s_url = str(src_info.get("source_url", "")).strip()
            s_group = str(src_info.get("source_group", "")).strip() or s_url or fname

            accepted.append({
                "image_filename": fname,
                "soil_class": cls_name,
                "source_name": src_info.get("source_name", "Unverified Local Source"),
                "source_url": s_url,
                "licence": src_info.get("licence", "Unclear"),
                "attribution": src_info.get("attribution", ""),
                "commercial_use_permitted": src_info.get("commercial_use_permitted", "unknown"),
                "is_real_photo": str(bool(src_info.get("is_real_photo", False))).lower(),
                "collection_date": src_info.get("collection_date", str(date.today())),
                "verification_status": src_info.get("verification_status", "unverified"),
                "source_group": s_group,
                "sha256": sha,
                "dhash": dh,
                "_src_path": fpath,
            })

    # Leak-free grouped split per soil class
    rng = np.random.default_rng(seed)
    rows_for_csv: List[Dict[str, str]] = []

    for cls_name in VALID_SOIL_CLASSES:
        cls_items = [item for item in accepted if item["soil_class"] == cls_name]
        if not cls_items:
            continue

        groups: Dict[str, List[Dict[str, Any]]] = {}
        for item in cls_items:
            groups.setdefault(item["source_group"], []).append(item)

        group_keys = list(groups.keys())
        rng.shuffle(group_keys)

        n_groups = len(group_keys)
        if n_groups >= 3:
            n_train = min(n_groups - 2, max(1, int(round(n_groups * train_ratio))))
            n_val = min(n_groups - 1 - n_train, max(1, int(round(n_groups * val_ratio))))
        else:
            n_train = n_groups
            n_val = 0

        for idx, gk in enumerate(group_keys):
            if idx < n_train:
                split_name = "train"
            elif idx < n_train + n_val:
                split_name = "validation"
            else:
                split_name = "test"

            for item in groups[gk]:
                src_path = item["_src_path"]
                with Image.open(src_path) as pimg:
                    proc_img, _ = preprocess_soil_image(pimg, config=cfg, is_training=False)
                proc_img.save(os.path.join(paths["processed"], cls_name, item["image_filename"]))
                shutil.copy2(src_path, os.path.join(paths[split_name], cls_name, item["image_filename"]))

                row = {k: str(item[k]) for k in METADATA_FIELDS if k != "split"}
                row["split"] = split_name
                rows_for_csv.append(row)

    with open(paths["metadata_csv"], "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=METADATA_FIELDS)
        writer.writeheader()
        writer.writerows(rows_for_csv)

    summary = generate_dataset_summary(rows_for_csv, rejected, paths["summary_json"])
    summary["dataset_root"] = dataset_root
    summary["metadata_csv"] = paths["metadata_csv"]
    summary["summary_json"] = paths["summary_json"]
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="AgriNex Real-World Soil Dataset Acquisition & Curation.")
    parser.add_argument(
        "--dataset-root",
        default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "dataset"),
        help="Root directory for dataset/",
    )
    parser.add_argument("--action", choices=["prepare-review", "ingest-review", "curate"], default="curate")
    parser.add_argument("--manifest", default=None, help="Optional JSON file mapping filename -> source/licence metadata")
    parser.add_argument("--no-quality-check", action="store_true", help="Skip blur/brightness quality check")
    parser.add_argument("--allow-unverified", action="store_true", help="Allow unverified/synthetic files (for dry runs only)")
    args = parser.parse_args()

    if args.action == "prepare-review":
        out = prepare_review_queue(args.dataset_root, check_quality=not args.no_quality_check)
    elif args.action == "ingest-review":
        out = ingest_reviewed_queue(args.dataset_root)
    else:
        manifest_data = None
        if args.manifest and os.path.exists(args.manifest):
            with open(args.manifest, "r", encoding="utf-8") as mf:
                manifest_data = json.load(mf)
        out = curate_dataset(
            dataset_root=args.dataset_root,
            sources_manifest=manifest_data,
            check_quality=not args.no_quality_check,
            require_verified_real=not args.allow_unverified,
        )
    print(json.dumps(out, indent=2))
