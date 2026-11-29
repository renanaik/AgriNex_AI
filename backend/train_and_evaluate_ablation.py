"""
AgriNex Configurable MobileNetV3-Small Training & 4-Way OpenCV Ablation Evaluation.

Compares on the exact same held-out test set:
1. Existing preprocessing and training (baseline)
2. OpenCV color correction (LAB CLAHE + conservative white balance)
3. Color correction + GrabCut background removal
4. Complete preprocessing + feature-preserving training augmentation

Saves experimental checkpoints under `backend/models/experiments/` and NEVER
overwrites `backend/models/soil_model.pth`.
"""

import json
import logging
import os
import random
from typing import Dict, List, Tuple, Any

import numpy as np
import torch
import torch.nn as nn
from PIL import Image
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    precision_recall_fscore_support,
)
from torch.utils.data import DataLoader, Dataset
from torchvision import transforms
from torchvision.models import MobileNet_V3_Small_Weights, mobilenet_v3_small

from preprocessing import PreprocessingConfig, preprocess_soil_image

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
EXPERIMENTS_DIR = os.path.join(CURRENT_DIR, "models", "experiments")
os.makedirs(EXPERIMENTS_DIR, exist_ok=True)

CLASS_NAMES = [
    "Alluvial_Soil",
    "Arid_Soil",
    "Black_Soil",
    "Laterite_Soil",
    "Mountain_Soil",
    "Red_Soil",
    "Yellow_Soil",
]
CLASS_TO_IDX = {name: i for i, name in enumerate(CLASS_NAMES)}
IMAGENET_MEAN = [0.485, 0.456, 0.406]
IMAGENET_STD = [0.229, 0.224, 0.225]


def set_seed(seed: int = 42):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)


class SoilSampleDataset(Dataset):
    """Dataset wrapper applying OpenCV preprocessing + standard MobileNetV3 tensor transform."""

    def __init__(
        self,
        samples: List[Tuple[str, int]],
        prep_config: PreprocessingConfig,
        is_training: bool = False,
    ):
        self.samples = samples
        self.prep_config = prep_config
        self.is_training = is_training
        self.tensor_transform = transforms.Compose([
            transforms.Resize(256),
            transforms.CenterCrop(224),
            transforms.ToTensor(),
            transforms.Normalize(mean=IMAGENET_MEAN, std=IMAGENET_STD),
        ])

    def __len__(self) -> int:
        return len(self.samples)

    def __getitem__(self, idx: int):
        path, label = self.samples[idx]
        with Image.open(path) as img:
            rgb_pil, _ = preprocess_soil_image(
                img.convert("RGB"),
                config=self.prep_config,
                is_training=self.is_training,
            )
        return self.tensor_transform(rgb_pil), label


def _collect_from_split_dir(split_dir: str) -> List[Tuple[str, int]]:
    items: List[Tuple[str, int]] = []
    if not os.path.isdir(split_dir):
        return items
    for cls_name in CLASS_NAMES:
        cls_dir = os.path.join(split_dir, cls_name)
        if not os.path.isdir(cls_dir):
            continue
        for fname in sorted(os.listdir(cls_dir)):
            if fname.lower().endswith((".jpg", ".jpeg", ".png", ".webp")):
                items.append((os.path.join(cls_dir, fname), CLASS_TO_IDX[cls_name]))
    return items


def load_splits() -> Tuple[List[Tuple[str, int]], List[Tuple[str, int]], List[Tuple[str, int]], str]:
    """
    Use `backend/dataset/{train,validation,test}` if populated; otherwise fall back
    to a deterministic leak-free 3/1/1 per-class split of `backend/test_dataset/`.
    """
    curated_root = os.path.join(CURRENT_DIR, "dataset")
    tr = _collect_from_split_dir(os.path.join(curated_root, "train"))
    va = _collect_from_split_dir(os.path.join(curated_root, "validation"))
    te = _collect_from_split_dir(os.path.join(curated_root, "test"))
    if tr and va and te:
        return tr, va, te, "backend/dataset (curated)"

    fallback_root = os.path.join(CURRENT_DIR, "test_dataset")
    train_items, val_items, test_items = [], [], []
    for cls_name in CLASS_NAMES:
        cls_dir = os.path.join(fallback_root, cls_name)
        files = sorted(
            os.path.join(cls_dir, f)
            for f in os.listdir(cls_dir)
            if f.lower().endswith((".jpg", ".jpeg", ".png", ".webp"))
        )
        label = CLASS_TO_IDX[cls_name]
        # Deterministic 3 train / 1 val / 1 test per class
        for fpath in files[:3]:
            train_items.append((fpath, label))
        for fpath in files[3:4]:
            val_items.append((fpath, label))
        for fpath in files[4:]:
            test_items.append((fpath, label))

    return train_items, val_items, test_items, "backend/test_dataset (3/1/1 per-class split)"


def build_mobilenetv3(num_classes: int = 7) -> nn.Module:
    try:
        model = mobilenet_v3_small(weights=MobileNet_V3_Small_Weights.DEFAULT)
    except Exception:
        # Offline fallback if pretrained weights are not cached
        model = mobilenet_v3_small(weights=None)
    # Freeze early feature blocks, fine-tune deeper blocks + classifier head
    for param in model.features[:8].parameters():
        param.requires_grad = False
    in_features = model.classifier[3].in_features
    model.classifier[3] = nn.Linear(in_features, num_classes)
    return model


def evaluate_model(
    model: nn.Module,
    loader: DataLoader,
    criterion: nn.Module,
    device: torch.device,
) -> Dict[str, Any]:
    model.eval()
    total_loss = 0.0
    y_true: List[int] = []
    y_pred: List[int] = []

    with torch.no_grad():
        for inputs, labels in loader:
            inputs, labels = inputs.to(device), labels.to(device)
            outputs = model(inputs)
            loss = criterion(outputs, labels)
            total_loss += float(loss.item()) * inputs.size(0)
            preds = outputs.argmax(dim=1)
            y_true.extend(labels.cpu().tolist())
            y_pred.extend(preds.cpu().tolist())

    n = max(1, len(y_true))
    acc = float(accuracy_score(y_true, y_pred))
    prec, rec, f1, _ = precision_recall_fscore_support(
        y_true, y_pred, average="macro", zero_division=0
    )
    cm = confusion_matrix(y_true, y_pred, labels=list(range(len(CLASS_NAMES)))).tolist()
    cls_rep = classification_report(
        y_true,
        y_pred,
        labels=list(range(len(CLASS_NAMES))),
        target_names=CLASS_NAMES,
        output_dict=True,
        zero_division=0,
    )
    per_class = {
        cls_name: {
            "precision": round(float(cls_rep[cls_name]["precision"]), 4),
            "recall": round(float(cls_rep[cls_name]["recall"]), 4),
            "f1_score": round(float(cls_rep[cls_name]["f1-score"]), 4),
            "support": int(cls_rep[cls_name]["support"]),
        }
        for cls_name in CLASS_NAMES
    }

    return {
        "loss": round(total_loss / n, 4),
        "accuracy": round(acc, 4),
        "macro_precision": round(float(prec), 4),
        "macro_recall": round(float(rec), 4),
        "macro_f1": round(float(f1), 4),
        "confusion_matrix": cm,
        "per_class": per_class,
    }


def run_experiment(
    name: str,
    prep_config: PreprocessingConfig,
    train_samples: List[Tuple[str, int]],
    val_samples: List[Tuple[str, int]],
    test_samples: List[Tuple[str, int]],
    epochs: int = 8,
    batch_size: int = 8,
    lr: float = 1e-3,
    seed: int = 42,
) -> Dict[str, Any]:
    set_seed(seed)
    device = torch.device("mps" if torch.backends.mps.is_available() else "cpu")

    train_ds = SoilSampleDataset(train_samples, prep_config, is_training=True)
    # Never apply augmentation to validation or test splits
    eval_cfg = PreprocessingConfig(
        enable_color_correction=prep_config.enable_color_correction,
        enable_white_balance=prep_config.enable_white_balance,
        white_balance_strength=prep_config.white_balance_strength,
        clahe_clip_limit=prep_config.clahe_clip_limit,
        clahe_tile_grid=prep_config.clahe_tile_grid,
        enable_background_removal=prep_config.enable_background_removal,
        enable_augmentation=False,
    )
    val_ds = SoilSampleDataset(val_samples, eval_cfg, is_training=False)
    test_ds = SoilSampleDataset(test_samples, eval_cfg, is_training=False)

    train_loader = DataLoader(train_ds, batch_size=batch_size, shuffle=True)
    val_loader = DataLoader(val_ds, batch_size=batch_size, shuffle=False)
    test_loader = DataLoader(test_ds, batch_size=batch_size, shuffle=False)

    model = build_mobilenetv3(len(CLASS_NAMES)).to(device)
    criterion = nn.CrossEntropyLoss()
    optimizer = torch.optim.AdamW(filter(lambda p: p.requires_grad, model.parameters()), lr=lr, weight_decay=1e-4)

    final_train_loss = 0.0
    final_val_metrics: Dict[str, Any] = {}

    for _ in range(epochs):
        model.train()
        running_loss = 0.0
        for inputs, labels in train_loader:
            inputs, labels = inputs.to(device), labels.to(device)
            optimizer.zero_grad()
            outputs = model(inputs)
            loss = criterion(outputs, labels)
            loss.backward()
            optimizer.step()
            running_loss += float(loss.item()) * inputs.size(0)
        final_train_loss = running_loss / max(1, len(train_ds))
        final_val_metrics = evaluate_model(model, val_loader, criterion, device)

    test_metrics = evaluate_model(model, test_loader, criterion, device)

    # Save experimental checkpoint (never overwrites production soil_model.pth)
    ckpt_path = os.path.join(EXPERIMENTS_DIR, f"{name}.pth")
    torch.save({
        "model_state_dict": model.state_dict(),
        "class_names": CLASS_NAMES,
        "class_to_idx": CLASS_TO_IDX,
        "num_classes": len(CLASS_NAMES),
        "image_size": 224,
        "mean": IMAGENET_MEAN,
        "std": IMAGENET_STD,
        "architecture": "MobileNetV3-Small",
        "experiment_name": name,
    }, ckpt_path)

    return {
        "experiment": name,
        "train_loss": round(final_train_loss, 4),
        "val_loss": final_val_metrics.get("loss"),
        "val_accuracy": final_val_metrics.get("accuracy"),
        "test_metrics": test_metrics,
        "checkpoint": ckpt_path,
    }


def run_all_ablations(epochs: int = 8) -> Dict[str, Any]:
    train_s, val_s, test_s, source_desc = load_splits()
    logger.info(f"Loaded dataset from {source_desc}: train={len(train_s)}, val={len(val_s)}, test={len(test_s)}")

    configs = [
        (
            "1_baseline_existing",
            PreprocessingConfig(
                enable_color_correction=False,
                enable_background_removal=False,
                enable_augmentation=False,
            ),
        ),
        (
            "2_color_correction",
            PreprocessingConfig(
                enable_color_correction=True,
                enable_white_balance=True,
                enable_background_removal=False,
                enable_augmentation=False,
            ),
        ),
        (
            "3_color_plus_bg_removal",
            PreprocessingConfig(
                enable_color_correction=True,
                enable_white_balance=True,
                enable_background_removal=True,
                enable_augmentation=False,
            ),
        ),
        (
            "4_full_pipeline_augmented",
            PreprocessingConfig(
                enable_color_correction=True,
                enable_white_balance=True,
                enable_background_removal=True,
                enable_augmentation=True,
            ),
        ),
    ]

    results = []
    for name, cfg in configs:
        logger.info(f"Running experiment: {name}")
        res = run_experiment(name, cfg, train_s, val_s, test_s, epochs=epochs)
        results.append(res)
        tm = res["test_metrics"]
        logger.info(
            f"  {name} -> train_loss={res['train_loss']}, val_loss={res['val_loss']}, "
            f"test_acc={tm['accuracy']}, macro_f1={tm['macro_f1']}"
        )

    report = {
        "dataset_source": source_desc,
        "split_counts": {"train": len(train_s), "validation": len(val_s), "test": len(test_s)},
        "epochs": epochs,
        "experiments": results,
    }
    report_path = os.path.join(CURRENT_DIR, "ablation_evaluation_report.json")
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
    return report


if __name__ == "__main__":
    run_all_ablations(epochs=8)
