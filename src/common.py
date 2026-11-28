"""Shared helpers: config, seeds and the results log used by every member."""
import csv
import os
import random
import time

import numpy as np
import yaml

LOG = "results/log.csv"
FIELDS = ["time", "member", "variant", "language", "seed", "split", "metric", "value"]


def load_cfg(path="configs/config.yaml"):
    with open(path, encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    # Lets you point to another data folder without editing the file.
    cfg["data_dir"] = os.environ.get("PARPARSEME_DATA_DIR", cfg["data_dir"])
    return cfg


def load_seeds(path="configs/seeds.yaml"):
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def set_seed(seed: int):
    random.seed(seed)
    np.random.seed(seed)
    try:  # torch is only needed by the model code, so import it lazily
        import torch
        torch.manual_seed(seed)
        torch.cuda.manual_seed_all(seed)
    except ImportError:
        pass


def log_result(member, variant, language, seed, split, metric, value):
    """Append one row to results/log.csv. Every number in the paper must be a row here."""
    os.makedirs(os.path.dirname(LOG), exist_ok=True)
    new = not os.path.exists(LOG)
    with open(LOG, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        if new:
            w.writeheader()
        w.writerow(dict(time=time.strftime("%Y-%m-%d %H:%M"), member=member, variant=variant,
                        language=language, seed=seed, split=split, metric=metric, value=value))
