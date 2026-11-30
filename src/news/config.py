import copy

from .util import path, load_json, NewsError
from . import rules


def load(cfg_path=None):
    cfg = load_json(cfg_path or path("config", "news.json"))
    if cfg is None:
        raise NewsError("Konfiguration config/news.json fehlt.")
    hard = rules.load()
    rules.enforce_config(cfg, hard)
    cfg = copy.deepcopy(cfg)
    cfg["_rules"] = hard
    cfg["_sources"] = load_json(path("config", "sources.json"), {})
    cfg["_creators"] = (load_json(path("config", "creators.json"), {}) or {}).get("creator", [])
    return cfg
