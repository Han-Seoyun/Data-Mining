"""Cross-sectional, design-weighted NHANES 2013-14 analysis; no chemical attribution."""
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[3]
T = ROOT / "experiment/tables"


def fit(d, adjusted):
    # Linearized score totals at the masked PSU level, stratified with replacement.
    x = np.column_stack([np.ones(len(d)), np.log2(d.URXOPM)])
    if adjusted:
        x = np.column_stack([x, (d.RIDAGEYR - 50)/10, d.RIAGENDR == 2,
                             np.log2(d.URXUCR), *[d.DMDEDUC2 == j for j in range(2, 6)]])
    w = d.WTSC2YR.to_numpy()
    y = d.score.to_numpy()
    bread = np.linalg.inv(x.T @ (w[:, None] * x))
    beta = bread @ (x.T @ (w*y))
    influence = (x @ bread[:, 1]) * w * (y - x @ beta)
    totals = d.assign(influence=influence).groupby(["SDMVSTRA","SDMVPSU"]).influence.sum()
    grouped = totals.groupby(level=0)
    if len(totals) != 30 or not grouped.size().eq(2).all():
        raise ValueError("Review survey design and critical value")
    se = np.sqrt((grouped.var() * grouped.size()).sum())
    delta = 2.131449546 * se  # t(.975, 30 PSUs - 15 strata)
    return beta[1], se, beta[1]-delta, beta[1]+delta


def main():
    a = pd.read_csv(ROOT/"data/human/nhanes_2013_adults.csv")
    if not a.SEQN.is_unique:
        raise ValueError("Duplicate survey ID")
    q = a[[f"DPQ0{i}0" for i in range(1,10)]]
    a["PHQ9"] = q.where(q.isin(range(4))).sum(axis=1,min_count=9)
    rows = []
    for key, age, practice in [("PHQ9",20,None),("CFDDS",60,"CFDDPP"),("CFDAST",60,"CFDAPP")]:
        eligible = a.RIDAGEYR.ge(age)
        measured = eligible & a[key].notna()
        if practice:
            measured &= a[practice].eq(1)
        use = measured & a.URXOPM.gt(0) & a.URXUCR.gt(0) & a.WTSC2YR.gt(0) & a.DMDEDUC2.isin(range(1,6))
        for model in ["Crude","Adjusted","Detected only"]:
            d = a.loc[use & (a.URDOPMLC.eq(0) if model=="Detected only" else True)].copy()
            d["score"] = d[key]
            rows.append([key,age,model,eligible.sum(),measured.sum(),len(d),d.URDOPMLC.sum(),
                         *fit(d,model!="Crude")])
    result = pd.DataFrame(rows,columns="outcome min_age model eligible measured n below_lod beta se low high".split())
    main_rows = result.model.eq("Adjusted")
    for sign, col in [(-1, "family_low"), (1, "family_high")]:
        result.loc[main_rows, col] = result.beta + sign*2.693739319*result.se
    result.to_csv(T/"survey_estimates.csv",index=False,float_format="%.8f")
    paths = pd.read_csv(ROOT / "data/human/human_pathways.csv")
    proteins = pd.read_csv(ROOT / "data/human/human_proteins.csv")
    links = pd.read_csv(T/"audit_mental_unique_links.csv")
    sel = links[links.standalone & links.mental_only_scope & links.chemical_cas.isin(["51-03-6","8003-34-7"])]
    common = sel.groupby("disease_id").chemical_cas.transform("nunique").eq(2)
    genes = sel[common].rename(columns={"entrez_gene_id":"entrez","gene_symbol":"gene"})
    validated = genes.merge(proteins[proteins.taxon.eq(9606)],on=["entrez","gene"],validate="m:1")
    if len(validated)!=6 or len(validated)!=common.sum():
        raise ValueError("Review strict disease links and human protein mapping")
    membership = validated.merge(paths,on=["entrez","gene","uniprot"])
    shared = membership.groupby(["disease_id","disease_name","db","pathway","title"],as_index=False).agg(
        ingredients=("chemical_cas","nunique"),genes=("gene",lambda x:"|".join(sorted(set(x)))))
    shared.to_csv(T/"human_pathway_context.csv",index=False)
    print(shared.groupby(["disease_name","db"]).ingredients.agg(["size",lambda x:x.eq(2).sum()]))
    fig, axes = plt.subplots(1,3,figsize=(11,4.6))
    fig.subplots_adjust(left=.14,right=.98,top=.71,bottom=.29,wspace=.27)
    fig.suptitle("Urinary 3-PBA and adult symptom and cognitive scores", fontsize=15, weight="bold",y=.97)
    for i,(ax,title,(_,df)) in enumerate(zip(axes,["PHQ-9  |  20+","Digit symbol  |  60+","Animal fluency  |  60+"],result.groupby("outcome",sort=False))):
        ax.set_title(title,fontsize=11,pad=12,weight="bold")
        ax.axvline(0,color="#8292A3",ls="--",lw=1)
        limit = df[["low","high"]].abs().max().max()*1.18
        ax.set(xlim=(-limit,limit),ylim=(2.45,-.72),yticks=range(3),yticklabels=df.model if i==0 else [])
        for j,row in enumerate(df.itertuples()):
            ax.errorbar(row.beta,j,xerr=row.high-row.beta,fmt="o",capsize=4,color=["#62758C","#006E75","#326DA1"][j],lw=2)
            ax.text(.5,j-.22,f"{row.beta:+.2f}   (n={row.n:,})",ha="center",transform=ax.get_yaxis_transform(),fontsize=9)
        ax.spines[["top","left","right"]].set_visible(False)
        ax.tick_params(axis="y",length=0)
    fig.text(.5,.16,"Score difference per doubling of urinary 3-PBA (95% CI). Each panel uses its own point scale.",ha="center",fontsize=10)
    fig.text(.5,.06,"NHANES 2013–14   •   Higher PHQ-9 = more symptoms. Higher cognitive scores = better performance.   •   No product attribution.",ha="center",fontsize=9)
    fig.savefig(ROOT/"experiment/figures/human_survey.png",dpi=320,facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    main()
