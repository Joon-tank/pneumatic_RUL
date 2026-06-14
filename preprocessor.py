"""
preprocessor.py
MVP ① — CSV 파싱 및 전처리
실측 PLC 데이터 구조 지원:
  - Unnamed: 0 (날짜), Unnamed: 1 (시간), D2000~D2014 (15축 응답시간 ms)
  - 표준 구조(timestamp, equipment_id, cycle, response_time_ms, pressure_kpa)도 지원
"""

import pandas as pd
import numpy as np
from typing import Tuple

# 실측 데이터 컬럼
PLC_COLUMNS = [f"D{2000+i}" for i in range(15)]  # D2000~D2014
STANDARD_COLUMNS = {"timestamp", "equipment_id", "cycle", "response_time_ms", "pressure_kpa"}


def detect_format(df: pd.DataFrame) -> str:
    """CSV 포맷 자동 감지: 'plc' 또는 'standard'"""
    if "D2000" in df.columns:
        return "plc"
    if STANDARD_COLUMNS.issubset(set(df.columns)):
        return "standard"
    return "unknown"


def load_and_clean(file) -> Tuple[pd.DataFrame, list]:
    """
    CSV → 전처리 완료 DataFrame 반환
    포맷 자동 감지 후 공통 구조(long format)로 변환:
      timestamp | equipment_id | cycle | response_time_ms
    """
    warnings = []
    raw = pd.read_csv(file, encoding="utf-8-sig")
    fmt = detect_format(raw)

    if fmt == "plc":
        df, w = _process_plc(raw)
        warnings.extend(w)
    elif fmt == "standard":
        df, w = _process_standard(raw)
        warnings.extend(w)
    else:
        raise ValueError(
            f"인식할 수 없는 CSV 형식입니다.\n"
            f"지원 형식 ①: D2000~D2014 컬럼 (PLC 실측 데이터)\n"
            f"지원 형식 ②: timestamp, equipment_id, cycle, response_time_ms, pressure_kpa"
        )

    return df, warnings


# ── PLC 실측 데이터 처리 ─────────────────────────────────
def _process_plc(raw: pd.DataFrame) -> Tuple[pd.DataFrame, list]:
    warnings = []

    # 1) timestamp 파싱 (날짜 + 시간 합치기)
    raw = raw.copy()
    raw["timestamp"] = pd.to_datetime(
        raw["Unnamed: 0"].astype(str).str.strip() + " " +
        raw["Unnamed: 1"].astype(str).str.strip(),
        format="%Y. %m. %d. %p %I:%M:%S",
        errors="coerce"
    )
    # format 실패 시 유연하게 재시도
    mask = raw["timestamp"].isna()
    if mask.any():
        raw.loc[mask, "timestamp"] = pd.to_datetime(
            raw.loc[mask, "Unnamed: 0"].astype(str).str.strip() + " " +
            raw.loc[mask, "Unnamed: 1"].astype(str).str.strip(),
            errors="coerce"
        )

    # 2) 존재하는 D컬럼만 사용
    existing_cols = [c for c in PLC_COLUMNS if c in raw.columns]
    if not existing_cols:
        raise ValueError("D2000~D2014 컬럼을 찾을 수 없습니다.")

    # 3) Wide → Long 변환 (각 D컬럼 = 하나의 설비/축)
    id_vars = ["timestamp"]
    long = raw[id_vars + existing_cols].melt(
        id_vars=id_vars,
        var_name="equipment_id",
        value_name="response_time_ms"
    )

    # 4) 사이클 번호 부여 (설비별 순서)
    long = long.sort_values(["equipment_id", "timestamp"]).reset_index(drop=True)
    long["cycle"] = long.groupby("equipment_id").cumcount() + 1

    # 5) 결측치 제거
    before = len(long)
    long = long.dropna(subset=["response_time_ms"]).reset_index(drop=True)
    dropped = before - len(long)
    if dropped > 0:
        warnings.append(f"결측치 {dropped}행 제거됨")

    # 6) 음수·0 제거 (응답시간은 양수여야 함)
    invalid = (long["response_time_ms"] <= 0).sum()
    if invalid > 0:
        long = long[long["response_time_ms"] > 0].reset_index(drop=True)
        warnings.append(f"비정상값(0 이하) {invalid}행 제거됨")

    # 7) IQR 클리핑 (설비별)
    cleaned = []
    for eq_id, group in long.groupby("equipment_id"):
        grp = group.copy()
        q1, q3 = grp["response_time_ms"].quantile([0.25, 0.75])
        iqr = q3 - q1
        grp["response_time_ms"] = grp["response_time_ms"].clip(q1 - 3*iqr, q3 + 3*iqr)
        cleaned.append(grp)

    df = pd.concat(cleaned, ignore_index=True)
    df = df.sort_values(["equipment_id", "cycle"]).reset_index(drop=True)

    warnings.insert(0, f"PLC 실측 데이터 감지 — {len(existing_cols)}개 축(D2000~D{2000+len(existing_cols)-1}) 로드 완료")
    return df, warnings


# ── 표준 포맷 처리 ───────────────────────────────────────
def _process_standard(raw: pd.DataFrame) -> Tuple[pd.DataFrame, list]:
    warnings = []
    df = raw.copy()
    before = len(df)

    df["timestamp"] = pd.to_datetime(df["timestamp"], errors="coerce")
    df = df.dropna(subset=["response_time_ms", "equipment_id"]).reset_index(drop=True)

    dropped = before - len(df)
    if dropped > 0:
        warnings.append(f"결측치 {dropped}행 제거됨")

    cleaned = []
    for eq_id, group in df.groupby("equipment_id"):
        grp = group.copy()
        q1, q3 = grp["response_time_ms"].quantile([0.25, 0.75])
        iqr = q3 - q1
        grp["response_time_ms"] = grp["response_time_ms"].clip(q1 - 3*iqr, q3 + 3*iqr)
        cleaned.append(grp)

    df = pd.concat(cleaned, ignore_index=True)
    df = df.sort_values(["equipment_id", "cycle"]).reset_index(drop=True)
    return df, warnings


def summary(df: pd.DataFrame) -> pd.DataFrame:
    return (
        df.groupby("equipment_id")
        .agg(
            총_사이클=("cycle", "max"),
            응답시간_평균=("response_time_ms", "mean"),
            응답시간_최대=("response_time_ms", "max"),
            응답시간_최소=("response_time_ms", "min"),
        )
        .round(2)
        .reset_index()
        .rename(columns={"equipment_id": "축 (레지스터)"})
    )
