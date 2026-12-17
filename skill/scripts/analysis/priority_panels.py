"""Companion figures for existing screens. Counts use separate experimental units."""
from pathlib import Path

import matplotlib as mpl
mpl.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
import pandas as pd

EXP = Path(__file__).resolve().parents[3] / "experiment"
NAVY, TEAL, OCHRE = "#15334E", "#10776F", "#A54B23"
LIGHT, PALE, MUTED = "#E8EFF5", "#D9EEE9", "#425F74"
PAIRS = [("Piperonyl butoxide", "Prallethrin"), ("Permethrin", "Prallethrin"),
         ("Piperonyl butoxide", "Pyrethrins")]
LABELS = ["PBO + prallethrin", "Permethrin + prallethrin", "PBO + pyrethrins"]
STYLE = {"font.family":"DejaVu Sans", "font.size":12, "text.color":NAVY,
         "figure.facecolor":"white", "savefig.facecolor":"white", "savefig.dpi":300,
         "savefig.bbox":None, "text.usetex":False}

def read(key):
    return pd.read_csv(EXP / "tables" / f"priority_{key}.csv")

def frame(title, height, sub):
    fig = plt.figure(figsize=(10, height))
    fig.suptitle(title, x=.035, y=.965, ha="left", va="top", fontsize=17, weight="bold")
    fig.text(.035, 1-.49/height, sub, va="top", fontsize=12, color=MUTED)
    return fig

def panel(fig, box, xmax, rows):
    ax = fig.add_axes(box)
    ax.set(xlim=(0,xmax), ylim=(rows-.5,-.5))
    ax.axis("off")
    return ax

def label(ax, x, y, txt, **kw):
    ax.text(x,y,txt,ha=kw.pop("ha","left"),va="center",**kw)

def save(fig, key):
    fig.savefig(EXP / "figures" / f"priority_{key}.png", metadata={"Software":"Matplotlib"})
    plt.close(fig)

def assays():
    pairs = read("assay_sensitivity").set_index(["a","b"])
    events = read("event_audit")
    keep = events[events.excluded.isna()]
    if (not events.aid.is_unique or set(events.species)!={"Rattus norvegicus"} or
            set(events.event_id)!={1983} or set(events.mixture)!={"unavailable"}):
        raise ValueError("Confirm assay identity, species and exposure design")
    order = ["both active","discordant","both inactive"]
    if not set(keep.status)<=set(order):
        raise ValueError("Unrepresented event classification")
    fig = frame("Shared assay IDs and rat neuronal responses",4.55,
                "Separate single-agent records. The two panels use different assays and denominators.")
    fig.text(.035,.785,"A    Human-target PubChem assays",size=14,weight="bold")
    fig.text(.965,.785,"Retained / matched",ha="right",color=MUTED)
    a = panel(fig,[.035,.542,.93,.212],100,2)
    scale = max(pairs.loc[p,"matched_aids"] for p in PAIRS[:2])
    for i,pair in enumerate(PAIRS[:2]):
        row=pairs.loc[pair]
        label(a,0,i,LABELS[i])
        for k,col in [("matched_aids",LIGHT),("retained_aids",TEAL)]:
            a.barh(i,53*row[k]/scale,left=31,height=.59,color=col)
        label(a,100,i,f"{int(row.retained_aids)} / {int(row.matched_aids)}",ha="right",weight="bold")
    fig.text(.035,.46,"B    Rat neuronal assays for PBO + prallethrin",size=14,weight="bold")
    fig.text(.965,.46,f"{len(keep)} of {len(events)} retained",ha="right",color=MUTED)
    b=panel(fig,[.035,.21,.93,.206],len(keep),1)
    x=0
    for status,name,col in zip(order,["Both active","Discordant","Both inactive"],[TEAL,OCHRE,NAVY]):
        n=int(keep.status.eq(status).sum())
        for j in range(n):
            b.barh(0,.945,left=x+j+.0275,height=.48,color=col)
        label(b,x+n/2,0,f"{n}",color="white",size=14,ha="center",weight="bold",
              bbox=dict(fc=col,ec="none",pad=1.8))
        label(b,x+n/2,.47,name,ha="center",fontsize=11)
        x+=n
    fig.text(.035,.053,f"Each tile represents one assay ID. Excluded {len(events)-len(keep)} cytotoxicity readouts. Response direction was unavailable.",size=11,color=MUTED)
    save(fig,"assays")

def sensitivity():
    net=read("string").query("screen == 'full'").set_index(["network","channel_filter"])
    pathways=read("pathway_summary").set_index(["background","screen","pathway_id"])
    first=net.loc[("functional","combined_700")]
    fig=frame("How evidence filters and gene pools change the results",4.96,
              f"PBO + prallethrin   /   STRING mapped {int(first.mapped)} of {int(first.query_genes)} shared genes. Pathway tests use the stated gene sets.")
    fig.text(.035,.787,"A    STRING edges",size=14,weight="bold")
    fig.text(.51,.787,"B    Xenobiotic pathways · BH q",size=14,weight="bold")
    a=panel(fig,[.035,.194,.44,.53],100,5)
    lines=[("combined_700","Combined ≥ 0.7"),("nontext_support","Non-text support"),
           ("experimental_support","Experimental"),("experimental_700","Experiment ≥ 0.7"),
           ("combined_700","Physical ≥ 0.7")]
    for i,(key,name) in enumerate(lines):
        n=net.loc[("physical" if i==4 else "functional",key),"edges"]
        label(a,0,i,name,size=11)
        col=OCHRE if i==4 else NAVY
        a.barh(i,43,left=44,height=.47,color=LIGHT)
        a.barh(i,43*n/first.edges,left=44,height=.47,color=col)
        label(a,100,i,str(int(n)),ha="right",weight="bold",color=col)
    b=panel(fig,[.51,.194,.46,.53],100,5)
    for x,s in [(0,"Selected / pool"),(51,"KEGG"),(83,"Reactome")]:
        label(b,x,0,s,ha="center" if x else "left",size=11,color=MUTED)
    for i,(pool,scope) in enumerate([("pair","full"),("pair","strict"),("project","full"),("project","strict")],1):
        for j,term in enumerate(["hsa00980","R-HSA-211981"]):
            row=pathways.loc[(pool,scope,term)]
            if j==0:
                label(b,0,i,f"{int(row.selected)} / {int(row.n):,}",weight="bold" if i==1 else "normal")
            x=51+32*j
            q=float(row.q)
            b.add_patch(Rectangle((x-15,i-.443),30,.886,facecolor=PALE if q<.05 else LIGHT))
            value=f"{q:.3g}" if q>=.001 else f"{q:.2e}".replace("e-0","e−").replace("e-","e−")
            label(b,x,i,value,ha="center",size=11,color=TEAL if q<.05 else NAVY,weight="bold" if i==1 else "normal")
    fig.text(.035,.107,"First four rows use the functional network.\nThe physical network is a separate query.",va="top",size=11,color=MUTED)
    fig.text(.51,.107,"Bold row = primary analysis. Green = q < 0.05.\nOther rows change the filter or gene pool.",va="top",size=11,color=MUTED)
    save(fig,"sensitivity")

def geo_counts():
    source=read("human_geo")
    group=["study_id","contrast","chemical_a","chemical_b"]
    if (source.duplicated(group+["gene_symbol"]).any() or
            not source[["p_value","contrast_wide_fdr_bh"]].apply(lambda v:v.between(0,1)).all().all()):
        raise ValueError("Check unique genes and valid test results per contrast")
    counts=source.assign(nominal=source.p_value.lt(.05),bh=source.contrast_wide_fdr_bh.lt(.05))
    out=counts.groupby(group).agg(tested=("gene_symbol","size"),nominal=("nominal","sum"),bh=("bh","sum"))
    if len(out)!=30:
        raise ValueError("Revisit the three candidate sets and ten disease contrasts")
    return out

def geo():
    counts=geo_counts()
    fig=frame("Psychiatric case–control contrasts in brain and blood",6.08,
              "Each cell gives nominal hits (p < 0.05), hits after contrast-wide BH correction (q < 0.05) and genes tested.")
    a=panel(fig,[.035,.154,.93,.658],100,11)
    for j,name in enumerate(LABELS):
        x=44+22.4*j
        label(a,x,-.99,name.replace(" + "," +\n"),ha="center",size=12,weight="bold")
        for dx,key in [(-6,"Raw"),(0,"BH"),(6,"Tested")]:
            label(a,x+dx,.02,key,ha="center",size=10.5,color=MUTED)
    label(a,0,.02,"Tissue",color=MUTED)
    label(a,16,.02,"Diagnosis",color=MUTED)
    tissues=["Pre-frontal cortex (BA46)","Associative striatum","hippocampus","Peripheral whole blood"]
    diagnoses=["bipolar disorder","major depressive disorder","schizophrenia"]
    i=0
    for t,region in zip(tissues,["Prefrontal","Striatum","Hippocampus","Blood"]):
        blood=t==tissues[-1]
        for d in (["MDD"] if blood else diagnoses):
            i+=1
            if i in (1,4,7,10):
                a.axhline(i-.5,color="#9CB1C1",lw=.9)
                label(a,0,i,region,weight="bold",size=10.8)
            label(a,16,i,{"major depressive disorder":"Depression","MDD":"Depression","bipolar disorder":"Bipolar","schizophrenia":"Schizophrenia"}[d],size=10.5)
            for j,pair in enumerate(PAIRS):
                row=counts.loc[("GSE251778" if blood else "GSE53987",f"{t}: {d} vs control",*pair)]
                x=44+22.4*j
                a.add_patch(Rectangle((x-10.78,i-.452),21.56,.904,fc=PALE if row.bh else ("#F0F5F9" if i%2 else LIGHT)))
                for dx,value in [(-6,row.nominal),(0,row.bh),(6,row.tested)]:
                    label(a,x+dx,i,str(value),ha="center",weight="bold" if dx==0 else "normal",
                          color=TEAL if row.bh and dx==0 else NAVY if dx==0 else MUTED)
    fig.text(.035,.081,"GSE53987 brain tissue   /   GSE251778 whole blood. The blood groups also differ by sex and platform.",color=MUTED,size=11)
    fig.text(.035,.034,"Bold counts use all tested genes in each contrast for correction. Neither study measured exposure to the pairs.",color=MUTED,size=11)
    save(fig,"geo")

if __name__=="__main__":
    with mpl.rc_context(STYLE):
        assays()
        sensitivity()
        geo()
