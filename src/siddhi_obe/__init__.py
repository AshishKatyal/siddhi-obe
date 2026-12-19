"""Siddhi (siddhi-obe): automatic CO-PO attainment for outcome-based education (NBA/NAAC)."""

from .config import Config
from .engine import Result, compute
from .inputs import InputError, read_table, read_workbook, write_template
from .sample import sample_inputs

__version__ = "0.1.0"
__all__ = ["Config", "Result", "compute", "InputError", "read_table", "read_workbook", "write_template",
           "sample_inputs", "__version__"]
