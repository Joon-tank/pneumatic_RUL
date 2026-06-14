"""
rul_predictor.py
MVP ② — 잔여수명(RUL) 예측 + 위험도 3단계
- Z-score 스파이크 감지
- 이동평균 드리프트 감지
- 위험도: 정상 / 주의 / 위험
"""

import numpy as np
import pandas as pd
from dataclasses import dataclass

Z_THRESHOLD      = 3.0    # Z-score 스파이크 기준 (3σ)
MA_WINDOW        = 30     # 이동평균 윈도우
DRIFT_WARN       = 1.30   # 드리프트 130% → 주의
DRIFT_DANGER     = 1.55   # 드리프트 155% → 위험
SPIKE_WARN       = 5      # 스파이크 5회 이상 → 주의 보조 조건
SPIKE_DANGER     = 15     # 스파이크 15회 이상 → 위험 보조 조건
RUL_MAX_CYCLES   = 500


@dataclass
class RULResult:
    equipment_id: str
    rul_cycles: int
    risk_level: str
    drift_ratio: float
    spike_count: int
    current_ma: float


def predict_rul(eq_df: pd.DataFrame) -> RULResult:
    rt     = eq_df["response_time_ms"].values
    eq_id  = eq_df["equipment_id"].iloc[0]
    n      = len(rt)

    # Z-score 스파이크
    mean, std = np.mean(rt), np.std(rt)
    std = std if std > 0 else 1.0
    spike_count = int(np.sum(np.abs((rt - mean) / std) > Z_THRESHOLD))

    # 이동평균 드리프트
    if n >= MA_WINDOW:
        initial_ma = float(np.mean(rt[:MA_WINDOW]))
        current_ma = float(np.mean(rt[-MA_WINDOW:]))
        drift_ratio = current_ma / initial_ma if initial_ma > 0 else 1.0
    else:
        initial_ma = current_ma = float(np.mean(rt))
        drift_ratio = 1.0

    # 위험도 판정 (드리프트 우선, 스파이크 보조)
    if drift_ratio >= DRIFT_DANGER or spike_count >= SPIKE_DANGER:
        risk_level = "위험"
    elif drift_ratio >= DRIFT_WARN or spike_count >= SPIKE_WARN:
        risk_level = "주의"
    else:
        risk_level = "정상"

    # RUL 산출
    if drift_ratio >= DRIFT_DANGER:
        rul = 0
    else:
        ratio = max(0.0, min(1.0, (DRIFT_DANGER - drift_ratio) / (DRIFT_DANGER - 1.0)))
        rul = int(ratio * RUL_MAX_CYCLES)

    return RULResult(eq_id, rul, risk_level, round(drift_ratio, 3), spike_count, round(current_ma, 2))


def predict_all(df: pd.DataFrame) -> pd.DataFrame:
    results = []
    for eq_id, group in df.groupby("equipment_id"):
        r = predict_rul(group)
        results.append({
            "설비 ID": r.equipment_id,
            "잔여수명 (사이클)": r.rul_cycles,
            "위험도": r.risk_level,
            "드리프트 비율": r.drift_ratio,
            "스파이크 횟수": r.spike_count,
            "현재 이동평균 응답시간 (ms)": r.current_ma,
        })
    return pd.DataFrame(results)


def get_ma_series(eq_df: pd.DataFrame, window: int = MA_WINDOW) -> pd.Series:
    return eq_df["response_time_ms"].rolling(window=window, min_periods=1).mean()
