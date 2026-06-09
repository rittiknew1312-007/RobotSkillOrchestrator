"""
Learning module for fleet-wide skill optimization.

This module provides:
- Pattern mining from execution traces
- Skill parameter optimization
- Failure prediction
- Transfer learning between robot types
"""

from neuraflow.learning.pattern_miner import ExecutionPatternMiner

__all__ = ["ExecutionPatternMiner"]
