"""Deterministic 5D-to-2D projection for HTML5 Canvas population visualization.

This module maps 5-dimensional irrigation decision vectors X = [x1, x2, x3, x4, x5]
onto a reproducible 2D coordinate plane using a fixed orthonormal circular-harmonic
basis (RadViz-style pentagonal basis in R^5). It never mutates X, never uses random
numbers, and never alters objective or constraint calculations.
"""

from dataclasses import dataclass

import numpy as np

from app.core.domain import AgriculturalDomain
from app.schemas.farm import FarmScenario


@dataclass(frozen=True)
class ProjectedPoint:
    """2D visualization coordinates paired with the preserved 5D decision vector."""

    u: float
    v: float
    normalized_u: float
    normalized_v: float
    decision_vector: tuple[float, float, float, float, float]


class DeterministicProjection:
    """Stateless, deterministic linear projection from 5D irrigation space to 2D canvas space."""

    def __init__(self, scenario: FarmScenario) -> None:
        domain = AgriculturalDomain(scenario)
        self._min_bounds = domain.min_irrigation_mm.copy()
        self._span = domain.irrigation_span_mm.copy()

        # Orthonormal 2D harmonic basis for 5 zones placed symmetrically at 2*pi*k/5.
        angles = (2.0 * np.pi / 5.0) * np.arange(5, dtype=np.float64)
        scale = np.sqrt(2.0 / 5.0)
        self._basis_u = scale * np.cos(angles)
        self._basis_v = scale * np.sin(angles)

        # Exact theoretical max absolute projection coordinate for centered z in [-0.5, 0.5]^5:
        # max |sum_i b_i * z_i| = 0.5 * sum_i |b_i|
        self._max_abs_u = float(0.5 * np.sum(np.abs(self._basis_u)))
        self._max_abs_v = float(0.5 * np.sum(np.abs(self._basis_v)))

    @property
    def basis_matrix(self) -> np.ndarray:
        """Return a copy of the 2x5 orthonormal projection basis matrix."""
        return np.vstack([self._basis_u.copy(), self._basis_v.copy()])

    def project(self, decision_vector: np.ndarray | list[float]) -> ProjectedPoint:
        """Project a single 5D decision vector to deterministic 2D coordinates.

        Does not mutate `decision_vector` and preserves all 5 original values.
        """
        x = np.array(decision_vector, dtype=np.float64, copy=True)
        if x.shape != (5,):
            raise ValueError(f"Expected 5D vector for projection, got shape {x.shape}.")

        # Center normalized [0, 1] coordinates around 0.5 so midpoint maps to (0, 0).
        z_centered = ((x - self._min_bounds) / self._span) - 0.5
        u = float(np.dot(self._basis_u, z_centered))
        v = float(np.dot(self._basis_v, z_centered))

        # Map into [0, 1] canvas-friendly coordinates (clamped only if X was out-of-bounds).
        norm_u = float(np.clip(0.5 + (u / (2.0 * self._max_abs_u)), 0.0, 1.0))
        norm_v = float(np.clip(0.5 + (v / (2.0 * self._max_abs_v)), 0.0, 1.0))

        return ProjectedPoint(
            u=u,
            v=v,
            normalized_u=norm_u,
            normalized_v=norm_v,
            decision_vector=(float(x[0]), float(x[1]), float(x[2]), float(x[3]), float(x[4])),
        )

    def project_batch(self, population: np.ndarray | list[list[float]]) -> list[ProjectedPoint]:
        """Project a batch of 5D vectors deterministically."""
        arr = np.asarray(population, dtype=np.float64)
        if arr.ndim != 2 or arr.shape[1] != 5:
            raise ValueError(f"Expected shape (N, 5) for batch projection, got {arr.shape}.")
        return [self.project(row) for row in arr]
