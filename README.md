# 공압설비 수명예측 및 고장유형 분석 시스템

AI Coding Tools 활용 프로그래밍 — 최종 프로젝트 MVP

## 파일 구조

```
pneumatic_mvp/
├── app.py               # Streamlit 메인 (UI + 흐름 제어)
├── preprocessor.py      # MVP ① CSV 파싱·전처리
├── rul_predictor.py     # MVP ② RUL 예측 + 위험도
├── fault_classifier.py  # MVP ③ 고장 유형 분류
├── sample_data.py       # 합성 데이터 생성기
└── requirements.txt
```

## 실행 방법

```bash
# 1. 패키지 설치
pip install -r requirements.txt

# 2. 샘플 데이터 생성 (선택)
python sample_data.py

# 3. 앱 실행
streamlit run app.py
```

브라우저에서 http://localhost:8501 접속

## CSV 컬럼 규격

| 컬럼 | 타입 | 설명 |
|------|------|------|
| timestamp | datetime | 측정 시각 |
| equipment_id | str | 설비 ID (예: EQ-01) |
| cycle | int | 동작 사이클 번호 |
| response_time_ms | float | 공압 응답시간 (ms) |
| pressure_kpa | float | 공급 압력 (kPa) |

## 분석 로직 요약

- **RUL 예측**: 응답시간 이동평균(MA30) 드리프트 비율 + Z-score 스파이크 횟수로 잔여수명 산출
- **고장 분류**: 규칙 기반 — 드리프트/스파이크/압력저하 패턴으로 3가지 고장 유형 분류
- **위험도**: 정상(초록) / 주의(주황) / 위험(빨강) 3단계
