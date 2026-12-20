"""Exploratory heterogeneity of the NHANES marker product. No target-pair exposure."""
import numpy as np
import pandas as pd
from scipy.stats import t
from h5_analyze import TABLES, bh_fdr, survey_covariances, survey_design, survey_frame


def product_modifiers():
    frame = survey_frame()
    strata = frame.groupby("SDMVSTRA").SDMVPSU.nunique()
    df = int(strata.sum() - len(strata))
    if len(strata) != 15 or not strata.eq(2).all():
        raise ValueError("Check design before using the 16-replicate BRR scheme")
    crit = t.ppf(.975, df)
    base, names = survey_design(frame)
    rows = []
    for label, z in (
        ("sex", frame.RIAGENDR.eq(2).to_numpy(float)),
        ("age", (frame.RIDAGEYR.to_numpy() - 50) / 10),
        ("education", frame.DMDEDUC2.isin([1, 2, 3]).to_numpy(float)),
    ):
        # All three main effects and the PBA × TCPy product are already present.
        # Education indicators span the high-school-or-less main effect.
        a, b = (base[:, names.index(term)] for term in ("3-PBA", "TCPy"))
        x = np.column_stack([base, a*z, b*z, a*b*z])
        if np.linalg.matrix_rank(x) != x.shape[1]:
            raise ValueError("Rank deficient design")
        beta, taylor, brr = survey_covariances(frame, x)
        estimate = beta[-1]
        row = dict(modifier=label, n=len(frame), design_df=df,
                   term="3-PBA x TCPy x " + label, beta=estimate)
        for name, cov in (("taylor", taylor), ("brr", brr)):
            se = np.sqrt(cov[-1, -1])
            row[name+"_se"] = se
            row[name+"_ci_low_t15"] = estimate - crit*se
            row[name+"_ci_high_t15"] = estimate + crit*se
        row["taylor_p"] = 2*t.sf(abs(estimate/row["taylor_se"]), df)
        rows.append(row)
    out = pd.DataFrame(rows)
    out["taylor_fdr_bh_3_tests"] = bh_fdr(out["taylor_p"].to_numpy())
    return out


if __name__ == "__main__":
    product_modifiers().to_csv(TABLES / "nhanes_product_modifiers.csv", index=False, lineterminator="\n",
                               float_format="%.10g")
