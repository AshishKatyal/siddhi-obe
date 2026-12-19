# Siddhi: CO-PO attainment for outcome-based education

**Siddhi** (सिद्धि, "attainment") calculates course outcome (CO) and programme outcome (PO/PSO) attainment from a
marks sheet and a CO-PO mapping, and produces an Excel report with charts for NBA/NAAC documentation.
Every rule is configurable, with defaults that follow common NBA practice. It runs **offline on your own computer**,
so student marks never leave your institution.

"Get the Items sheet from your question paper with Pariksha."

## Install and run

```bash
python -m venv .venv
.venv\Scripts\activate                 # Windows   (macOS/Linux: source .venv/bin/activate)
pip install siddhi_obe-0.1.0-py3-none-any.whl     # once published: pip install siddhi-obe

siddhi-obe                             # opens the app in your browser
siddhi-obe template mycourse.xlsx      # example workbook to fill in
siddhi-obe run mycourse.xlsx -o report.xlsx
```

On Windows you can double-click `run_siddhi.bat` instead.

## Your input

One Excel workbook with these sheets (or separate CSV/Excel files):

| Sheet | One row per | Columns |
|---|---|---|
| **Marks** | student | roll number first, then one column per item (blank or `AB` = absent) |
| **Items** | question / test / assignment | `item`, `assessment`, `max_marks`, `co` |
| **CO-PO** | course outcome | `CO`, then `PO1` … `PO12`, `PSO1` … with 1, 2, 3 or blank |
| **Survey** *(optional)* | CO, or student | `co`, `rating` (average), or one column per CO |

In **Items**, `co` can be `CO1`, `CO1,CO2` (marks split equally) or `ALL` (for example an end-semester total
with no question-wise CO mapping). Assessments named ESE, SEE or End Sem count as **external**; all others as
**internal**. You can change those names.

## Method (defaults in brackets, all configurable)

1. For each student, CO and component (internal / external): % = marks on items mapped to the CO ÷ their maximum × 100.
2. The student attains the CO in that component if % ≥ **target** [60%].
3. % of students attaining → **level** [≥ 70% → 3, ≥ 60% → 2, ≥ 50% → 1, else 0].
4. **Direct level** = internal weight × internal level + external weight × external level [0.4 / 0.6].
5. **Indirect level** = average survey rating ÷ scale maximum × 3 [scale 5].
6. **Final CO level** = direct weight × direct + indirect weight × indirect [0.8 / 0.2]; direct only without a survey.
7. **PO level** = Σ(final CO level × CO-PO strength) ÷ Σ(CO-PO strength) over COs mapped to that PO.
8. A CO is **attained** if its final level ≥ the **CO target level** [2].

Absent students are left out of an item by default (or counted as 0 if you choose).

Change settings in the app's sidebar, or on the command line:

```bash
siddhi-obe run course.xlsx --target 50 --levels 60,50,40 --weights 0.3,0.7 --direct-indirect 0.9,0.1 -o report.xlsx
```

Or in Python:

```python
import siddhi_obe as so
data = so.read_workbook("course.xlsx")
result = so.compute(data["marks"], data["items"], data["copo"], data.get("survey"), so.Config(target_percent=50))
print(result.summary())
result.to_excel("report.xlsx")
```

## The report

An Excel workbook with: Summary · CO attainment (attained COs in green, gaps in orange, with a chart) ·
PO attainment (with a chart and the COs behind each PO) · CO-PO mapping · Student-wise CO % · Settings used ·
Method and warnings. Including the settings and method makes the numbers easy to audit.

## Things to know

* When the end-semester exam is mapped to `ALL`, every CO gets the same external level. This is common practice
  when question-wise ESE marks are not available, but question-wise mapping is more informative where possible.
* Institutions differ in thresholds and weights. Check the defaults against your own OBE policy before submitting reports.
* Only the built-in made-up example is included. `.gitignore` excludes `.xlsx`/`.csv` files so real marks are never committed.

## Tests

```bash
pip install -e ".[dev]"
python -m pytest tests/
```

The tests include a small course worked out by hand, step by step, against which the engine is checked.

## Licence

MIT. See `LICENSE`.
