"""
app.py
공압설비 수명예측 및 고장유형 분석 시스템
실행: streamlit run app.py
"""

import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px

from preprocessor import load_and_clean, summary
from rul_predictor import predict_all, get_ma_series
from fault_classifier import classify_all
from sample_data import generate_sample_csv

st.set_page_config(
    page_title="공압설비 수명예측 & 고장분석",
    page_icon="🔧",
    layout="wide",
)

RISK_COLOR = {"정상": "#2ecc71", "주의": "#f39c12", "위험": "#e74c3c"}
RISK_EMOJI = {"정상": "✅", "주의": "⚠️", "위험": "🚨"}

# ── 사이드바 ──────────────────────────────────────────────
with st.sidebar:
    st.title("🔧 공압설비 분석")
    st.markdown("---")
    st.subheader("📂 데이터 입력")
    uploaded = st.file_uploader(
        "CSV 파일 업로드",
        type=["csv"],
        help="PLC 실측 데이터(D2000~D2014) 또는 표준 포맷 CSV"
    )
    st.markdown("---")
    if st.button("📥 샘플 데이터 생성"):
        generate_sample_csv("sample_pneumatic.csv")
        st.success("sample_pneumatic.csv 생성 완료!")
    st.markdown("---")
    st.caption("지원 포맷\n① PLC 실측: D2000~D2014\n② 표준: timestamp/equipment_id/cycle/response_time_ms")

# ── 메인 ──────────────────────────────────────────────────
st.title("🏭 공압설비 수명예측 및 고장유형 분석")
st.caption("CSV 업로드 → 잔여수명(RUL) + 고장유형 분류 + 대시보드")

if uploaded is None:
    st.info("← 왼쪽 사이드바에서 CSV를 업로드하세요.")
    with st.expander("📋 지원하는 CSV 형식 보기"):
        st.markdown("**형식 ① PLC 실측 데이터 (학습용_데이터.csv)**")
        st.code("날짜, 시간, D2000, D2001, ..., D2014")
        st.markdown("**형식 ② 표준 포맷**")
        st.code("timestamp, equipment_id, cycle, response_time_ms, pressure_kpa")
    st.stop()

# ── 전처리 ────────────────────────────────────────────────
with st.spinner("데이터 전처리 중..."):
    try:
        df, warnings = load_and_clean(uploaded)
    except ValueError as e:
        st.error(f"파일 오류: {e}")
        st.stop()

for w in warnings:
    if "감지" in w:
        st.success(w)
    else:
        st.warning(w)

equipment_list = sorted(df["equipment_id"].unique().tolist())

# ── 탭 ───────────────────────────────────────────────────
tab1, tab2, tab3 = st.tabs(["📊 전체 대시보드", "🔍 축별 상세 분석", "📋 원본 데이터"])

# ════════════════════════════════════════════════
# TAB 1 — 전체 대시보드
# ════════════════════════════════════════════════
with tab1:
    rul_df   = predict_all(df)
    fault_df = classify_all(df)
    merged   = rul_df.merge(fault_df, on="설비 ID")

    st.subheader("축별 위험도 카드")

    cols_per_row = 5
    eq_chunks = [equipment_list[i:i+cols_per_row] for i in range(0, len(equipment_list), cols_per_row)]

    for chunk in eq_chunks:
        cols = st.columns(len(chunk))
        for i, eq_id in enumerate(chunk):
            row = merged[merged["설비 ID"] == eq_id].iloc[0]
            risk = row["위험도"]
            color = RISK_COLOR[risk]
            emoji = RISK_EMOJI[risk]
            with cols[i]:
                st.markdown(
                    f"<div style='background:{color}22;border:2px solid {color};"
                    f"border-radius:10px;padding:10px;text-align:center;margin-bottom:8px'>"
                    f"<div style='font-size:1.6rem'>{emoji}</div>"
                    f"<div style='font-weight:bold'>{eq_id}</div>"
                    f"<div style='color:{color};font-weight:bold;font-size:0.9rem'>{risk}</div>"
                    f"<div style='font-size:0.8rem'>RUL {row['잔여수명 (사이클)']}사이클</div>"
                    f"<div style='font-size:0.75rem;color:#555'>{row['고장 유형']}</div>"
                    f"</div>",
                    unsafe_allow_html=True,
                )

    st.markdown("---")
    st.subheader("전체 분석 결과 테이블")

    def style_risk(val):
        return {"정상": "color:green", "주의": "color:orange;font-weight:bold",
                "위험": "color:red;font-weight:bold"}.get(val, "")

    st.dataframe(
        merged.style.applymap(style_risk, subset=["위험도"]),
        use_container_width=True, hide_index=True
    )

    st.markdown("---")
    st.subheader("축별 기초 통계")
    st.dataframe(summary(df), use_container_width=True, hide_index=True)

    # 위험도 분포 파이차트
    risk_counts = merged["위험도"].value_counts().reset_index()
    risk_counts.columns = ["위험도", "count"]
    color_map = {"정상": "#2ecc71", "주의": "#f39c12", "위험": "#e74c3c"}
    fig_pie = px.pie(
        risk_counts, names="위험도", values="count",
        color="위험도", color_discrete_map=color_map,
        title="위험도 분포"
    )
    fig_pie.update_layout(height=300, margin=dict(t=40, b=10))
    st.plotly_chart(fig_pie, use_container_width=True)


# ════════════════════════════════════════════════
# TAB 2 — 축별 상세 분석
# ════════════════════════════════════════════════
with tab2:
    selected = st.selectbox("분석할 축(레지스터) 선택", equipment_list)
    eq_df = df[df["equipment_id"] == selected].copy()

    rul_row   = rul_df[rul_df["설비 ID"] == selected].iloc[0]
    fault_row = fault_df[fault_df["설비 ID"] == selected].iloc[0]
    risk      = rul_row["위험도"]
    color     = RISK_COLOR[risk]

    # 배너
    st.markdown(
        f"<div style='background:{color}22;border-left:6px solid {color};"
        f"padding:12px;border-radius:6px;margin-bottom:12px'>"
        f"<b>{RISK_EMOJI[risk]} {selected}</b> &nbsp;|&nbsp; "
        f"위험도: <b style='color:{color}'>{risk}</b> &nbsp;|&nbsp; "
        f"잔여수명: <b>{rul_row['잔여수명 (사이클)']}사이클</b> &nbsp;|&nbsp; "
        f"고장유형: <b>{fault_row['고장 유형']}</b> ({fault_row['신뢰도']})"
        f"</div>",
        unsafe_allow_html=True,
    )

    # 응답시간 추이 + 이동평균
    ma = get_ma_series(eq_df)
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=eq_df["cycle"], y=eq_df["response_time_ms"],
        mode="lines", name="응답시간(ms)",
        line=dict(color="#3498db", width=1), opacity=0.5
    ))
    fig.add_trace(go.Scatter(
        x=eq_df["cycle"], y=ma,
        mode="lines", name="이동평균(MA30)",
        line=dict(color="#e74c3c", width=2.5)
    ))
    fig.update_layout(
        title=f"{selected} — 응답시간 추이",
        xaxis_title="사이클", yaxis_title="응답시간 (ms)",
        height=350, margin=dict(t=40, b=40),
        legend=dict(orientation="h", y=1.1)
    )
    st.plotly_chart(fig, use_container_width=True)

    # 상세 수치
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("드리프트 비율", f"{rul_row['드리프트 비율']:.3f}")
    c2.metric("스파이크 횟수", f"{rul_row['스파이크 횟수']}회")
    c3.metric("현재 MA 응답시간", f"{rul_row['현재 이동평균 응답시간 (ms)']} ms")
    c4.metric("잔여수명", f"{rul_row['잔여수명 (사이클)']} 사이클")

    st.caption(f"📌 판단 근거: {fault_row['상세 설명']}")

    # 전체 축 응답시간 비교 박스플롯
    st.markdown("---")
    st.subheader("전체 축 응답시간 분포 비교")
    fig_box = px.box(
        df, x="equipment_id", y="response_time_ms",
        labels={"equipment_id": "축 (레지스터)", "response_time_ms": "응답시간 (ms)"},
        color="equipment_id",
    )
    fig_box.update_layout(height=380, showlegend=False, margin=dict(t=20, b=40))
    st.plotly_chart(fig_box, use_container_width=True)


# ════════════════════════════════════════════════
# TAB 3 — 원본 데이터
# ════════════════════════════════════════════════
with tab3:
    st.subheader("전처리 완료 데이터 (Long Format)")
    st.caption(f"총 {len(df)}행 / {df['equipment_id'].nunique()}개 축")
    st.dataframe(df, use_container_width=True, hide_index=True)
