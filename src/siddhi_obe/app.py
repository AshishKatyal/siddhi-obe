"""Siddhi: CO-PO attainment app.   Run with:  siddhi-obe   (or: streamlit run src/siddhi_obe/app.py)"""
from __future__ import annotations

import io
import sys
import tempfile
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

_SRC = Path(__file__).resolve().parents[1]
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from siddhi_obe import Config, InputError, __version__, compute, read_table, read_workbook, sample_inputs, write_template  # noqa: E402

st.set_page_config(page_title="Siddhi - CO-PO Attainment", page_icon="🎯", layout="wide")


def settings_sidebar() -> Config:
    st.sidebar.title("Siddhi")
    st.sidebar.caption(f"CO-PO attainment · v{__version__} · runs locally, offline")
    st.sidebar.header("Settings")
    st.sidebar.caption("Defaults follow common NBA practice. Change them to match your institution.")
    cfg = Config()
    cfg.target_percent = st.sidebar.number_input("Target % a student must score", 1.0, 100.0, cfg.target_percent, 5.0)
    st.sidebar.markdown("**Levels: minimum % of students reaching the target**")
    c1, c2, c3 = st.sidebar.columns(3)
    l3 = c1.number_input("Level 3", 0.0, 100.0, 70.0, 5.0)
    l2 = c2.number_input("Level 2", 0.0, 100.0, 60.0, 5.0)
    l1 = c3.number_input("Level 1", 0.0, 100.0, 50.0, 5.0)
    cfg.level_thresholds = {3: l3, 2: l2, 1: l1}
    ext = st.sidebar.slider("External (end-semester) share of direct attainment", 0.0, 1.0, cfg.external_weight, 0.05)
    cfg.external_weight, cfg.internal_weight = round(ext, 2), round(1 - ext, 2)
    ind = st.sidebar.slider("Indirect (course exit survey) share of final attainment", 0.0, 1.0, cfg.indirect_weight, 0.05)
    cfg.indirect_weight, cfg.direct_weight = round(ind, 2), round(1 - ind, 2)
    cfg.survey_scale_max = st.sidebar.number_input("Survey rating scale maximum", 1.0, 10.0, cfg.survey_scale_max, 1.0)
    cfg.co_target_level = st.sidebar.number_input("CO target level", 0.0, 3.0, cfg.co_target_level, 0.1)
    names = st.sidebar.text_input("Assessment names counted as external", ", ".join(cfg.external_assessments))
    cfg.external_assessments = tuple(n.strip() for n in names.split(",") if n.strip())
    cfg.blank_as_zero = st.sidebar.toggle("Count blank/absent marks as zero", value=False,
                                          help="Off: absent students are left out of that item. On: they get 0.")
    return cfg


def load_inputs() -> dict | None:
    st.header("1. Your data")
    buf = io.BytesIO()
    with tempfile.NamedTemporaryFile(suffix=".xlsx") as tmp:
        write_template(tmp.name)
        buf.write(Path(tmp.name).read_bytes())
    st.download_button("Download the example workbook (fill it in with your course)", buf.getvalue(),
                       "siddhi_template.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    mode = st.radio("How is your data organised?", ["Try the built-in example course", "One Excel workbook",
                                                    "Separate files"], horizontal=True)
    try:
        if mode == "Try the built-in example course":
            return sample_inputs()
        if mode == "One Excel workbook":
            f = st.file_uploader("Workbook with sheets Marks, Items, CO-PO (and optional Survey)", type=["xlsx", "xls"])
            return read_workbook(f) if f else None
        c = st.columns(4)
        marks = c[0].file_uploader("Marks", type=["csv", "xlsx"])
        items = c[1].file_uploader("Items", type=["csv", "xlsx"])
        copo = c[2].file_uploader("CO-PO mapping", type=["csv", "xlsx"])
        survey = c[3].file_uploader("Survey (optional)", type=["csv", "xlsx"])
        if marks and items and copo:
            data = {"marks": read_table(marks), "items": read_table(items), "copo": read_table(copo)}
            if survey:
                data["survey"] = read_table(survey)
            return data
    except InputError as exc:
        st.error(str(exc))
    return None


def show_results(result) -> None:
    d = result.config.decimals
    co, po = result.co_table, result.po_table
    st.header("2. Results")
    k = st.columns(4)
    k[0].metric("Students", len(result.student_co))
    k[1].metric("COs attained", f"{int(co['attained'].sum())} of {len(co)}")
    k[2].metric("Average CO level", f"{co['final_level'].mean():.{d}f}")
    k[3].metric("Average PO level", f"{po['attainment'].mean():.{d}f}")
    for w in result.warnings:
        st.warning(w)

    st.subheader("Course outcome attainment")
    chart_df = co.reset_index()[["co", "final_level", "attained"]]
    chart_df["attained"] = chart_df["attained"].map({True: "Yes", False: "No"})
    bars = alt.Chart(chart_df).mark_bar().encode(
        x=alt.X("co:N", title=None, axis=alt.Axis(labelAngle=0)), y=alt.Y("final_level:Q", title="Final level", scale=alt.Scale(domain=[0, 3])),
        color=alt.Color("attained:N", scale=alt.Scale(domain=["Yes", "No"], range=["#548235", "#C55A11"]),
                        legend=alt.Legend(title="Attained")),
        tooltip=["co", alt.Tooltip("final_level:Q", format=".2f")])
    rule = alt.Chart(pd.DataFrame({"y": [result.config.co_target_level]})).mark_rule(strokeDash=[6, 4]).encode(y="y:Q")
    st.altair_chart(bars + rule, width="stretch")
    show = co.copy()
    show["attained"] = show["attained"].map({True: "Yes", False: "No"})
    show.columns = [c.replace("_", " ").capitalize() for c in show.columns]
    st.dataframe(show.round(d), width="stretch")

    st.subheader("Programme outcome attainment")
    po_df = po.reset_index().dropna(subset=["attainment"])
    st.altair_chart(alt.Chart(po_df).mark_bar(color="#1F4E79").encode(
        x=alt.X("po:N", sort=list(po_df["po"]), title=None, axis=alt.Axis(labelAngle=0)),
        y=alt.Y("attainment:Q", title="Level", scale=alt.Scale(domain=[0, 3])),
        tooltip=["po", alt.Tooltip("attainment:Q", format=".2f"), "mapped_cos"]), width="stretch")
    st.dataframe(po.rename(columns={"attainment": "Attainment (0-3)", "percent": "Attainment %",
                                    "mapped_cos": "Mapped COs (strength)"}).round(d), width="stretch")

    with st.expander("Student-wise CO percentages"):
        stu = result.student_co.copy()
        stu.columns = [f"{c} {comp}" for comp, c in stu.columns]
        st.dataframe(stu.round(d), width="stretch")
    with st.expander("How these numbers are calculated"):
        from siddhi_obe.report import METHOD
        st.markdown("\n".join(f"- {m}" for m in METHOD))

    out = io.BytesIO()
    with tempfile.NamedTemporaryFile(suffix=".xlsx") as tmp:
        result.to_excel(tmp.name)
        out.write(Path(tmp.name).read_bytes())
    st.download_button("Download the full report (Excel, with charts)", out.getvalue(), "attainment_report.xlsx",
                       "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", type="primary")


def main():
    cfg = settings_sidebar()
    st.title("CO-PO attainment")
    data = load_inputs()
    if data is None:
        st.info("Upload your files, or choose the built-in example course to see how it works.")
        return
    try:
        result = compute(data["marks"], data["items"], data["copo"], data.get("survey"), cfg)
    except (InputError, ValueError) as exc:
        st.error(str(exc))
        return
    show_results(result)


if __name__ == "__main__":
    main()
