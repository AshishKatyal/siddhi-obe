"""python -m pytest tests/"""
import os
import sys

import pandas as pd
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

from siddhi_obe import Config, InputError, compute, read_workbook, sample_inputs, write_template  # noqa: E402
from siddhi_obe.cli import main as cli_main  # noqa: E402


def small_course():
    """4 students, 2 COs, worked out by hand below."""
    items = pd.DataFrame({"item": ["T1", "T2", "ESE"], "assessment": ["CIA1", "CIA1", "ESE"],
                          "max_marks": [10, 10, 50], "co": ["CO1", "CO2", "ALL"]})
    marks = pd.DataFrame({"Roll": ["A", "B", "C", "D"], "T1": [8, 7, 5, 6], "T2": [9, 4, 6, "AB"],
                          "ESE": [40, 30, 20, 35]})
    copo = pd.DataFrame({"CO": ["CO1", "CO2"], "PO1": [3, 1], "PO2": [None, 2]})
    survey = pd.DataFrame({"co": ["CO1", "CO2"], "rating": [4.5, 3.0]})
    return marks, items, copo, survey


def test_hand_calculation():
    r = compute(*small_course())
    co = r.co_table
    # CO1 internal: 80,70,50,60 -> 3 of 4 reach 60% = 75% -> level 3
    assert co.loc["CO1", "internal_percent_attained"] == 75.0 and co.loc["CO1", "internal_level"] == 3
    # CO2 internal: 90,40,60, D absent -> 2 of 3 = 66.7% -> level 2
    assert co.loc["CO2", "internal_students"] == 3 and co.loc["CO2", "internal_level"] == 2
    # ESE (ALL): 80,60,40,70 -> 3 of 4 = 75% -> level 3 for both COs
    assert co.loc["CO1", "external_level"] == 3 and co.loc["CO2", "external_level"] == 3
    # direct: CO1 = 0.4*3+0.6*3 = 3.0 ; CO2 = 0.4*2+0.6*3 = 2.6
    assert co.loc["CO1", "direct_level"] == pytest.approx(3.0)
    assert co.loc["CO2", "direct_level"] == pytest.approx(2.6)
    # indirect: 4.5/5*3 = 2.7 ; 3/5*3 = 1.8 ; final = 0.8*direct + 0.2*indirect
    assert co.loc["CO1", "final_level"] == pytest.approx(0.8 * 3.0 + 0.2 * 2.7)   # 2.94
    assert co.loc["CO2", "final_level"] == pytest.approx(0.8 * 2.6 + 0.2 * 1.8)   # 2.44
    # PO1 = (2.94*3 + 2.44*1)/(3+1) ; PO2 = only CO2 -> 2.44
    assert r.po_table.loc["PO1", "attainment"] == pytest.approx((2.94 * 3 + 2.44) / 4)
    assert r.po_table.loc["PO2", "attainment"] == pytest.approx(2.44)


def test_blank_as_zero_changes_absent_handling():
    r = compute(*small_course(), Config(blank_as_zero=True))
    assert r.co_table.loc["CO2", "internal_students"] == 4  # D now counted with 0


def test_input_errors_are_clear():
    marks, items, copo, survey = small_course()
    bad = marks.copy()
    bad.loc[0, "T1"] = 12
    with pytest.raises(InputError, match="above the maximum"):
        compute(bad, items, copo)
    items2 = items.copy()
    items2.loc[0, "co"] = "CO9"
    with pytest.raises(InputError, match="not in the CO-PO table"):
        compute(marks, items2, copo)
    with pytest.raises(ValueError, match="must equal 1"):
        compute(marks, items, copo, config=Config(internal_weight=0.5, external_weight=0.6))


def test_template_roundtrip_and_report(tmp_path):
    path = write_template(tmp_path / "t.xlsx")
    data = read_workbook(path)
    r = compute(data["marks"], data["items"], data["copo"], data["survey"])
    d = sample_inputs()
    r0 = compute(d["marks"], d["items"], d["copo"], d["survey"])
    assert (r.co_table["final_level"].round(6) == r0.co_table["final_level"].round(6)).all()
    r.to_excel(tmp_path / "report.xlsx")
    assert "CO attainment" in pd.ExcelFile(tmp_path / "report.xlsx").sheet_names


def test_cli_run(tmp_path):
    wb = tmp_path / "course.xlsx"
    assert cli_main(["template", str(wb)]) == 0
    assert cli_main(["run", str(wb), "-o", str(tmp_path / "out.xlsx"), "--target", "50"]) == 0
    assert (tmp_path / "out.xlsx").exists()


def test_app_runs():
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file(os.path.join(ROOT, "src", "siddhi_obe", "app.py"), default_timeout=60).run()
    assert not at.exception
    assert any("COs attained" in m.label for m in at.metric)
