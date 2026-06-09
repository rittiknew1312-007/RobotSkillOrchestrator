"""
Safety module for formal verification and constraint validation.

This module provides:
- Formal verification using Z3 SMT solver
- Mathematical proofs of safety properties
- Trajectory collision detection
- Precondition verification
"""

from neuraflow.safety.formal_verifier import FormalSafetyVerifier

__all__ = ["FormalSafetyVerifier"]
