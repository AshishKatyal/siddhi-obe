"""Excel report: summary, CO and PO tables with charts, student-wise percentages, settings and method."""
from __future__ import annotations

import pandas as pd
from openpyxl.chart import BarChart, Reference
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

HEADER = PatternFill("solid", fgColor="1F4E79")
GOOD = PatternFill("solid", fgColor="E2EFDA")
BAD = PatternFill("solid", fgColor="FCE4D6")

METHOD = [
    "1. For each student, CO and component (internal/external): % = marks scored on items mapped to the CO / maximum of those items x 100.",
    "2. A student attains the CO in that component if % >= target percent.",
    "3. % of students attaining is converted to a level 0-3 using the level thresholds.",
    "4. Direct level = internal weight x internal level + external weight x external level (one component alone if the other has no items).",
    "5. Indirect level = average survey rating / survey scale maximum x 3.",
    "6. Final CO level = direct weight x direct level + indirect weight x indirect level (direct only if no survey for that CO).",
    "7. PO/PSO level = sum(final CO level x CO-PO mapping) / sum(CO-PO mapping) over the COs mapped to it.",
    "Items mapped to several COs are split equally between them; items mapped to ALL count for every CO.",
]


def _style(ws, df_rows: int, n_cols: int) -> None:
    for c in range(1, n_cols + 1):
        cell = ws.cell(row=1, column=c)
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = HEADER
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        ws.column_dimensions[get_column_letter(c)].width = 16
    ws.column_dimensions["A"].width = 14
    ws.freeze_panes = "B2"
    ws.row_dimensions[1].height = 32


def _bar_chart(ws, title: str, y_title: str, cats_col: int, val_col: int, n: int, anchor: str) -> None:
    chart = BarChart()
    chart.title = title
    chart.y_axis.title = y_title
    chart.y_axis.scaling.min = 0
    chart.y_axis.scaling.max = 3
    chart.legend = None
    chart.add_data(Reference(ws, min_col=val_col, min_row=1, max_row=n + 1), titles_from_data=True)
    chart.set_categories(Reference(ws, min_col=cats_col, min_row=2, max_row=n + 1))
    chart.height, chart.width = 7.5, 16
    ws.add_chart(chart, anchor)


def write_excel(result, path) -> None:
    cfg, d = result.config, result.config.decimals
    co = result.co_table.copy()
    co["attained"] = co["attained"].map({True: "Yes", False: "No"})
    co_out = co.rename(columns=lambda c: c.replace("_", " ").capitalize()).round(d)
    po_out = result.po_table.rename(columns={"attainment": "Attainment (0-3)", "percent": "Attainment %",
                                             "mapped_cos": "Mapped COs (strength)"}).round(d)
    co_out.index.name = "CO"
    po_out.index.name = "PO / PSO"
    stu = result.student_co.copy()
    stu.columns = [f"{co} {comp}" for comp, co in stu.columns]
    stu = stu[sorted(stu.columns, key=lambda c: (c.split()[0], c.split()[1]))].round(d)

    with pd.ExcelWriter(path, engine="openpyxl") as xl:
        summary = pd.DataFrame({
            "Item": ["Students", "Course outcomes", "COs attained", "COs not attained", "Target % per student",
                     "CO target level", "Average final CO level", "Survey used"],
            "Value": [len(result.student_co), len(co), int((co["attained"] == "Yes").sum()),
                      ", ".join(co.index[co["attained"] == "No"]) or "none", cfg.target_percent,
                      cfg.co_target_level, round(float(co["final_level"].mean()), d),
                      "yes" if co["survey_rating"].notna().any() else "no"],
        })
        summary.to_excel(xl, sheet_name="Summary", index=False)
        co_out.to_excel(xl, sheet_name="CO attainment")
        po_out.to_excel(xl, sheet_name="PO attainment")
        result.copo.replace(0, "").to_excel(xl, sheet_name="CO-PO mapping")
        stu.index.name = "Student"
        stu.to_excel(xl, sheet_name="Student CO %")
        settings = pd.DataFrame(list(cfg.to_dict().items()), columns=["Setting", "Value"])
        settings["Value"] = settings["Value"].astype(str)
        settings.to_excel(xl, sheet_name="Settings", index=False)
        notes = pd.DataFrame({"Method": METHOD + [""] + [f"Warning: {w}" for w in result.warnings]})
        notes.to_excel(xl, sheet_name="Method and notes", index=False)

        wb = xl.book
        for name in wb.sheetnames:
            ws = wb[name]
            _style(ws, ws.max_row, ws.max_column)
        wb["Summary"].column_dimensions["A"].width = 26
        wb["Summary"].column_dimensions["B"].width = 30
        wb["Method and notes"].column_dimensions["A"].width = 140
        wb["Settings"].column_dimensions["A"].width = 24
        wb["Settings"].column_dimensions["B"].width = 60

        ws = wb["CO attainment"]
        headers = [c.value for c in ws[1]]
        final_col = headers.index("Final level") + 1
        att_col = headers.index("Attained") + 1
        for r in range(2, ws.max_row + 1):
            fill = GOOD if ws.cell(r, att_col).value == "Yes" else BAD
            for c in range(1, ws.max_column + 1):
                ws.cell(r, c).fill = fill
        _bar_chart(ws, "Final CO attainment level", "Level (0-3)", 1, final_col, len(co), f"A{len(co) + 4}")

        ws = wb["PO attainment"]
        ws.column_dimensions["D"].width = 48
        _bar_chart(ws, "PO / PSO attainment", "Level (0-3)", 1, 2, len(po_out), f"A{len(po_out) + 4}")
