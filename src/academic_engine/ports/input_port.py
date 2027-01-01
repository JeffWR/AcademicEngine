"""
input_port.py — The single door into this module.

IN:  EngineInput
OUT: EngineInput  (same object; this layer only validates shape)

Project Hub calls run(engine_input) and gets back the same value
if the shape is valid. The module never calls out — it only receives.
"""

from academic_engine.types import EngineInput


def run(engine_input: EngineInput) -> EngineInput:
    # STUB: real version will validate required fields and raise
    # clear errors before anything else runs.
    return engine_input
