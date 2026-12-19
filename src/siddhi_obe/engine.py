"""CO and PO attainment.

1. For each student, CO and component (internal / external):
       percent = marks scored on items mapped to the CO / maximum marks of those items x 100
2. A student attains the CO in that component if percent >= target_percent (default 60%).
3. % of students attaining -> level 0-3 (default: >=70% -> 3, >=60% -> 2, >=50% -> 1).
4. Direct level   = internal_weight x internal level + external_weight x external level
   (if a CO has no items in one component, the other component is used alone).
5. Indirect level = average survey rating / survey_scale_max x 3
6. Final CO level = direct_weight x direct + indirect_weight x indirect (direct alone if no survey for that CO).
7. PO level = sum(final CO level x CO-PO mapping) / sum(CO-PO mapping) over the COs mapped to that PO.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd

from .config import Config
from .inputs import prepare_copo, prepare_items, prepare_marks, prepare_survey


@dataclass
class Result:
    config: Config
    student_co: pd.DataFrame          # student x (component, CO) -> percent
    co_table: pd.DataFrame            # one row per CO
    po_table: pd.DataFrame            # one row per PO/PSO
    copo: pd.DataFrame
    warnings: list[str] = field(default_factory=list)

    def to_excel(self, path) -> None:
        from .report import write_excel

        write_excel(self, path)

    def summary(self) -> str:
        d = self.config.decimals
        lines = ["CO attainment (final level, 0-3):"]
        for co, r in self.co_table.iterrows():
            mark = "attained" if r["attained"] else "NOT attained"
            lines.append(f"  {co}: {r['final_level']:.{d}f}  ({mark})")
        lines.append("PO/PSO attainment (0-3):")
        for po, r in self.po_table.iterrows():
            value = "not mapped" if pd.isna(r["attainment"]) else f"{r['attainment']:.{d}f}"
            lines.append(f"  {po}: {value}")
        return "\n".join(lines + [f"Warning: {w}" for w in self.warnings])


def _component(assessment: str, config: Config) -> str:
    ext = {a.upper().replace(" ", "") for a in config.external_assessments}
    return "external" if assessment.upper().replace(" ", "") in ext else "internal"


def compute(marks: pd.DataFrame, items: pd.DataFrame, copo: pd.DataFrame,
            survey: pd.DataFrame | None = None, config: Config | None = None) -> Result:
    config = config or Config()
    config.validate()
    warnings: list[str] = []

    copo_t = prepare_copo(copo)
    cos = copo_t.index.tolist()
    items_t = prepare_items(items, cos)
    marks_t = prepare_marks(marks, items_t)
    survey_t = prepare_survey(survey, cos)
    items_t["component"] = items_t["assessment"].map(lambda a: _component(a, config))

    # --- step 1: percent per student, CO and component
    scores = marks_t.set_index("student")
    pct = {}
    for (component, co), grp in items_t.groupby(["component", "co"]):
        scored = pd.Series(0.0, index=scores.index)
        maximum = pd.Series(0.0, index=scores.index)
        for r in grp.itertuples(index=False):
            col = scores[r.item]
            present = col.notna() | config.blank_as_zero
            scored += col.fillna(0) * r.share
            maximum += present.astype(float) * r.max_marks * r.share
        pct[(component, co)] = (scored / maximum.where(maximum > 0)) * 100
    student_co = pd.DataFrame(pct).sort_index(axis=1)
    student_co.columns.names = ["component", "co"]

    # --- steps 2-6: per CO
    rows = []
    for co in cos:
        row = {"co": co}
        levels, weights = [], []
        for component, weight in (("internal", config.internal_weight), ("external", config.external_weight)):
            if (component, co) not in student_co:
                row[f"{component}_students"] = 0
                row[f"{component}_percent_attained"] = float("nan")
                row[f"{component}_level"] = float("nan")
                continue
            s = student_co[(component, co)].dropna()
            share = float((s >= config.target_percent).mean() * 100) if len(s) else float("nan")
            level = config.level_for(share) if len(s) else float("nan")
            row[f"{component}_students"] = int(len(s))
            row[f"{component}_percent_attained"] = share
            row[f"{component}_level"] = level
            if len(s):
                levels.append(level)
                weights.append(weight)
        if not levels:
            warnings.append(f"{co} has no assessment items, so it cannot be assessed.")
            direct = float("nan")
        else:
            direct = sum(l * w for l, w in zip(levels, weights)) / sum(weights)
            if len(levels) == 1:
                warnings.append(f"{co} is assessed in only one component; its direct level uses that component alone.")
        row["direct_level"] = direct

        if survey_t is not None and co in survey_t and pd.notna(survey_t[co]):
            indirect = min(3.0, max(0.0, survey_t[co] / config.survey_scale_max * 3))
            row["survey_rating"] = float(survey_t[co])
            row["indirect_level"] = indirect
            row["final_level"] = config.direct_weight * direct + config.indirect_weight * indirect
        else:
            row["survey_rating"] = float("nan")
            row["indirect_level"] = float("nan")
            row["final_level"] = direct
            if survey_t is not None:
                warnings.append(f"No survey rating for {co}; its final level uses direct attainment only.")
        row["target_level"] = config.co_target_level
        row["attained"] = bool(pd.notna(row["final_level"]) and row["final_level"] >= config.co_target_level)
        row["gap"] = max(0.0, config.co_target_level - row["final_level"]) if pd.notna(row["final_level"]) else float("nan")
        rows.append(row)
    co_table = pd.DataFrame(rows).set_index("co")

    # --- step 7: PO / PSO attainment
    po_rows = []
    final = co_table["final_level"]
    for po in copo_t.columns:
        mapping = copo_t[po]
        mapped = mapping[(mapping > 0) & final.notna()]
        if mapped.empty:
            po_rows.append({"po": po, "attainment": float("nan"), "percent": float("nan"), "mapped_cos": ""})
            continue
        value = float((final[mapped.index] * mapped).sum() / mapped.sum())
        po_rows.append({"po": po, "attainment": value, "percent": value / 3 * 100,
                        "mapped_cos": ", ".join(f"{c}({int(m)})" for c, m in mapped.items())})
    po_table = pd.DataFrame(po_rows).set_index("po")

    return Result(config=config, student_co=student_co, co_table=co_table, po_table=po_table,
                  copo=copo_t, warnings=list(dict.fromkeys(warnings)))
