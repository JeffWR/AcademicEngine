"""
output_port.py — The single door out of this module.

IN:  OutputPortInput  (today_items, progress_report) + ShieldResult
OUT: EngineOutput     (pushed_items, rejected_items, progress_report)

It only delivers and reports; it decides nothing. By the time it is called,
engine.py has already pushed today's items and replanned around rejections.
"""

from academic_engine.types import (
    EngineOutput,
    OutputPortInput,
    ShieldResult,
)


def run(port_input: OutputPortInput, shield_result: ShieldResult) -> EngineOutput:
    return EngineOutput(
        pushed_items=port_input.today_items,
        rejected_items=shield_result.rejected,
        progress_report=port_input.progress_report,
    )
