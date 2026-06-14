"""
fault_classifier.py
MVP ③ — 규칙 기반 고장 유형 분류
PLC 실측 데이터: 압력 컬럼 없음 → 응답시간 패턴만으로 분류
"""

import numpy as np
import pandas as pd
from dataclasses import dataclass

RT_DRIFT_WARN    = 1.30
RT_DRIFT_DANGER  = 1.55
RT_SPIKE_Z       = 3.0
SPIKE_WARN       = 5
SPIKE_DANGER     = 15
MA_WINDOW        = 30

FAULT_INFO = {
    "solenoid_wear":    ("솔레노이드 밸브 열화",  "응답시간 지속 증가(드리프트) 패턴 감지"),
    "hose_leak":        ("호스 누기 / 열화",      "응답시간 급등 스파이크 반복 감지"),
    "compressor_drop":  ("컴프레서 압력 저하",    "압력 저하 의심 — 응답시간 불규칙 증가"),
    "normal":           ("정상",                  "이상 패턴 없음"),
}


@dataclass
class FaultResult:
    equipment_id: str
    fault_type: str
    fault_name: str
    fault_desc: str
    confidence: str


def classify_fault(eq_df: pd.DataFrame) -> FaultResult:
    eq_id = eq_df["equipment_id"].iloc[0]
    rt = eq_df["response_time_ms"].values
    n = len(rt)

    # 드리프트 비율
    if n >= MA_WINDOW:
        rt_drift = np.mean(rt[-MA_WINDOW:]) / np.mean(rt[:MA_WINDOW])
    else:
        rt_drift = 1.0

    # 스파이크 수
    mean, std = np.mean(rt), np.std(rt)
    std = std if std > 0 else 1.0
    spike_count = int(np.sum(np.abs((rt - mean) / std) > RT_SPIKE_Z))

    # 후반부 변동성 (표준편차 비율)
    if n >= MA_WINDOW * 2:
        cv_early = np.std(rt[:MA_WINDOW]) / (np.mean(rt[:MA_WINDOW]) + 1e-6)
        cv_late  = np.std(rt[-MA_WINDOW:]) / (np.mean(rt[-MA_WINDOW:]) + 1e-6)
        cv_ratio = cv_late / (cv_early + 1e-6)
    else:
        cv_ratio = 1.0

    # 규칙 판정
    if rt_drift >= RT_DRIFT_DANGER:
        fault, confidence = "solenoid_wear", "높음"
    elif rt_drift >= RT_DRIFT_WARN:
        fault, confidence = "solenoid_wear", "중간"
    elif spike_count >= SPIKE_DANGER:
        fault, confidence = "hose_leak", "높음"
    elif spike_count >= SPIKE_WARN:
        fault, confidence = "hose_leak", "중간"
    elif cv_ratio >= 2.0:
        fault, confidence = "compressor_drop", "중간"
    else:
        fault, confidence = "normal", "높음"

    name, desc = FAULT_INFO[fault]
    return FaultResult(eq_id, fault, name, desc, confidence)


def classify_all(df: pd.DataFrame) -> pd.DataFrame:
    results = []
    for eq_id, group in df.groupby("equipment_id"):
        r = classify_fault(group)
        results.append({
            "설비 ID": r.equipment_id,
            "고장 유형": r.fault_name,
            "상세 설명": r.fault_desc,
            "신뢰도": r.confidence,
        })
    return pd.DataFrame(results)
