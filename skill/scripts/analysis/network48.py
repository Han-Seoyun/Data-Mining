"""Compare evidence coverage and CTD graph projections for all product pairs."""
from collections import defaultdict
from pathlib import Path
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap
import numpy as np

ROOT = Path(__file__).resolve().parents[3]
D, T = ROOT/"data", ROOT/"experiment/tables"


def read(path):
    return pd.read_csv(path, dtype=str, keep_default_na=False)


def join(values):
    return "|".join(sorted(set(values)))


def main():
    pairs = read(T/"case_pair_shared_evidence.csv")
    keys = ["chemical_a", "chemical_b"]
    if len(pairs)!=48 or pairs.duplicated(keys).any():
        raise ValueError("Unexpected pair universe")
    fixed = read(D/"pair_human_review.csv")
    observations = fixed.groupby(keys).record.agg(join).to_dict()
    if not set(observations).issubset(set(zip(pairs.chemical_a,pairs.chemical_b))):
        raise ValueError("Unmapped clinical record")
    audit = read(T/"audit_pair_diseases.csv").set_index(keys)
    ctd = read(D/"ctd_human_chemical_gene_interactions.csv")
    ctd = ctd[(ctd.organism=="Homo sapiens") & (ctd.interaction_directness=="standalone")]
    genes, actions = defaultdict(set), defaultdict(set)
    for r in ctd.itertuples():
        genes[r.input_cas].add(r.entrez_gene_id)
        for token in r.interaction_action.split("|"):
            direction, _, measure = token.partition("^")
            if direction in ("increases","decreases") and measure in ("activity","expression"):
                actions[r.input_cas,r.entrez_gene_id,r.gene_forms,measure].add(direction)
    symbols = dict(zip(ctd.entrez_gene_id,ctd.gene_symbol))
    dx = read(D/"ctd_neuro_mental_gene_disease.csv")
    labels = dict(zip(dx.disease_id,dx.disease_name))
    graph = defaultdict(lambda:defaultdict(set))
    references = defaultdict(set)
    for r in dx.itertuples():
        if "Mental disorder" in r.slim_mappings and "Nervous system disease" not in r.slim_mappings:
            graph["mental"][r.gene_id].add(r.disease_id)
            references[r.gene_id,r.disease_id].update(set(r.pubmed_ids.split("|"))-{""})
        if "Nervous system disease" in r.slim_mappings:
            graph["neuro"][r.gene_id].add(r.disease_id)
        if r.disease_id=="MESH:D020258":
            graph["tox"][r.gene_id].add(r.disease_id)
    expr = read(D/"human_neuro_expression_evidence.csv")
    brain = expr[(expr.study_id=="GSE53987") & (expr.human_model_class=="brain_tissue")]
    brain_genes = set(brain.gene_symbol)
    assays = read(D/"pubchem_aop442_neuro_assays.csv")
    human_ke = assays[(assays.activity_outcome=="Active") & (assays.evidence_tier=="KE_SUPPORTIVE") &
                      (assays.human_relevance_class=="HUMAN_TARGET_AND_SYSTEM")]
    events = human_ke.groupby("chemical_name").aop442_event_id.agg(set).to_dict()
    from urllib.parse import parse_qs, urlsplit
    string = read(D/"string48.csv")
    if string["query"].nunique()!=1 or not string.ncbiTaxonId.eq("9606").all() or not string.score.astype(float).ge(.7).all():
        raise ValueError("Check STRING export")
    query_genes = set(parse_qs(urlsplit(string["query"].iloc[0]).query)["identifiers"][0].splitlines())
    protein = {(min(r.preferredName_A,r.preferredName_B),max(r.preferredName_A,r.preferredName_B)):float(r.escore)
               for r in string.itertuples()}
    rows, detail, directions = [], [], []
    for r in pairs.itertuples():
        key = r.chemical_a,r.chemical_b
        a,b = genes[r.cas_a],genes[r.cas_b]
        shared = a & b
        if len(shared)!=int(r.ctd_shared_entrez_genes_standalone_only):
            raise ValueError(key)
        row = dict(zip(keys,key),cases=int(r.cooccurrence_case_count),genes_a=len(a),genes_b=len(b),
                   ctd_covered=bool(a and b),reviewed_human_records=observations.get(key,""),
                   shared_ke_all_species=int(r.pubchem_shared_active_ke_annotations),
                   matched_human_ke=join(events.get(key[0],set()) & events.get(key[1],set())))
        if a and b:
            row.update(shared_genes=len(shared),gene_jaccard=len(shared)/len(a|b),
                       shared_brain_genes=len({symbols[g] for g in shared} & brain_genes))
            same, opposite = set(),set()
            for cas,g,form,measure in sorted(actions):
                if cas!=r.cas_a or g not in shared:
                    continue
                left = actions[cas,g,form,measure]
                right = actions.get((r.cas_b,g,form,measure),set())
                if not right:
                    continue
                if left & right:
                    same.add(g)
                if len(left|right)>1:
                    opposite.add(g)
                directions.append([*key,symbols[g],form,measure,join(left),join(right)])
            row.update(same_direction_clean=len(same-opposite),opposed_or_mixed=len(opposite))
            for layer in ("mental","neuro","tox"):
                def project(gs):
                    return {d for g in gs for d in graph[layer].get(g,set())}
                x,y = project(a),project(b)
                row[layer+"_shared"] = len(x&y)
                if layer!="mental":
                    continue
                row["mental_jaccard"] = len(x&y)/len(x|y) if x|y else None
                row["mental_broad"] = int(float(audit.loc[key,"broad_shared_count"]))
                if x&y != set(audit.loc[key,"strict_shared_ids"].split("|"))-{""}:
                    raise ValueError(("Disease ID mismatch",key))
                different, brain_match = 0,0
                cross = set()
                for d in sorted(x&y):
                    sides = [{g for g in gs if d in graph[layer].get(g,set())} for gs in (a,b)]
                    refs = [{pm for g in gs for pm in references[g,d]} for gs in sides]
                    unique = bool(refs[0]-refs[1] and refs[1]-refs[0])
                    different += unique
                    edge_set = {tuple(sorted((symbols[u],symbols[v]))) for u in sides[0] for v in sides[1] if u!=v} & set(protein)
                    cross.update(edge_set)
                    tissue = set(brain.loc[brain.condition==labels[d],"gene_symbol"])
                    present = all(any(symbols[g] in tissue for g in gs) for gs in sides)
                    brain_match += present
                    detail.append([*key,d,labels[d],*[join(symbols[g] for g in gs) for gs in sides],
                                   *[join(z) for z in refs],unique,present,labels[d] in set(brain.condition),
                                   join("~".join(e) for e in edge_set),join("~".join(e) for e in edge_set if protein[e]>0)])
                row.update(string_links=len(cross),string_experimental_channel=sum(protein[e]>0 for e in cross),mental_nonshared_pmids=different,brain_concordant_ids=brain_match)
        rows.append(row)
    frame = pd.DataFrame(rows)
    if {g for entry in detail for side in entry[4:6] for g in side.split("|")} != query_genes:
        raise ValueError("Refresh STRING for the changed disease paths")
    for name,fields in [
        ("papers48_review",["query_status","total_hits","returned_records","keyword_human_neuro_candidates","manual_evidence_class","manual_note"]),
        ("trials48_pair_screen",["registry_common_trials","same_intervention_trials","product_follow_up_trials","direct_pair_neuro_or_psychiatric_trial"]),
    ]:
        source = read(D/(name+".csv"))
        frame = frame.merge(source[keys+fields],on=keys,how="left",validate="1:1")
        if frame[fields[0]].isna().any():
            raise ValueError("Missing pair in "+name)
    frame.to_csv(T/"network48.csv",index=False,float_format="%.5g")
    pd.DataFrame(detail,columns=keys+["disease_id","disease","genes_a","genes_b","pmids_a","pmids_b",
                                  "distinct_reference_each_side","brain_both","matching_brain_contrast_available","string_links","string_experimental_channel"]).to_csv(
                                      T/"network48_diseases.csv",index=False)
    pd.DataFrame(directions,columns=keys+["gene","form","measure","direction_a","direction_b"]).to_csv(
        T/"network48_direction.csv",index=False)
    plot(frame[frame.ctd_covered].sort_values("cases",ascending=False,kind="stable"))


def plot(df):
    names = (df.chemical_a+" + "+df.chemical_b).str.replace("Piperonyl butoxide","PBO").str.replace("페퍼민트오일","peppermint oil")
    navy, muted = "#15334E", "#425F74"
    palette = ListedColormap(["#F2F6F9", "#D9EEE9", "#97D0C4", "#10776F", "#225876", navy])
    fig,(ax,bx) = plt.subplots(1,2,figsize=(11,6.25),gridspec_kw={"width_ratios":[1,1.8]})
    fig.subplots_adjust(left=.30,right=.97,top=.76,bottom=.25,wspace=.18)
    fig.suptitle("CTD gene and psychiatric annotations by ingredient pair",weight="bold",fontsize=17,y=.968,x=.033,ha="left",color=navy)
    fig.text(.033,.877,"Both ingredients have human CTD records for 7 of 48 pairs. The other 41 lack coverage on at least one side.",color=muted,fontsize=12)
    for a,cols,labels,title in [(ax,["shared_genes","same_direction_clean"],["All","Concordant"],"Common genes"),
        (bx,["mental_broad","mental_shared","mental_nonshared_pmids"],["Broad","Restricted","Distinct PMIDs"],"Shared mental disorder IDs")]:
        z = df[cols].to_numpy()
        a.imshow(z,cmap=palette,vmin=0,vmax=5,aspect="auto")
        a.set(yticks=range(len(df)),yticklabels=names if a is ax else [],xticks=range(len(cols)),xticklabels=labels)
        a.set_title(title,weight="bold",pad=10,color=navy,fontsize=13)
        a.spines[:].set_visible(False)
        a.tick_params(length=0,pad=7,colors=navy,labelsize=11)
        for (i,j),v in np.ndenumerate(z):
            a.text(j,i,int(v),ha="center",va="center",color="white" if v>=3 else navy,weight="bold",fontsize=12)
    fig.text(.033,.106,"Concordant genes have matching form, measure and direction after conflicting records are excluded.",fontsize=11,color=muted)
    fig.text(.033,.05,"Distinct PMIDs require a separate disease citation unique to each ingredient. Counts represent annotations.",fontsize=11,color=muted)
    fig.savefig(ROOT/"experiment/figures/network48.png",dpi=320,facecolor="white")
    plt.close(fig)


if __name__=="__main__":
    main()
