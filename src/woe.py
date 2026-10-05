"""Weight of evidence and information value, written out rather than imported.

WHAT WEIGHT OF EVIDENCE IS

Take a variable, say income, and chop it into bands. For each band, ask two
questions: what share of all the good borrowers fell in this band, and what
share of all the bad ones did. Weight of evidence is the log of the first
divided by the second.

    WoE = ln( share of goods in this band / share of bads in this band )

If a band holds 10% of the goods and 5% of the bads, its WoE is ln(2) = +0.69,
and it is a safer-than-average band. If the shares are equal the WoE is 0 and
the band tells you nothing. Negative means riskier than average.

Three things follow, and they are the reason banks still use this in 2026.

  - The model stops seeing "income = 4,200" and starts seeing "the band where
    goods outnumber bads two to one". Outliers lose their power to drag a fit,
    and 117,000,000 cedis of income simply lands in the top band.
  - Missing is a band. It is not imputed, not dropped, and if missingness
    carries signal, which in this dataset it loudly does, that signal is kept.
  - You can read the finished model. Every applicant's score is a sum of the
    bands they landed in, so you can say exactly which bands moved them.

WHAT INFORMATION VALUE IS

One number per variable, saying how strongly its bands separate good from bad:

    IV = sum over bands of ( share of goods - share of bads ) x WoE

It is used to choose which variables to keep. The conventional reading, from
Siddiqi's credit scorecard text, is in IV_BANDS below. The top band is a warning
rather than a prize: a single variable that separates almost perfectly usually
means something has leaked.

A NOTE ON DIRECTION

Here "good" is TARGET = 0, the borrower who repaid. So positive WoE means safer.
Some texts use the opposite sign. It does not change the model, but it does
change how you read the table, so it is stated here once.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

MISSING = "(missing)"
OTHER = "(other)"

# Siddiqi's conventional reading of IV
IV_BANDS = [
    (0.02, "useless"),
    (0.10, "weak"),
    (0.30, "medium"),
    (0.50, "strong"),
    (float("inf"), "suspicious, check for leakage"),
]


def iv_label(iv: float) -> str:
    for upper, name in IV_BANDS:
        if iv < upper:
            return name
    return "suspicious, check for leakage"


def _woe_table(bins: pd.Series, y: pd.Series, smoothing: float = 0.5) -> pd.DataFrame:
    """Counts, WoE and IV contribution for one already-binned variable.

    The smoothing term matters: a band containing no bad borrowers at all would
    otherwise divide by zero and produce an infinite weight. Adding half an
    observation to each cell keeps the arithmetic finite and barely moves a band
    of any real size.
    """
    g = pd.DataFrame({"bin": bins, "y": y.values}).groupby("bin", observed=True)["y"]
    t = pd.DataFrame({"n": g.size(), "bads": g.sum()})
    t["goods"] = t["n"] - t["bads"]

    total_goods = t["goods"].sum() + smoothing * len(t)
    total_bads = t["bads"].sum() + smoothing * len(t)

    t["pct_goods"] = (t["goods"] + smoothing) / total_goods
    t["pct_bads"] = (t["bads"] + smoothing) / total_bads
    t["woe"] = np.log(t["pct_goods"] / t["pct_bads"])
    t["iv"] = (t["pct_goods"] - t["pct_bads"]) * t["woe"]

    t["pct_of_rows"] = t["n"] / t["n"].sum()
    t["default_rate"] = t["bads"] / t["n"]
    return t.reset_index()


@dataclass
class Binning:
    """How one variable was cut, and what each band is worth."""
    column: str
    kind: str                       # "numeric" or "categorical"
    edges: np.ndarray | None = None
    levels: dict[str, str] = field(default_factory=dict)   # raw level -> band
    table: pd.DataFrame | None = None
    iv: float = 0.0

    def apply(self, s: pd.Series) -> pd.Series:
        """Put a column into its bands. Used on train and, unchanged, on test."""
        if self.kind == "numeric":
            out = pd.cut(s, bins=self.edges, labels=False, include_lowest=True)
            out = out.map(lambda i: MISSING if pd.isna(i) else f"b{int(i)}")
        else:
            out = s.astype("object").map(lambda v: self.levels.get(v, OTHER))
            out = out.where(s.notna(), MISSING)
        return pd.Series(out, index=s.index, dtype="object")

    def to_woe(self, s: pd.Series) -> pd.Series:
        """Replace each value with its band's weight of evidence."""
        lookup = dict(zip(self.table["bin"], self.table["woe"]))
        # a band seen only in test gets 0, which is 'no information', not a guess
        return self.apply(s).map(lookup).fillna(0.0).astype(float)


def fit_numeric(s: pd.Series, y: pd.Series, max_bins: int = 10,
                min_frac: float = 0.05) -> Binning:
    """Equal-frequency bands, with missing kept separate.

    Equal frequency rather than equal width because incomes and loan amounts are
    heavily skewed: equal-width bands would put almost everyone in the first one.
    Duplicate edges are dropped, which is what makes a column of mostly zeros
    collapse to two or three bands instead of pretending to have ten.
    """
    present = s.dropna()
    qs = np.linspace(0, 1, max_bins + 1)
    edges = np.unique(np.nanquantile(present, qs)) if len(present) else np.array([0.0])
    edges = np.concatenate([[-np.inf], edges[1:-1], [np.inf]]) if len(edges) > 2 \
        else np.array([-np.inf, np.inf])

    b = Binning(column=s.name, kind="numeric", edges=edges)
    b.table = _woe_table(b.apply(s), y)

    # bands too small to trust are folded into their neighbour
    while len(b.table) > 2 and (b.table["pct_of_rows"] < min_frac).any():
        small = b.table.loc[b.table["pct_of_rows"].idxmin(), "bin"]
        if small == MISSING:          # missing is never merged away
            if (b.table.loc[b.table["bin"] != MISSING, "pct_of_rows"] >= min_frac).all():
                break
            b.table = b.table[b.table["bin"] != MISSING]
            continue
        i = int(str(small)[1:])
        cut = min(i + 1, len(b.edges) - 2)
        b.edges = np.delete(b.edges, cut)
        b.table = _woe_table(b.apply(s), y)

    b.iv = float(b.table["iv"].sum())
    return b


def fit_categorical(s: pd.Series, y: pd.Series, min_frac: float = 0.01) -> Binning:
    """Each level is a band; levels too rare to measure become "(other)"."""
    share = s.value_counts(normalize=True, dropna=True)
    keep = share[share >= min_frac].index
    levels = {v: (str(v) if v in keep else OTHER) for v in share.index}

    b = Binning(column=s.name, kind="categorical", levels=levels)
    b.table = _woe_table(b.apply(s), y)
    b.iv = float(b.table["iv"].sum())
    return b


def fit_all(X: pd.DataFrame, y: pd.Series, **kw) -> dict[str, Binning]:
    """Bin every column. Fitted on train only, applied unchanged to test."""
    out: dict[str, Binning] = {}
    for col in X.columns:
        s = X[col]
        if s.nunique(dropna=True) < 2:
            continue                                  # a constant explains nothing
        if pd.api.types.is_numeric_dtype(s) and s.nunique(dropna=True) > 10:
            out[col] = fit_numeric(s, y, **{k: v for k, v in kw.items()
                                            if k in ("max_bins", "min_frac")})
        else:
            out[col] = fit_categorical(s, y)
    return out


def iv_summary(binnings: dict[str, Binning]) -> pd.DataFrame:
    rows = [{"column": c, "bands": len(b.table), "iv": b.iv, "strength": iv_label(b.iv)}
            for c, b in binnings.items()]
    return pd.DataFrame(rows).sort_values("iv", ascending=False).reset_index(drop=True)
