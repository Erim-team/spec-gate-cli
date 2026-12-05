"""Verification gates for terminal coding-agent workflows."""

from .runner import GateResult, RunSummary, run_gate, run_spec
from .schema import Gate, Spec, SpecError, load_spec, validate_mapping

__all__ = [
    "Gate",
    "GateResult",
    "RunSummary",
    "Spec",
    "SpecError",
    "load_spec",
    "run_gate",
    "run_spec",
    "validate_mapping",
]

__version__ = "0.1.0"
