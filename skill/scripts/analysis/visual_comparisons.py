"""Two report panels built only from the existing identifier and survey extracts."""
import csv
from pathlib import Path
import matplotlib as mpl
mpl.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

EXP = Path(__file__).resolve().parents[3] / "experiment"
NAVY, TEAL, BLUE, ORANGE = "#153451", "#08756E", "#246496", "#A74818"
MUTED, PALE, GRID = "#405D76", "#EDF3F7", "#CCD9E2"


def rows(name):
    with (EXP / "tables" / (name + ".csv")).open(encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def sheet(title, height):
    fig = plt.figure(figsize=(9.6, height), dpi=300, facecolor="white")
    fig.suptitle(title, x=.02, y=.976, ha="left", fontsize=16, weight="bold", color=NAVY)
    ax = fig.add_axes([0, 0, 1, 1], xlim=(0, 1), ylim=(0, 1))
    ax.set_axis_off()
    return fig, ax


def label(ax, x, y, text, size=11.4, color=NAVY, bold=False, align="left"):
    ax.text(x, y, text, fontsize=size, color=color, va="center", ha=align,
            weight="bold" if bold else "normal")


def save(fig, key):
    fig.savefig(EXP / "figures" / (key + ".png"), dpi=300, facecolor="white")
    plt.close(fig)


def coverage():
    joins = {r["join_id"]: r for r in rows("join_audit")}
    counts = {(r["human_relevance_class"], r["activity_outcome"]): int(r["record_count"])
              for r in rows("pubchem_assay_context_counts")}
    assert sum(counts.values()) == int(joins["J03"]["joined_rows"])
    fig, ax = sheet("Identifier matches and the scope of human assay evidence", 6.05)
    label(ax, .02, .877, "A    Input identifiers and matched database records", 13, bold=True)
    for x, text in [(.025, "Link"), (.35, "Join key"), (.61, "Matched / input"), (.919, "Rows")]:
        label(ax, x, .815, text, 10.6, MUTED, True)
    links = [("J01", "Ingredients → CTD", "CAS number"),
             ("J02", "Ingredients → ChEMBL", "Name + molecule ID"),
             ("J03", "Ingredients → PubChem", "CID or name"),
             ("J04", "CTD genes → diseases", "Entrez Gene ID")]
    for i, (key, name, identifier) in enumerate(links):
        r = joins[key]
        n, total, output = (int(r[k]) for k in ("matched_left_ids", "left_unique_ids", "joined_rows"))
        y = .757 - .057*i
        if i % 2 == 0:
            ax.add_patch(Rectangle((.017,y-.026),.966,.052,color="#F4F8FA"))
        label(ax, .025, y, name)
        label(ax, .35, y, identifier, 10.7)
        label(ax, .61, y, f"{n:,} / {total:,}", 11.2, bold=True)
        for frac, color in [(1, GRID),(n/total, TEAL if i<3 else BLUE)]:
            ax.add_patch(Rectangle((.753,y-.010),.126*frac,.020,color=color))
        label(ax, .974, y, f"{output:,}", align="right")
    label(ax, .025, .523, "Bars show the share of input IDs matched. One identifier can yield many rows.", 10.1, MUTED)
    label(ax, .02, .435, "B    PubChem records by assay context and activity", 13, bold=True)
    xs = [.413,.533,.684,.839,.954]
    outcomes = ["Active","Inactive","Inconclusive","Unspecified"]
    label(ax, .025, .37, "Context", 10.6, MUTED, True)
    for x, text in zip(xs, [*outcomes, "Rows"]):
        label(ax, x, .37, text, 10.3, MUTED, True, "center")
    contexts = [("HUMAN_TARGET_AND_SYSTEM","Human target and system"),
                ("HUMAN_SYSTEM_ONLY","Human system only"),
                ("NONHUMAN","Nonhuman"), ("UNKNOWN","Unknown")]
    for i,(key, name) in enumerate(contexts):
        y = .312 - i*.058
        values = [counts.get((key, o), 0) for o in outcomes]
        label(ax, .025, y, name, 11.3)
        for x, value, width in zip(xs, values, [.111,.117,.167,.132]):
            ax.add_patch(Rectangle((x-width/2,y-.025),width,.050,color=PALE if value else "#FAFBFC"))
            label(ax, x, y, str(value), 11.4, NAVY if value else MUTED, False, "center")
        label(ax, xs[-1], y, str(sum(values)), 11.5, TEAL, True, "center")
    label(ax, .025, .055, f"AOP 442 extract, {sum(counts.values()):,} SID × AID rows. Repeated IDs are retained. Each row concerns one substance.", 10, MUTED)
    save(fig, "priority_coverage")


def survey_rows():
    full = {(r["term"],r["method"]): r for r in rows("h5_nhanes_validation")}
    subset = {r["term"]: r for r in rows("joint_markers") if r["model"]=="Detected"}
    for term in ("3-PBA","TCPy","3-PBA x TCPy"):
        for method in ("Taylor linearization","16-replicate BRR"):
            r = full[term,method]
            yield [term,"Full",r["n"],method,r["beta"],r["ci_low_t15"],r["ci_high_t15"]]
        r = subset[term]
        yield [term,"Both detected",r["n"],"Taylor linearization",r["beta"],r["low"],r["high"]]


def survey():
    values = list(survey_rows())
    with (EXP / "tables" / "priority_survey.csv").open("w", encoding="utf-8", newline="") as file:
        out = csv.writer(file, lineterminator="\n")
        out.writerow(["term","sample","n","method","beta","low","high"])
        out.writerows(values)
    fig, ax = sheet("Urinary biomarkers and adult PHQ-9 scores", 5.75)
    label(ax, .02, .876, "NHANES 2013–2014   •   Survey-weighted product model   •   95% confidence intervals", 11, MUTED)
    col = [.025,.245,.408,.805]
    for x, text in zip(col,["Model term","Sample","Method","Estimate [95% CI]"]):
        label(ax, x, .797, text, 10.8, MUTED, True)
    def scale(x):
        return .637 + x*.365
    def signed(x, digits=3):
        return f"{x:.{digits}f}".replace("-","−")
    for i in (0,2):
        ax.add_patch(Rectangle((.015,.608-.222*i),.974,.176,color="#F1F6FA"))
    for tick in (-.3,0,.3):
        x=scale(tick)
        ax.plot([x,x],[.16,.787],color=MUTED if not tick else GRID,lw=1,ls="-" if not tick else ":")
        label(ax, x, .797, signed(tick,1) if tick else "0", 10.3, MUTED, False, "center")
    for i,(term,sample,n,method,beta,low,high) in enumerate(values):
        group, j = divmod(i,3)
        y = .75 - group*.222 - j*.055
        b,lo,hi = map(float,(beta,low,high))
        if j==1:
            label(ax, col[0], y, term.replace(" x "," × "), 11.6, bold=True)
        color = (TEAL,BLUE,ORANGE)[j]
        label(ax, col[1], y, f"{int(n):,}" + ("*" if sample=="Both detected" else ""), 11.2)
        label(ax, col[2], y, "BRR" if method.endswith("BRR") else "Taylor", 10.9, color, True)
        ax.errorbar(scale(b), y, xerr=[[scale(b)-scale(lo)],[scale(hi)-scale(b)]],
                    fmt=("o","s","D")[j],color=color,ms=5.5,lw=1.6,capsize=3)
        label(ax, .981, y, f"{signed(b,4)}  [{signed(lo)}, {signed(hi)}]", 10.1, bold=group==2, align="right")
    label(ax, .025, .099, "* Both biomarkers detected. BRR uses 16 replicates for the full sample. The vertical line marks zero.", 10.1, MUTED)
    label(ax, .025, .046, "Both log₂ concentrations are centered. The product term measures a change in slope.", 10.1, MUTED)
    save(fig, "priority_survey")


if __name__ == "__main__":
    with mpl.rc_context({"font.family":"DejaVu Sans","axes.unicode_minus":True}):
        coverage()
        survey()
