"""Small exact statistics shared by the matcher and the scorecard."""
from __future__ import annotations

from scipy.stats import beta


def cp_upper(k: int, m: int, conf: float = 0.95) -> float:
    """Exact one-sided Clopper-Pearson upper bound on a binomial share: k errors in m trials."""
    if m <= 0 or k >= m:
        return 1.0
    return float(beta.ppf(conf, k + 1, m - k))
