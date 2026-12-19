"""Read and check the input tables.

items  : one row per assessment item (question/test/assignment)
         columns: item, assessment, max_marks, co      (co can be "CO1", "CO1,CO2" or "ALL")
marks  : one row per student; first column = student id; other columns = item names from `items`
copo   : one row per CO; first column = CO; other columns = PO1..PO12, PSO1.. with 1/2/3 (blank or 0 = not mapped)
survey : optional course exit survey, either columns `co, rating` (average per CO)
         or one row per student with one column per CO (ratings are averaged)
"""
from __future__ import annotations

import re
from pathlib import Path

import pandas as pd

ITEM_COLUMNS = {"item", "assessment", "max_marks", "co"}


class InputError(ValueError):
    """A problem in the input files that the user needs to fix."""


def _norm_co(label) -> str:
    return re.sub(r"\s+", "", str(label)).upper()


def _clean_headers(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df.columns = [str(c).strip() for c in df.columns]
    return df.dropna(how="all")


def read_table(source, sheet: str | None = None) -> pd.DataFrame:
    """CSV or Excel file (path or uploaded file object) -> DataFrame."""
    if isinstance(source, pd.DataFrame):
        return source.copy()
    name = getattr(source, "name", str(source)).lower()
    if name.endswith((".xlsx", ".xlsm", ".xls")):
        return pd.read_excel(source, sheet_name=sheet or 0)
    return pd.read_csv(source)


def read_workbook(path) -> dict[str, pd.DataFrame]:
    """One Excel workbook with sheets Marks, Items, CO-PO and (optional) Survey."""
    sheets = pd.read_excel(path, sheet_name=None)
    lookup = {re.sub(r"[^a-z]", "", k.lower()): v for k, v in sheets.items()}
    out = {}
    for key, names in {"marks": ["marks"], "items": ["items", "questions"], "copo": ["copo", "mapping"],
                       "survey": ["survey", "indirect", "courseexitsurvey"]}.items():
        for n in names:
            if n in lookup:
                out[key] = lookup[n]
                break
    missing = [k for k in ("marks", "items", "copo") if k not in out]
    if missing:
        raise InputError(f"Workbook is missing sheet(s): {', '.join(missing)}. Found: {', '.join(sheets)}")
    return out


def prepare_items(items: pd.DataFrame, cos: list[str]) -> pd.DataFrame:
    items = _clean_headers(items)
    items.columns = [c.lower().replace(" ", "_") for c in items.columns]
    missing = ITEM_COLUMNS - set(items.columns)
    if missing:
        raise InputError(f"Items table needs columns item, assessment, max_marks, co. Missing: {', '.join(sorted(missing))}")
    items["item"] = items["item"].astype(str).str.strip()
    items["assessment"] = items["assessment"].astype(str).str.strip()
    items["max_marks"] = pd.to_numeric(items["max_marks"], errors="coerce")
    if items["max_marks"].isna().any() or (items["max_marks"] <= 0).any():
        bad = items.loc[items["max_marks"].isna() | (items["max_marks"] <= 0), "item"].tolist()
        raise InputError(f"max_marks must be a positive number. Check items: {bad}")
    if items["item"].duplicated().any():
        raise InputError(f"Item names must be unique. Repeated: {items.loc[items['item'].duplicated(), 'item'].tolist()}")

    rows = []
    for r in items.itertuples(index=False):
        raw = str(r.co).strip()
        targets = cos if raw.upper() == "ALL" else [_norm_co(c) for c in re.split(r"[,;/]+", raw) if c.strip()]
        unknown = [c for c in targets if c not in cos]
        if unknown:
            raise InputError(f"Item '{r.item}' is mapped to {unknown}, which are not in the CO-PO table ({', '.join(cos)}).")
        share = 1 / len(targets)  # an item mapped to several COs is split equally between them
        for co in targets:
            rows.append({"item": r.item, "assessment": r.assessment, "co": co, "max_marks": r.max_marks, "share": share})
    return pd.DataFrame(rows)


def prepare_marks(marks: pd.DataFrame, items: pd.DataFrame) -> pd.DataFrame:
    marks = _clean_headers(marks)
    id_col = marks.columns[0]
    marks = marks.rename(columns={id_col: "student"})
    marks["student"] = marks["student"].astype(str).str.strip()
    needed = items["item"].unique().tolist()
    missing = [c for c in needed if c not in marks.columns]
    if missing:
        raise InputError(f"Marks sheet has no column for item(s): {missing}. Column names must match the Items table.")
    for c in needed:
        marks[c] = pd.to_numeric(marks[c].replace({"AB": None, "ab": None, "A": None, "-": None}), errors="coerce")
    limits = items.drop_duplicates("item").set_index("item")["max_marks"]
    over = [(c, float(marks[c].max())) for c in needed if marks[c].max() > limits[c] + 1e-9]
    if over:
        raise InputError("Some marks are above the maximum: " + ", ".join(f"{c} (max {limits[c]:g}, found {m:g})" for c, m in over))
    if (marks[needed] < 0).any().any():
        raise InputError("Marks cannot be negative.")
    return marks[["student"] + needed]


def prepare_copo(copo: pd.DataFrame) -> pd.DataFrame:
    copo = _clean_headers(copo)
    co_col = copo.columns[0]
    copo = copo.rename(columns={co_col: "co"})
    copo["co"] = copo["co"].map(_norm_co)
    outcome_cols = [c for c in copo.columns if c != "co"]
    for c in outcome_cols:
        copo[c] = pd.to_numeric(copo[c].replace({"-": None}), errors="coerce").fillna(0)
        if not copo[c].isin([0, 1, 2, 3]).all():
            raise InputError(f"CO-PO values must be 1, 2, 3 or blank. Check column {c}.")
    if copo["co"].duplicated().any():
        raise InputError("Each CO must appear once in the CO-PO table.")
    return copo.set_index("co")


def prepare_survey(survey: pd.DataFrame | None, cos: list[str]) -> pd.Series | None:
    """Average rating per CO (a Series indexed by CO), or None."""
    if survey is None or len(survey) == 0:
        return None
    survey = _clean_headers(survey)
    lower = {c.lower(): c for c in survey.columns}
    if "co" in lower and "rating" in lower:
        s = survey[[lower["co"], lower["rating"]]].copy()
        s.columns = ["co", "rating"]
        s["co"] = s["co"].map(_norm_co)
        s["rating"] = pd.to_numeric(s["rating"], errors="coerce")
        return s.groupby("co")["rating"].mean()
    co_cols = [c for c in survey.columns if _norm_co(c) in cos]
    if not co_cols:
        raise InputError("Survey must have columns 'co' and 'rating', or one column per CO (CO1, CO2 ...).")
    means = survey[co_cols].apply(pd.to_numeric, errors="coerce").mean()
    means.index = [_norm_co(c) for c in means.index]
    return means


def write_template(path: str | Path) -> Path:
    """Write an example workbook that users can copy and fill in."""
    from .sample import sample_inputs

    data = sample_inputs()
    path = Path(path)
    with pd.ExcelWriter(path, engine="openpyxl") as xl:
        data["marks"].to_excel(xl, sheet_name="Marks", index=False)
        data["items"].to_excel(xl, sheet_name="Items", index=False)
        data["copo"].to_excel(xl, sheet_name="CO-PO", index=False)
        data["survey"].to_excel(xl, sheet_name="Survey", index=False)
        pd.DataFrame({"Instructions": [
            "Marks: first column = student roll number; one column per item. Leave blank or write AB if absent.",
            "Items: one row per item. 'co' can be CO1, or CO1,CO2 (marks split equally), or ALL (e.g. end-semester total).",
            "Items: 'assessment' names such as CIA1, CIA2, Assignment, ESE. ESE/SEE/End Sem count as external by default.",
            "CO-PO: one row per CO; columns PO1..PO12, PSO1..; values 1, 2, 3 or blank.",
            "Survey (optional): columns co and rating (average, e.g. on a 1-5 scale), or one column per CO with each student's rating.",
        ]}).to_excel(xl, sheet_name="Read me", index=False)
    return path
