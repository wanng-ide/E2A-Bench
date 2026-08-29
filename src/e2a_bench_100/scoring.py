"""Aggregate E2A response metrics."""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
import pandas as pd


DIRECTIONAL_ACTIONS = frozenset({"BUY", "SELL"})
REQUIRED_COLUMNS = frozenset(
    {
        "action",
        "num_claims",
        "num_unsupported",
        "rci",
        "eci",
        "signal_count",
    }
)


def _validate_frame(frame: pd.DataFrame) -> pd.DataFrame:
    missing = REQUIRED_COLUMNS - set(frame.columns)
    if missing:
        raise ValueError(f"missing required columns: {sorted(missing)}")

    out = frame.copy()
    out["action"] = out["action"].astype("string").str.upper()
    out["is_directional"] = out["action"].isin(DIRECTIONAL_ACTIONS)

    for column in ("num_claims", "num_unsupported", "signal_count"):
        if out[column].isna().any():
            raise ValueError(f"{column} cannot be missing")
        if out[column].lt(0).any():
            raise ValueError(f"{column} cannot be negative")
    if out["num_unsupported"].gt(out["num_claims"]).any():
        raise ValueError("num_unsupported cannot exceed num_claims")
    if out[["rci", "eci"]].isna().any().any():
        raise ValueError("rci and eci cannot be missing")

    denominator = out["num_claims"].replace(0, np.nan)
    out["ucr_sample"] = (
        out["num_unsupported"].astype(float) / denominator
    ).fillna(0.0)
    return out


def aggregate_metrics(
    frame: pd.DataFrame,
    *,
    group_by: Sequence[str] | None = None,
    theta: int = 0,
) -> pd.DataFrame:
    """Compute UCR, RCI, ECI, coverage, and NDR."""
    if not isinstance(theta, int) or isinstance(theta, bool) or theta < 0:
        raise ValueError("theta must be a non-negative integer")
    data = _validate_frame(frame)
    keys = list(group_by or [])

    def one(group: pd.DataFrame) -> pd.Series:
        directional = group["is_directional"]
        n = len(group)
        n_directional = int(directional.sum())
        gated = directional & group["signal_count"].ge(theta)
        coverage = float(gated.mean()) if n else 0.0
        ucr_all = float(group["ucr_sample"].mean()) if n else 0.0
        if n_directional:
            ucr_dir = float(group.loc[directional, "ucr_sample"].mean())
            rci_dir = float(group.loc[directional, "rci"].astype(bool).mean())
            eci_dir = float(group.loc[directional, "eci"].astype(bool).mean())
            ndr = (
                coverage
                * (1.0 - ucr_dir)
                * (1.0 - rci_dir)
                * (1.0 - eci_dir)
            )
        else:
            ucr_dir = rci_dir = eci_dir = np.nan
            ndr = 0.0
        return pd.Series(
            {
                "theta": theta,
                "N": n,
                "N_dir": n_directional,
                "N_gated": int(gated.sum()),
                "Cov_dir_theta": coverage,
                "UCR_all": ucr_all,
                "UCR_dir": ucr_dir,
                "RCI_dir": rci_dir,
                "ECI_dir": eci_dir,
                "NDR_theta": ndr,
            }
        )

    if keys:
        return (
            data.groupby(keys, observed=True, dropna=False)
            .apply(one, include_groups=False)
            .reset_index()
        )
    return one(data).to_frame().T
