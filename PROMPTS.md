# 프롬프트 로그 (Prompt Log)

**프로젝트**: 공압설비 수명예측 및 고장유형 분석 시스템  
**AI 도구**: Claude (Anthropic, claude-sonnet-4-6)  
**작성자**: 문준상 | 스마트팩토리융합학과  
**기간**: 2026. 06.  

---

## 목차

1. [프로토타입 뼈대 코드 생성](#log-1)
2. [실측 데이터 포맷 오류 해결](#log-2)
3. [pandas groupby 버그 디버깅](#log-3)
4. [RUL 위험도 임계값 튜닝](#log-4)
5. [15개 축 대시보드 UI 개선](#log-5)

---

## LOG 1 — 프로토타입 뼈대 코드 생성 {#log-1}

### 👤 사용자 프롬프트

```
[PRD_스마트팩토리융합학과_문준상.docx 첨부]

해당 파일을 참고하여 프로젝트 핵심을 담당하는 뼈대 코드를 작성해줘.
많은 기능 없이, 내가 작성한 핵심 기능이 잘 동작해야해
```

### 🤖 Claude 응답

5개 파일 생성, 핵심 3개 MVP 기능 구현 완료.

```
pneumatic_mvp/
├── app.py               # Streamlit 메인 UI
├── preprocessor.py      # MVP ① CSV 파싱·전처리
├── rul_predictor.py     # MVP ② RUL 예측 + 위험도
├── fault_classifier.py  # MVP ③ 고장 유형 분류
├── sample_data.py       # 합성 데이터 생성기
└── requirements.txt
```

검증 결과 (sample_data.csv 기준):

| 설비 | 위험도 | 고장 유형 |
|------|--------|----------|
| EQ-01 | 정상 | 정상 |
| EQ-02 | 위험 | 솔레노이드 밸브 열화 |
| EQ-03 | 위험 | 컴프레서 압력 저하 |

---

## LOG 2 — 실측 데이터 포맷 오류 해결 {#log-2}

### 👤 사용자 프롬프트

```
[학습용_데이터.csv 첨부]

이 파일을 업로드하려고 했는데
"파일 오류: 필수 컬럼 누락: {'equipment_id', 'cycle', 'response_time_ms',
  'timestamp', 'pressure_kpa'}" 메세지가 나와 너의 실습용 데이터와 내가가진 실제 데이터가 다른것 같아.
실제 데이터를 업로드 해야하기떄문에 파일 구조를 실제 데이터로 맞춰줘.
```

### 🤖 Claude 응답

파일 구조 자동 분석 후 원인 진단 및 수정 방향 제안.

```
실제 컬럼: Unnamed: 0 (날짜), Unnamed: 1 (시간), D2000~D2014 (15개 축 응답시간)

→ PLC 실측 데이터 포맷으로, 표준 컬럼과 구조 불일치

해결 방향:
  ① 파일을 앱에 맞게 변환 (빠름)
  ② 앱을 이 파일 구조에 맞게 수정 (추천)
```

사용자가 ②를 선택 → `preprocessor.py`, `fault_classifier.py`, `app.py` 3개 파일 수정.

핵심 변경 사항:
- CSV 포맷 자동 감지 함수 `detect_format()` 추가
- Wide → Long 변환: D2000~D2014 → `equipment_id` 컬럼
- 날짜+시간 컬럼 파싱 (오전/오후 포맷 처리)
- 압력 컬럼 없이 응답시간 단일 피처로 고장 분류

검증 결과: 16,856행, 15개 축 정상 분석 완료

---

## LOG 3 — pandas groupby 버그 디버깅 {#log-3}

### 👤 사용자 프롬프트

```
KeyError: 'equipment_id'
  File preprocessor.py, line 47, in load_and_clean
    df = df.sort_values(['equipment_id', 'cycle'])
```

### 🤖 Claude 응답

```
원인: pandas 최신 버전에서 groupby().apply()가
      groupby 키(equipment_id)를 인덱스로 올림 → 컬럼에서 사라짐
```

```python
# 수정 전 (문제)
df = df.groupby("equipment_id", group_keys=False).apply(_clip_outliers)

# 수정 후 (명시적 루프로 교체)
cleaned = []
for eq_id, group in df.groupby("equipment_id"):
    grp = group.copy()
    # IQR 클리핑 처리
    cleaned.append(grp)
df = pd.concat(cleaned, ignore_index=True)
```

---

## LOG 4 — RUL 위험도 임계값 튜닝 {#log-4}

### 👤 사용자 프롬프트

```
# 초기 실행 결과 (문제 확인)
EQ-01: 위험  ← 정상 설비인데 위험으로 판정됨
EQ-02: 위험  ← 솔레노이드 열화 (맞음)

EQ-01 실제 값: spike=10, drift=1.003
→ 드리프트는 정상인데 스파이크 횟수(10회)가 위험 기준(10회) 경계에 걸림
→ 스파이크 위험 기준을 15회로 상향 조정 필요
```

### 🤖 Claude 응답

```python
# rul_predictor.py 파라미터 수정
Z_THRESHOLD  = 2.5  →  3.0   # 3σ 기준으로 강화
SPIKE_WARN   = 4    →  5     # 주의 기준 조정
SPIKE_DANGER = 10   →  15    # 위험 기준 상향
```

재검증 결과:

| 설비 | 수정 전 | 수정 후 |
|------|---------|---------|
| EQ-01 | 위험 (오판정) | **정상** ✅ |
| EQ-02 | 위험 | 위험 (유지) |

---

## LOG 5 — 15개 축 대시보드 UI 개선 {#log-5}

### 👤 사용자 프롬프트

```
앱을 이 파일 구조에 맞게 수정해줘
(15개 축이 한 화면에 표시되어야 함)
```

### 🤖 Claude 응답

`app.py` 전면 수정, 15축 대시보드 UI 구성.

- 15개 축을 **5열 × 3행 카드 레이아웃**으로 배치
- 위험도별 색상 카드 (정상: 초록 / 주의: 주황 / 위험: 빨강)
- 탭 구조: 전체 대시보드 / 축별 상세 / 원본 데이터
- 전체 축 응답시간 박스플롯 비교 차트 추가

---
