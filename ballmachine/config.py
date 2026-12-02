"""Makine konfigurasyonunu JSON dosyasindan yukler."""
import json
import os

DEFAULT_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)),
                            "config", "machine.json")


def load_config(path=None):
    with open(path or DEFAULT_PATH, "r", encoding="utf-8") as f:
        cfg = json.load(f)
    return _strip(cfg)


def _strip(obj):
    """'_' ile baslayan aciklama anahtarlarini atar."""
    if isinstance(obj, dict):
        return {k: _strip(v) for k, v in obj.items() if not k.startswith("_")}
    return obj
