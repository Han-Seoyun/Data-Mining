"""Companion figures for existing screens. Counts use separate experimental units."""
import json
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
    fig.text(.035, 1-(.58 if height > 8 else .49)/height, sub, va="top", fontsize=12, color=MUTED)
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
    screen = read("bliss_screen")
    illustrations = read("bliss_example").sort_values("joint_effect")
    example = illustrations.iloc[0]
    lead, = screen[screen.targeted_query.eq("lead")].itertuples()
    if (lead.matched_neural_aids!=len(keep) or screen.eligible_triplets.sum()!=0
            or screen[["effect_a","effect_b","joint_effect","expected","delta"]].notna().any().any()
            or len(illustrations)!=3 or not illustrations.scope.eq("teaching example only").all()):
        raise ValueError("Review the Bliss display if comparable measurements become available")
    fig = frame("Single-agent assays and the Bliss reference",6.1,
                "Separate single-agent assay calls. No mixture treatment. Panel A shows counts, not effect sizes.")
    fig.text(.035,.788,"A    Human-target PubChem assays",size=14,weight="bold")
    fig.text(.965,.788,"Retained / matched AIDs",ha="right",color=MUTED)
    a = panel(fig,[.035,.618,.93,.155],100,2)
    scale = max(pairs.loc[p,"matched_aids"] for p in PAIRS[:2])
    for i,pair in enumerate(PAIRS[:2]):
        row=pairs.loc[pair]
        label(a,0,i,LABELS[i])
        for k,col in [("matched_aids",LIGHT),("retained_aids",TEAL)]:
            a.barh(i,53*row[k]/scale,left=31,height=.57,color=col)
        label(a,100,i,f"{int(row.retained_aids)} / {int(row.matched_aids)}",ha="right",weight="bold")
    fig.text(.035,.559,"B    Rat neuronal assays for PBO + prallethrin",size=14,weight="bold")
    fig.text(.965,.559,f"{len(keep)} of {len(events)} retained",ha="right",color=MUTED)
    b=panel(fig,[.035,.436,.93,.114],len(keep),1)
    x=0
    for status,name,col in zip(order,["Both active","Discordant","Both inactive"],[TEAL,OCHRE,NAVY]):
        n=int(keep.status.eq(status).sum())
        for j in range(n):
            b.barh(0,.945,left=x+j+.0275,height=.62,color=col)
        label(b,x+n/2,0,f"{n}",color="white",size=13,ha="center",weight="bold",
              bbox=dict(fc=col,ec="none",pad=1.8))
        label(b,x+n/2,.62,name,ha="center",fontsize=11)
        x+=n
    fig.text(.035,.347,"C    Bliss independence",size=14,weight="bold")
    fig.text(.965,.347,"Teaching example only   •   Larger values mean greater effect",ha="right",color=MUTED,size=11.2)
    ea,eb,e = example.effect_a, example.effect_b, example.expected
    fig.text(.035,.292,f"Bliss expected {e:.0%}   =   {ea:.2f} + {eb:.2f} − {ea:.2f} × {eb:.2f}",
             size=12.3,weight="bold",color=NAVY)
    fig.text(.965,.292,"Δ = joint − expected (percentage points)",ha="right",size=10.6,color=MUTED)
    c=fig.add_axes([.13,.133,.61,.138])
    c.set(xlim=(.34,.80),ylim=(2.55,-.55),yticks=range(3),
          yticklabels=[r.illustrative_type.capitalize() for r in illustrations.itertuples()])
    c.spines[["top","right","left"]].set_visible(False)
    c.spines["bottom"].set_color("#A8BAC8")
    c.tick_params(axis="y",length=0,labelsize=11.5,pad=8,colors=NAVY)
    c.tick_params(axis="x",length=3,labelsize=10.5,colors=MUTED)
    c.set_xticks([.4,.5,e,.7,.8],labels=["40%","50%",f"{e:.0%}","70%","80%"])
    c.get_xticklabels()[2].set_color(TEAL)
    c.get_xticklabels()[2].set_weight("bold")
    c.grid(axis="x",color=LIGHT,lw=.8,zorder=0)
    c.axvline(float(example.expected),color=TEAL,lw=2.2,ls="--",zorder=1)
    for i,(row,ink) in enumerate(zip(illustrations.itertuples(),["#225876",TEAL,OCHRE])):
        joint=float(row.joint_effect)
        expected=float(row.expected)
        c.plot([min(joint,expected),max(joint,expected)],[i,i],color=ink,lw=5,
               solid_capstyle="round",zorder=2)
        c.scatter([joint],[i],s=90,color=ink,edgecolor="white",lw=1.2,zorder=3)
        delta=float(row.delta)*100
        offset=f"{delta:+.0f} pp" if delta else "0 pp"
        c.text(.965, i, f"Joint {joint:.0%}     Δ {offset}", transform=mpl.transforms.blended_transform_factory(fig.transFigure, c.transData),ha="right",va="center",
               size=10.6,color=ink,weight="bold",clip_on=False)
    fig.add_artist(Rectangle((.035,.013),.93,.063,transform=fig.transFigure,color=LIGHT,lw=0,zorder=0))
    fig.text(.5,.0445,f"Study data   |   {int(screen.eligible_triplets.sum())} of {len(screen)} pairs with comparable A, B and joint effects.   Type undetermined.",
             ha="center",va="center",size=11.6,weight="bold")
    save(fig,"assays")

def interactions():
    frame_data = pd.read_csv(EXP.parent / "data/neuro_comparison/study_extract.csv").set_index("contrast")
    matrix = read("interactions")
    states = ["neither ingredient", "one ingredient", "split across studies", "same contrast"]
    counts = matrix.overlap.value_counts().reindex(states, fill_value=0)
    if (counts.sum() != 48 or counts.iloc[-1] or frame_data.pmid.nunique() != 7
            or matrix.eligible_triplets.sum() or matrix.binary_experiment_pmids.notna().any()):
        raise ValueError("Reassess study overlap and the figure interpretation")
    bayley=json.loads((EXP.parent/"data/neuro_comparison/bayley_table2.json").read_bytes())
    fig = frame("Neurotoxicity findings across seven studies", 9.15,
                "Observed associations and cell responses use study-specific comparison models.")
    fig.text(.035,.874,"A    Childhood development and co-exposure to lead and manganese",
             size=14,weight="bold")
    fig.text(.035,.838,"Difference in lead slopes at high vs midrange manganese   •   Claus Henn et al. (2012)",
             size=10.9,color=MUTED)
    ax=fig.add_axes([.387,.671,.304,.15])
    ax.set(xlim=(-2.4,.87), ylim=(-.5,3.5), yticks=[], xticks=[-2,-1,0])
    ax.spines[:].set_visible(False)
    ax.tick_params(length=0,labelsize=11,colors=MUTED,pad=0)
    ax.axvline(0,color=MUTED,lw=1)
    for idx,r in enumerate(bayley["adjusted_high_Mn_by_lead"]):
        ypos=.671+.15*(3.5-idx)/4
        short=r["month"]==12
        colour=TEAL if short else "#45618A"
        fig.text(.035,ypos,"Mental" if r["endpoint"]=="MDI" else "Psychomotor",va="center",size=11.9)
        fig.text(.205,ypos,f"{r['month']} mo  (n={r['n']})",va="center",size=11.3,color=colour)
        beta,lo,hi=r["beta"],r["ci_low"],r["ci_high"]
        ax.errorbar(beta,3-idx,xerr=[[beta-lo],[hi-beta]],fmt="o" if short else "s",
                    ms=7,color=colour,capsize=3,lw=2.4)
        text=f"{beta:.2f}  ({lo:.2f}, {hi:.2f})".replace("-","−")
        fig.text(.965,ypos,text,va="center",ha="right",weight="bold",size=11.9,color=colour)
    fig.text(.035,.63,"Adjusted β in points per µg/dL lead (95% CI)   •   Lower scores are adverse. Samples overlap.",
             size=11,color=MUTED)
    fig.text(.035,.582,"B    What did each study compare?",size=14,weight="bold")
    fig.text(.965,.582,"Reported observations within each model",ha="right",color=MUTED,size=11.5)
    entries=[
        ("H1","Prenatal PBO\nHorton 2011","36-month development","Lower scores with PBO",NAVY),
        ("H2","OP + pyrethroid biomarkers\nEadeh 2023","ADHD symptoms","No interaction detected",NAVY),
        ("H3","Arsenic + lead\nFreire 2018","Child cognition","Synergistic association",OCHRE),
        ("H4","Manganese + mercury\nFreire 2018","Child development","Antagonistic association","#36528A"),
        ("C1","Six type II pyrethroids\nRomero 2015","SH-SY5Y¹  •  oxidative stress","Fits dose addition",TEAL),
        ("C3","Imidacloprid + acetamiprid\nCheng 2020","SK-N-SH  •  cell growth","Synergy then antagonism²",OCHRE),
        ("C5","Cylindrospermopsin + chlorpyrifos\nHinojosa 2020","SH-SY5Y  •  cytotoxicity","Antagonism","#36528A"),
    ]
    for i,(key,exposure,metric,finding,ink) in enumerate(entries):
        y=.541-.043*i
        if i in (0,4):
            n=4 if i==0 else 3
            fig.add_artist(Rectangle((.035,y-(n-.5)*.043),.115,n*.043-.003,transform=fig.transFigure,
                                     fc=NAVY if i==0 else TEAL,ec="none"))
            fig.text(.0925,y-(n-1)*.0215,"Human\ncohorts" if i==0 else "Human\ncell lines",
                     color="white",ha="center",va="center",weight="bold",size=11.8)
        if i%2==0:
            fig.add_artist(Rectangle((.15,y-.0215),.815,.042,transform=fig.transFigure,fc="#EEF3F7",ec="none"))
        for x,t,col in ((.16,exposure,NAVY),(.505,metric,MUTED),(.957,finding,ink)):
            fig.text(x,y,t,
                     ha="right" if x>.9 else "left",va="center",size=10.5,
                     color=col,weight="bold" if x>.9 else "normal")
    fig.text(.035,.231,"¹ One of three cell lines tested.   ² The same pair changed direction across the response range.",
             size=10.8,color=MUTED)
    fig.text(.035,.194,"C    Ingredient-name overlap only (not a shared response)",weight="bold",size=14)
    fig.text(.965,.194,"7 studies  •  48 project pairs",ha="right",color=MUTED,size=11.3)
    strip=panel(fig,[.035,.118,.93,.052],48,1)
    offset=0
    for n,colour in zip(counts,["#BDCCD9",TEAL,OCHRE,NAVY]):
        for i in range(n):
            strip.barh(0,.9,left=offset+i+.05,height=.8,color=colour)
        offset+=n
    for x,idx,txt,col in [(.035,0,"neither",MUTED),(.24,1,"one",TEAL),(.395,2,"only across studies",OCHRE),(.699,3,"both in one contrast",NAVY)]:
        fig.text(x,.088,f"{counts.iloc[idx]}  {txt}",color=col,size=12.1,weight="bold")
    fig.text(.035,.039,"Two names appear only across separate studies: deltamethrin + PBO and lambda-cyhalothrin + PBO.",
             color=NAVY,size=10.4)
    fig.text(.035,.013,"No project pair has both ingredients in one comparison or a pair-specific Bliss estimate.",
             color=NAVY,size=10.4)
    save(fig,"interactions")

def sensitivity():
    net=read("string").query("screen == 'full'").set_index(["network","channel_filter"])
    pathways=read("pathway_summary").set_index(["background","screen","pathway_id"])
    first=net.loc[("functional","combined_700")]
    fig=frame("How evidence filters and gene pools change the results",5.08,
              f"PBO + prallethrin   /   STRING mapped {int(first.mapped)} of {int(first.query_genes)} shared genes. "
              "Pathway q-values use separate stated backgrounds.")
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
    for x,s in [(16,"Analysis"),(38,"Selected / BG"),(64,"KEGG"),(87,"Reactome")]:
        label(b,x,0,s,ha="center",size=11,color=MUTED)
    rows=[("pair","full","Pair / full"),("pair","strict","Pair / strict"),
          ("project","full","Project / full"),("project","strict","Project / strict")]
    for i,(pool,scope,row_name) in enumerate(rows,1):
        for j,term in enumerate(["hsa00980","R-HSA-211981"]):
            row=pathways.loc[(pool,scope,term)]
            if j==0:
                label(b,0,i,row_name,size=10.4,weight="bold" if i==1 else "normal")
                label(b,38,i,f"{int(row.selected)} / {int(row.n):,}",ha="center",size=10.4,
                      weight="bold" if i==1 else "normal")
            x=64+23*j
            q=float(row.q)
            b.add_patch(Rectangle((x-10,i-.443),20,.886,facecolor=PALE if q<.05 else LIGHT))
            value=f"{q:.3g}" if q>=.001 else f"{q:.2e}".replace("e-0","e−").replace("e-","e−")
            label(b,x,i,value,ha="center",size=11,color=TEAL if q<.05 else NAVY,weight="bold" if i==1 else "normal")
    fig.text(.035,.107,"First four rows use the functional network.\nThe physical network is a separate query.",va="top",size=11,color=MUTED)
    fig.text(.51,.107,"Selected / BG gives the tested pathway gene pool.\nBold = primary analysis. Green = q < 0.05.",va="top",size=11,color=MUTED)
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

def geo_scope_results():
    """Return the three scope-sensitive GEO results shown below the matrix."""
    human=read("human_geo")
    blood=human[
        human.study_id.eq("GSE251778") &
        human.chemical_a.eq("Permethrin") &
        human.chemical_b.eq("Prallethrin") &
        human.gene_symbol.isin(["CD69","NR4A2"])
    ].set_index("gene_symbol")
    sets=pd.read_csv(EXP / "tables" / "h5_geo_set_results.csv")
    rev=sets[
        sets.study_id.eq("GSE53987") &
        sets.contrast.eq("hippocampus: schizophrenia vs control") &
        sets.gene_symbol.eq("REV3L") &
        sets.gene_set.eq("original_12")
    ]
    if set(blood.index)!={"CD69","NR4A2"} or len(blood)!=2 or len(rev)!=1:
        raise ValueError("Check the blood counterexample and REV3L adjustment scopes")
    return blood,rev.iloc[0]

def geo():
    counts=geo_counts()
    blood_results,rev=geo_scope_results()
    fig=frame("Psychiatric case–control contrasts in brain and blood",8.15,
              "Each cell gives nominal hits, contrast-wide BH discoveries and candidate-pair genes tested.")
    a=panel(fig,[.035,.322,.93,.505],100,11)
    for j,name in enumerate(LABELS):
        x=44+22.4*j
        label(a,x,-.99,name.replace(" + "," +\n"),ha="center",size=12,weight="bold")
        # Compact, separated headers remain legible after the 10-inch source
        # figure is scaled to the report's 171 mm text width.
        for dx,key in [(-6.8,"Raw"),(0,"BH"),(6.8,"Tested")]:
            label(a,x+dx,.02,{"Raw":"p<.05","BH":"q<.05","Tested":"tested"}[key],
                  ha="center",size=8.5,color=MUTED)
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
                for dx,value in [(-6.8,row.nominal),(0,row.bh),(6.8,row.tested)]:
                    label(a,x+dx,i,str(value),ha="center",weight="bold" if dx==0 else "normal",
                          color=TEAL if row.bh and dx==0 else NAVY if dx==0 else MUTED)
    fig.text(.035,.275,
             "Tested = candidate-pair genes available in that contrast. BH family = all genes tested in each contrast.",
             color=MUTED,size=10.8)
    fig.text(.035,.242,
             "BH families: 20,848 brain; 16,333 blood. Diagnosis contrasts; no pesticide exposure measurement.",
             color=MUTED,size=10.8)
    b=fig.add_axes([.035,.032,.93,.165])
    b.axis("off")
    b.text(0,1.08,"B    Findings that change with the adjustment scope",transform=b.transAxes,
           color=NAVY,size=12.2,weight="bold")
    cells=[["Gene","Disease contrast","log2 FC","BH q","Adjustment scope"]]
    for gene in ("CD69","NR4A2"):
        row=blood_results.loc[gene]
        cells.append([gene,"Blood · depression",f"{row.log2fc:+.3f}",
                      f"{row.contrast_wide_fdr_bh:.3g}","contrast-wide · 16,333 genes"])
    cells.append(["REV3L","Hippocampus · schizophrenia",f"{rev.log2fc:+.3f}",
                  f"set {rev.set_fdr_bh:.3g} / contrast {rev.fdr_bh:.3g}",
                  "12-gene set / 20,848 genes"])
    table=b.table(cellText=cells,colWidths=[.10,.30,.12,.22,.26],cellLoc="center",bbox=[0,0,1,.82])
    table.auto_set_font_size(False)
    for (i,j),cell in table.get_celld().items():
        cell.set_facecolor(NAVY if i==0 else (PALE if i<3 and j==3 else "#F3F7FA" if i%2 else LIGHT))
        cell.set_edgecolor("white")
        cell.set_text_props(color="white" if i==0 else NAVY,
                            weight="bold" if i==0 or (i<3 and j==3) else "normal",
                            fontsize=9.2 if i else 9.6)
        if j in (0,1,4) and i:
            cell.get_text().set_ha("left")
            cell.PAD=.04
    save(fig,"geo")

if __name__=="__main__":
    with mpl.rc_context(STYLE):
        assays()
        interactions()
        sensitivity()
        geo()
