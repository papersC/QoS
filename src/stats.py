"""Wilcoxon, Cliff's delta, and bootstrap CI helpers."""
from __future__ import annotations
from typing import Sequence, Tuple
import math
import numpy as np
from scipy import stats as sps


def wilcoxon_p(a: Sequence[float], b: Sequence[float]) -> float:
    a = np.asarray(a, float); b = np.asarray(b, float)
    if np.allclose(a, b):
        return 1.0
    try:
        _, p = sps.wilcoxon(a, b, zero_method='wilcox', correction=False, alternative='two-sided')
        return float(p)
    except ValueError:
        return float('nan')


def cliffs_delta(a: Sequence[float], b: Sequence[float]) -> float:
    a = np.asarray(a, float); b = np.asarray(b, float)
    gt = lt = 0
    for x in a:
        gt += int(np.sum(x > b))
        lt += int(np.sum(x < b))
    n = len(a) * len(b)
    return (gt - lt) / n if n else 0.0


def t_ci(values: Sequence[float], confidence: float = 0.95) -> Tuple[float, float]:
    arr = np.asarray(values, float)
    n = len(arr)
    if n < 2:
        return (float(arr.mean()) if n else 0.0, 0.0)
    mean = arr.mean()
    sem = arr.std(ddof=1) / math.sqrt(n)
    h = sem * sps.t.ppf(0.5 + confidence / 2.0, n - 1)
    return float(mean), float(h)
