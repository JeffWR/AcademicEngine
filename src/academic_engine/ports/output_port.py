"""
output_port.py — The single door out of this module.

IN:  OutputPortInput  (today_items, progress_report)
OUT: EngineOutput     (pushed_items, rejected_items, progress_report)

This port calls ShieldProxy, splits its result into accepted/rejected,
and returns the EngineOutput that Project Hub will read.
Rejected items are NOT returned here — engine.py loops them back
to the Planner before this port is called again.
"""

from academic_engine.types import (
    EngineOutput,
    OutputPortInput,
    ShieldResult,
)


def run(port_input: OutputPortInput, shield_result: ShieldResult) -> EngineOutput:
    # STUB: real version packages and serialises for Project Hub.
    return EngineOutput(
        pushed_items=shield_result.accepted,
        rejected_items=shield_result.rejected,
        progress_report=port_input.progress_report,
    )
