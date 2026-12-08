"""Pair scorer, calibration and the stated-limit threshold (proposal section 4.4).

Owner: Atharva Soundankar (Formulation). v0 drafted with Claude Code for the interim
report; Atharva reviews and owns it from milestone M2.

  1. A model scores each candidate pair (LightGBM; logistic regression as the baseline).
  2. Isotonic regression, fitted on a separate calibration half, turns scores into probabilities.
  3. The threshold is the smallest grid value whose exact Clopper-Pearson upper bound on the
     share of wrong automatic matches is within the limit alpha, at level delta / |grid|
     (equation 3). If no threshold qualifies, nothing is matched automatically.
"""
from __future__ import annotations

import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from src.common.stats import cp_upper

GRID = np.round(np.linspace(0.50, 1.00, 101), 3)


class PairScorer:
    def __init__(self, kind: str, seed: int = 7):
        self.kind = kind
        if kind == "lgbm":
            self.model = lgb.LGBMClassifier(n_estimators=300, learning_rate=0.05, num_leaves=31,
                                            min_child_samples=40, subsample=0.8, subsample_freq=1,
                                            colsample_bytree=0.9, random_state=seed, verbose=-1)
        elif kind == "logreg":
            self.model = make_pipeline(StandardScaler(), LogisticRegression(max_iter=3000, C=1.0))
        else:
            raise ValueError(kind)
        self.iso: IsotonicRegression | None = None

    def fit(self, X: pd.DataFrame, y: pd.Series) -> "PairScorer":
        self.model.fit(X, y)
        return self

    def raw(self, X: pd.DataFrame) -> np.ndarray:
        return self.model.predict_proba(X)[:, 1]

    def calibrate(self, X: pd.DataFrame, y: pd.Series) -> "PairScorer":
        self.iso = IsotonicRegression(y_min=0.0, y_max=1.0, out_of_bounds="clip")
        self.iso.fit(self.raw(X), y)
        return self

    def proba(self, X: pd.DataFrame) -> np.ndarray:
        return self.iso.predict(self.raw(X))


def select_threshold(p: np.ndarray, y: np.ndarray, alpha: float, delta: float = 0.05,
                     grid: np.ndarray = GRID) -> tuple[float | None, pd.DataFrame]:
    """Equation (3): the smallest lambda with U(k(lambda), m(lambda), delta/|grid|) <= alpha."""
    level = 1 - delta / len(grid)
    rows = []
    for lam in grid:
        sel = p >= lam
        m = int(sel.sum())
        k = int((y[sel] == 0).sum())
        rows.append({"lambda": float(lam), "m": m, "k": k, "upper": cp_upper(k, m, level)})
    table = pd.DataFrame(rows)
    ok = table[(table["upper"] <= alpha) & (table["m"] > 0)]
    return (float(ok["lambda"].min()) if len(ok) else None), table
