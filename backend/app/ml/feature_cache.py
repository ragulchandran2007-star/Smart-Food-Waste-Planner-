from threading import Lock
from typing import Dict, Optional, Tuple
import pandas as pd

_CACHE_LOCK = Lock()
_FEATURE_CACHE: Dict[Tuple[int, str], pd.DataFrame] = {}
_CACHE_VERSION: int = 0


def get_cached_features(strategy: str, organization_id: int = 1) -> Optional[Tuple[int, pd.DataFrame]]:
    with _CACHE_LOCK:
        df = _FEATURE_CACHE.get((organization_id, strategy))
        if df is not None:
            return _CACHE_VERSION, df.copy()
        return None


def set_cached_features(
    strategy: str,
    df: pd.DataFrame,
    expected_version: Optional[int] = None,
    organization_id: int = 1,
) -> None:
    with _CACHE_LOCK:
        if expected_version is not None and expected_version != _CACHE_VERSION:
            return
        _FEATURE_CACHE[(organization_id, strategy)] = df.copy()


def invalidate_feature_cache(organization_id: Optional[int] = None) -> None:
    global _CACHE_VERSION
    with _CACHE_LOCK:
        if organization_id is None:
            _FEATURE_CACHE.clear()
        else:
            for k in [key for key in _FEATURE_CACHE if key[0] == organization_id]:
                _FEATURE_CACHE.pop(k, None)
        _CACHE_VERSION += 1
