"""
sample_data.py
합성 공압 센서 데이터 생성기
- 정상 / 솔레노이드 밸브 열화 / 호스 누기 / 컴프레서 압력 저하 시나리오 포함
"""

import numpy as np
import pandas as pd
from datetime import datetime, timedelta


def generate_sample_csv(output_path: str = "sample_pneumatic.csv", n_cycles: int = 500):
    """
    공압 센서 합성 데이터를 CSV로 저장
    컬럼: timestamp, equipment_id, cycle, response_time_ms, pressure_kpa, fault_type(정답 레이블)
    """
    np.random.seed(42)
    rows = []
    base_time = datetime(2024, 1, 1, 8, 0, 0)

    equipment_scenarios = {
        "EQ-01": "normal",
        "EQ-02": "solenoid_wear",   # 솔레노이드 밸브 열화 → 응답시간 점진적 증가
        "EQ-03": "hose_leak",       # 호스 누기 → 압력 저하 + 응답시간 급등 스파이크
        "EQ-04": "compressor_drop", # 컴프레서 압력 저하 → 압력 지속 하락
    }

    for eq_id, scenario in equipment_scenarios.items():
        for i in range(n_cycles):
            t = base_time + timedelta(seconds=i * 0.1)

            # 기본 정상 신호
            rt = 120 + np.random.normal(0, 3)       # 응답시간 ms (정상: ~120ms)
            pr = 500 + np.random.normal(0, 5)        # 압력 kPa (정상: ~500kPa)

            fault = "normal"

            if scenario == "solenoid_wear":
                # 동작 횟수 증가에 따라 응답시간 선형 증가
                drift = i * 0.3
                rt = 120 + drift + np.random.normal(0, 4)
                if i > 400:
                    fault = "solenoid_wear"

            elif scenario == "hose_leak":
                # 랜덤 스파이크 + 압력 점진적 저하
                if np.random.rand() < 0.05:
                    rt = rt + np.random.uniform(80, 200)  # 급등 스파이크
                pr = 500 - i * 0.2 + np.random.normal(0, 5)
                if i > 300:
                    fault = "hose_leak"

            elif scenario == "compressor_drop":
                # 압력만 지속적으로 저하
                pr = 500 - i * 0.4 + np.random.normal(0, 4)
                if i > 350:
                    fault = "compressor_drop"

            rows.append({
                "timestamp": t.strftime("%Y-%m-%d %H:%M:%S.%f")[:-3],
                "equipment_id": eq_id,
                "cycle": i + 1,
                "response_time_ms": round(max(rt, 50), 2),
                "pressure_kpa": round(max(pr, 100), 2),
                "fault_label": fault,  # 정답 레이블 (평가용, 실제 사용 시 없음)
            })

    df = pd.DataFrame(rows)
    df.to_csv(output_path, index=False, encoding="utf-8-sig")
    print(f"[sample_data] {output_path} 저장 완료 — {len(df)}행")
    return df


if __name__ == "__main__":
    generate_sample_csv()
