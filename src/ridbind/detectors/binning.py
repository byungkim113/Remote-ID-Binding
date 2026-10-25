"""Per-packet cross-receiver differences, averaged into time bins."""
from __future__ import annotations

import numpy as np

from ridbind.channel.simulate import Observations


def receiver_pairs(n_rx: int) -> tuple[np.ndarray, np.ndarray]:
    i, j = np.triu_indices(n_rx, k=1)
    return i, j


def pairwise_diffs(obs: Observations, bin_s: float, duration_s: float) -> np.ndarray:
    """(n_bins, n_pairs) mean of y_i - y_j per bin; NaN where no packet reached both.

    Differences are formed within a packet, so any offset common to all receptions
    of that packet, such as the transmit power, cancels.
    """
    n_bins = int(np.ceil(duration_s / bin_s))
    i, j = receiver_pairs(obs.n_rx)
    if len(obs.packet) == 0:
        return np.full((n_bins, len(i)), np.nan)
    pk_ids, pk_idx = np.unique(obs.packet, return_inverse=True)
    v = np.full((len(pk_ids), obs.n_rx), np.nan)
    v[pk_idx, obs.rx] = obs.rssi
    t_pk = np.zeros(len(pk_ids))
    t_pk[pk_idx] = obs.t
    d = v[:, i] - v[:, j]
    b = np.minimum((t_pk // bin_s).astype(int), n_bins - 1)
    ok = ~np.isnan(d)
    sums = np.zeros((n_bins, len(i)))
    cnts = np.zeros((n_bins, len(i)))
    np.add.at(sums, b, np.where(ok, d, 0.0))
    np.add.at(cnts, b, ok.astype(float))
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(cnts > 0, sums / cnts, np.nan)


def bin_centers(bin_s: float, duration_s: float) -> np.ndarray:
    n_bins = int(np.ceil(duration_s / bin_s))
    return (np.arange(n_bins) + 0.5) * bin_s
