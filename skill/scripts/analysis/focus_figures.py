"""Render data-driven review figures or re-render with approved Solar labels."""
from pathlib import Path
import argparse
import json

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3] / 'experiment'
T = ROOT / "tables"
BLUE, INK, TEAL = "#27649A", "#15314A", "#087B79"
LABELS = {
    "candidate_comparison": ["Product records and shared genes in four candidate pairs",
                             "Product cases", "Shared CTD genes"],
    "mental_sensitivity": ["Shared mental disorder annotations under two filters",
                           "Shared disease IDs", "Genes linked to retained IDs"],
    "human_variability": ["Human observations across two exposure studies",
                          "Forearm absorption", "Reported health history"],
}


def layout(words, size, left, gap, widths):
    fig, axes = plt.subplots(1, 2, figsize=size, gridspec_kw={"width_ratios": widths})
    fig.subplots_adjust(left=left, right=.97, top=.72, bottom=.25, wspace=gap)
    fig.suptitle(words[0], y=.97, fontsize=15, weight="bold", color=INK)
    for ax, tag, title in zip(axes, ("(a)", "(b)"), words[1:]):
        ax.set_title(f"{tag} {title}", fontsize=11, weight="bold", pad=12)
        ax.set_axisbelow(True)
        ax.spines[:].set_visible(False)
        ax.tick_params(length=0, pad=6)
    return fig, axes


def note(fig, line1, line2):
    fig.text(.03, .095, line1, fontsize=9.4, color=INK)
    fig.text(.03, .035, line2, fontsize=9.4, color="#445E72")


def render(folder, labels):
    folder.mkdir(exist_ok=True, parents=True)
    pairs = pd.read_csv(T / "candidate_assessment.csv").merge(
        pd.read_csv(T / "audit_pair_diseases.csv"), on=["chemical_a", "chemical_b"],
        how="left", validate="one_to_one")
    if len(pairs) != 4 or not pairs.both_ctd.eq(True).all():
        raise ValueError("Check CTD coverage before comparing pairs")
    pairs = pairs.sort_values(["decision", "cases"], ascending=False).reset_index(drop=True)
    selected = pairs.loc[pairs.decision == "selected_case"].squeeze()
    names = (pairs.chemical_a + " + " + pairs.chemical_b).str.replace(
        "Piperonyl butoxide", "PBO").str.replace("페퍼민트오일", "peppermint oil")
    y = np.arange(len(names))
    figures = {}
    fig, axes = layout(labels["candidate_comparison"], (10, 4.5), .315, .22, [1, 1])
    for i, (ax, field) in enumerate(zip(axes, ["cases", "shared_standalone_ctd"])):
        values = pairs[field]
        ax.axhspan(-.46, .46, color="#FFF2C9", zorder=-2)
        ax.grid(axis="x", color="#DDE5EB")
        ax.barh(y, values, height=.44, color=[BLUE if i == 0 else TEAL] * 4)
        ax.set(yticks=y, yticklabels=names if not i else [], ylim=(3.55, -.55),
               xticks=range(0, 9, 2), xlim=(0, 9))
        if not i:
            ax.get_yticklabels()[0].set_weight("bold")
        for j, v in enumerate(values):
            ax.text(v+.16, j, str(v), va="center", weight="bold")
    note(fig, "Highlighted pair: piperonyl butoxide (PBO) + pyrethrins. Four of 48 pairs are shown from 111 product cases.",
         "CTD counts use standalone records for both ingredients. Neither measure estimates a mixture effect.")
    figures["candidate_comparison"] = fig

    fig, (ax, bx) = layout(labels["mental_sensitivity"], (10.5, 4.8), .295, .49, [1, 1.24])
    vals = pairs[["broad_shared_count", "strict_shared_count"]].to_numpy(dtype=int)
    ax.imshow(vals, cmap="YlGnBu", vmin=0, vmax=5, aspect="auto")
    ax.set(yticks=y, yticklabels=names, xticks=[0, 1], xticklabels=["Broad", "Restricted"])
    ax.get_yticklabels()[0].set_weight("bold")
    for (j, k), value in np.ndenumerate(vals):
        ax.text(k, j, str(value), ha="center", va="center", weight="bold",
                color="white" if value >= 3 else INK, fontsize=12)
    links = pd.read_csv(T / "audit_mental_unique_links.csv")
    ids = selected.strict_shared_ids.split("|")
    valid = links[links.standalone & links.mental_only_scope & links.disease_id.isin(ids)]
    bx.set(xlim=(-.5, 1.5), ylim=(len(ids)-.5, -.5), xticks=[0, 1],
           xticklabels=["PBO", "Pyrethrins"], yticks=[])
    for j, did in enumerate(ids):
        subset = valid[valid.disease_id == did]
        bx.axhspan(j-.48, j+.48, color=["#E5F1F8", "#E2F3EF"][j % 2])
        bx.text(.5, j-.25, subset.disease_name.iloc[0], ha="center", va="center", weight="bold")
        for k, chem in enumerate([selected.chemical_a, selected.chemical_b]):
            genes = sorted(set(subset.loc[subset.chemical == chem, "gene_symbol"]))
            bx.text(k, j+.15, "\n".join(genes), ha="center", va="center", fontsize=10)
    note(fig, "Restricted: standalone chemical records only, excluding IDs also classified as nervous system disease.",
         "All three autism spectrum links cite one study (PMID 35663546). Shared IDs do not establish a clinical effect.")
    figures["mental_sensitivity"] = fig

    obs = pd.read_csv(T / "human_observations.csv")
    skin = obs[obs.source == "L3"]
    hist = obs[obs.source == "L5"]
    fig, (ax, bx) = layout(labels["human_variability"], (10.5, 4.65), .115, .97, [1, 1.15])
    for a in (ax, bx):
        a.grid(axis="x", color="#DFE7EC")
    ax.set(xlim=(0, 4), ylim=(1.5, -.65), yticks=[0, 1], yticklabels=skin.label,
           xticks=range(5), xlabel="Applied dose (%)")
    for i, row in enumerate(skin.itertuples()):
        ax.errorbar(row.value, i, xerr=row.sd, fmt="o", capsize=6, lw=2.2, color=BLUE, ms=8)
        ax.text(row.value, i-.23, f"{row.value:.1f} ± {row.sd:.1f}", ha="center", weight="bold")
    pct = hist.value / hist.denominator * 100
    bx.barh(range(len(hist)), pct, height=.43, color=TEAL)
    bx.set(yticks=range(len(hist)), yticklabels=hist.label.str.replace("Multiple chemical ", "Multiple chemical\n"),
           xlim=(0, 25), xticks=range(0, 21, 5), ylim=(3.6, -.6), xlabel="Share of 407 reported cases (%)")
    for i, (v, n) in enumerate(zip(pct, hist.value)):
        bx.text(v+.42, i, f"{v:.1f}% ({int(n)})", va="center", fontsize=9.5, weight="bold")
    note(fig, "Left: mean ± SD of forearm absorption (PMID 8132164). Right: overlapping histories in surveillance cases (PMC2602940).",
         "The studies used different populations. These summaries cannot estimate an individual's risk from the selected pair.")
    figures["human_variability"] = fig
    for key, fig in figures.items():
        fig.savefig(folder / (key + ".png"), dpi=320, facecolor="white")
        plt.close(fig)


def draw(folder, labels=LABELS):
    with plt.rc_context({"font.family": "DejaVu Sans", "font.size": 10, "text.color": INK,
                         "axes.labelsize": 10, "axes.labelcolor": INK, "axes.titlecolor": INK,
                         "xtick.color": INK, "ytick.color": INK}):
        render(folder, labels)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--labels", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    labels = LABELS
    if args.labels:
        payload = json.loads(args.labels.read_text(encoding="utf-8"))
        labels = {}
        for key in LABELS:
            fields = payload[key]
            words = [fields[k].strip() for k in ("title", "panel_a", "panel_b", "caption")]
            if not all(words) or any(len(w) > n for w, n in zip(words, (58, 29, 29))):
                raise ValueError(f"Check text length for {key}")
            labels[key] = words[:3]
    draw(args.out, labels)
