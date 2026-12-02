"""Makine konfigurasyonunu JSON dosyasindan yukler."""
import json
import os

DEFAULT_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)),
                            "config", "machine.json")


def load_config(path=None):
    with open(path or DEFAULT_PATH, "r", encoding="utf-8") as f:
        cfg = json.load(f)
    return {k: v for k, v in cfg.items() if not k.startswith("_")}
