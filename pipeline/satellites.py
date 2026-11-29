"""Config views for a second satellite: same pipeline, different collection
and cache locations. Cache keys include the collection, so caches never mix."""

from __future__ import annotations

import copy


def noaa20_cfg(cfg: dict) -> dict:
    c = copy.deepcopy(cfg)
    n = cfg["noaa20"]
    c["data"]["collection"] = n["collection"]
    c["settled"]["cache_dir"] = n["settled_cache_dir"]
    c["background"]["cache_file"] = n["background_cache_file"]
    return c
