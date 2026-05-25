"""Clinical video modalities used in the experiments (Sec. 3 of the paper)."""
from __future__ import annotations
from dataclasses import dataclass


@dataclass(frozen=True)
class Modality:
    name: str
    R_min_kbps: int
    R_typ_kbps: int
    W_max_kbps: int
    priority: int
    psnr_floor_db: float
    jitter_max_ms: float
    pdr_floor: float


MODALITIES = {
    'endoscopy':       Modality('Endoscopy',        500, 1024, 1024, 3, 36.0, 30.0, 0.95),
    'ultrasound':      Modality('Ultrasound',       300,  700, 1024, 2, 34.0, 10.0, 0.95),
    'teleconsult':     Modality('Teleconsult',      300,  500,  700, 2, 36.0, 30.0, 0.95),
    'monitoring':      Modality('Monitor',          100,  200,  300, 1, 32.0, 50.0, 0.90),
}


def psnr_from_rate(rate_kbps: float, a: float = 33.5, b: float = 6.5, r0: float = 100.0) -> float:
    """R-D fit calibrated on Endoscopy sequence, valid in [100, 1024] kbps."""
    import math
    return a + b * math.log10(max(rate_kbps, r0) / r0)


def psnr_with_loss(rate_kbps: float, pdr: float, beta_db: float = 15.0) -> float:
    """PSNR with packet-loss correction PSNR_eff = PSNR - beta * (1 - PDR)."""
    return psnr_from_rate(rate_kbps) - beta_db * max(0.0, 1.0 - pdr)
