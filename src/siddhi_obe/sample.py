"""A made-up course (60 students, 5 COs) to try the tool and to show the expected file layout."""
from __future__ import annotations

import numpy as np
import pandas as pd


def sample_inputs(seed: int = 11) -> dict[str, pd.DataFrame]:
    rng = np.random.default_rng(seed)
    items = pd.DataFrame([
        ("CIA1_Q1", "CIA1", 10, "CO1"), ("CIA1_Q2", "CIA1", 10, "CO1"), ("CIA1_Q3", "CIA1", 10, "CO2"),
        ("CIA2_Q1", "CIA2", 10, "CO3"), ("CIA2_Q2", "CIA2", 10, "CO4"), ("CIA2_Q3", "CIA2", 10, "CO3,CO4"),
        ("Assignment1", "Assignment", 10, "CO1,CO2"), ("Assignment2", "Assignment", 10, "CO3"),
        ("Quiz", "Quiz", 10, "CO5"), ("Mini_Project", "Project", 20, "CO5"),
        ("ESE", "ESE", 70, "ALL"),
    ], columns=["item", "assessment", "max_marks", "co"])

    n = 60
    ability = rng.normal(0.72, 0.15, n)
    difficulty = {"CIA1_Q1": 0.05, "CIA1_Q2": -0.05, "CIA1_Q3": -0.02, "CIA2_Q1": 0.0, "CIA2_Q2": -0.12,
                  "CIA2_Q3": -0.08, "Assignment1": 0.15, "Assignment2": 0.12, "Quiz": -0.04,
                  "Mini_Project": 0.1, "ESE": -0.06}
    marks = {"Roll No": [f"STU{i:03d}" for i in range(1, n + 1)]}
    for r in items.itertuples():
        frac = np.clip(ability + difficulty[r.item] + rng.normal(0, 0.1, n), 0, 1)
        marks[r.item] = np.round(frac * r.max_marks * 2) / 2  # half marks
    marks = pd.DataFrame(marks).astype(object)
    for i, col in [(4, "CIA1_Q2"), (17, "CIA2_Q1"), (17, "CIA2_Q2"), (17, "CIA2_Q3"), (33, "Quiz")]:
        marks.loc[i, col] = "AB"  # absent

    outcomes = [f"PO{i}" for i in range(1, 13)] + ["PSO1", "PSO2"]
    mapping = {
        "CO1": [3, 2, 1, None, None, None, None, None, None, None, None, 1, 2, None],
        "CO2": [3, 3, 2, 1, None, None, None, None, None, None, None, 1, 2, 1],
        "CO3": [2, 3, 3, 2, 2, None, None, None, None, None, None, 2, 3, 2],
        "CO4": [2, 2, 3, 3, 3, 1, None, None, 1, None, None, 2, 2, 3],
        "CO5": [1, 2, 3, 2, 3, 2, 1, 2, 3, 3, 2, 3, 2, 3],
    }
    copo = pd.DataFrame([[co] + vals for co, vals in mapping.items()], columns=["CO"] + outcomes)
    survey = pd.DataFrame({"co": ["CO1", "CO2", "CO3", "CO4", "CO5"], "rating": [4.2, 3.9, 3.6, 3.1, 4.0]})
    return {"marks": marks, "items": items, "copo": copo, "survey": survey}
