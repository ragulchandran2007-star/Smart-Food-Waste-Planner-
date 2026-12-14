from threading import Lock
from typing import Dict, Optional, Tuple
import pandas as pd

_CACHE_LOCK = Lock()
_FEATURE_CACHE: Dict[str, pd.DataFrame] = {}
_CACHE_VERSION: int = 0


def get_cached_features(strategy: str) -> Optional[Tuple[int, pd.DataFrame]]:
    with _CACHE_LOCK:
        df = _FEATURE_CACHE.get(strategy)
        if df is not None:
            return _CACHE_VERSION, df.copy()
        return None


def set_cached_features(strategy: str, df: pd.DataFrame, expected_version: Optional[int] = None) -> None:
    with _CACHE_LOCK:
        if expected_version is not None and expected_version != _CACHE_VERSION:
            return
        _FEATURE_CACHE[strategy] = df.copy()


def invalidate_feature_cache() -> None:
    global _CACHE_VERSION
    with _CACHE_LOCK:
        _FEATURE_CACHE.clear()
        _CACHE_VERSION += 1
