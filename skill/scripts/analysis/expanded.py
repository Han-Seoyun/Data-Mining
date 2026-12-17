"""Offline evidence graph. No mixture response inferred from projected paths."""
from collections import defaultdict
from pathlib import Path
import pandas as pd
import matplotlib.pyplot as plt

R = Path(__file__).resolve().parents[3]
D,T,F = R/'data', R/'experiment/tables', R/'experiment/figures'
def read(p):
    return pd.read_csv(p,dtype=str,keep_default_na=False)

def join(xs):
    return '|'.join(sorted(set(xs)))

def main():
    pairs = read(T/'network48.csv')
    x = read(T/'chemical_identifier_crosswalk.csv')
    names = set(pairs.chemical_a)|set(pairs.chemical_b)
    cas = dict(zip(x.cas,x.chemical_name))
    u = read(D/'expanded_uniprot.csv')
    uni = defaultdict(set)
    for acc,g,ids,taxon,*_ in u.values:
        assert taxon=='9606'
        for i in ids.strip(';').split(';'):
            if i: uni[g,i].add(acc)
    edges = set()
    def add(c,i,g,source,ref,context=False):
        if c in names and i:
            edges.add((c,i,g,source,ref,'context' if context else 'screen',join(uni.get((g,i),[]))))
    for a in read(D/'ctd_human_chemical_gene_interactions.csv').itertuples():
        if a.organism=='Homo sapiens' and a.interaction_directness=='standalone':
            add(cas[a.input_cas],a.entrez_gene_id,a.gene_symbol,'CTD',a.source_url)
    for source,file in [('PubChem','pubextra'),('EPA','epaextra')]:
        for a in read(D/(file+'_edges.csv')).itertuples():
            add(a.chemical_name,a.gene_id,a.gene_symbol,source,a.source_url+('#AEID='+a.aid if source=='EPA' else ''),a.chemical_name=='Polyethylene glycol monostearate')
    for a in read(D/'expanded_literature.csv').itertuples():
        if a.tier!='negative':
            assert (a.gene_symbol,a.gene_id) in uni
            add(cas[a.cas],a.gene_id,a.gene_symbol,'Paper',a.source_url,a.tier=='grade')
    for a in read(D/'chembl_human_target_activities.csv').itertuples():
        if a.target_organism=='Homo sapiens' and a.target_type=='SINGLE PROTEIN' and a.activity_evidence_class=='active' and a.identity_match_level.startswith('exact'):
            for (g,i),accessions in uni.items():
                if a.gene_symbol==g and a.uniprot_accession in accessions:
                    add(a.chemical_name,i,g,'ChEMBL',a.source_url)
    cols='chemical gene_id symbol source url tier reviewed_accessions'.split()
    e=pd.DataFrame(sorted(edges),columns=cols)
    e.to_csv(T/'expanded_edges.csv',index=False)
    strict=defaultdict(set)
    context=defaultdict(set)
    refs=defaultdict(set)
    for a in e.itertuples():
        context[a.chemical].add(a.gene_id)
        if a.tier=='screen':
            strict[a.chemical].add(a.gene_id)
            refs[a.chemical,a.gene_id].add(a.source)
    diag=defaultdict(set)
    papers=defaultdict(set)
    label,sym={},{}
    for a in read(D/'ctd_neuro_mental_gene_disease.csv').itertuples():
        if 'Mental disorder' not in a.slim_mappings or 'Nervous system disease' in a.slim_mappings: continue
        if not a.pubmed_ids or not uni.get((a.gene_symbol,a.gene_id)): continue
        diag[a.gene_id].add(a.disease_id)
        label[a.disease_id]=a.disease_name
        sym[a.gene_id]=a.gene_symbol
        papers[a.gene_id,a.disease_id].update(a.pubmed_ids.split('|'))
    rows,paths=[],[]
    for p in pairs.itertuples():
        a,b=p.chemical_a,p.chemical_b
        A,B=strict[a],strict[b]
        covered=bool(A and B)
        grade=bool(context[a] and context[b])
        status='baseline' if p.ctd_covered=='True' else 'added' if covered else 'context_only' if grade else 'one_side' if context[a] or context[b] else 'neither'
        def diseases(gs):
            return {d for i in gs for d in diag[i]}
        shared=diseases(A)&diseases(B)
        for d in sorted(shared):
            for c,gs in [(a,A),(b,B)]:
                for i in sorted(gs):
                    if d in diag[i]:
                        paths.append([a,b,status,c,i,sym[i],join(refs[c,i]),d,label[d],join(papers[i,d]),i in A&B])
        rows.append([a,b,status,len(A),len(B),len(A&B) if covered else None,join(A&B),len(shared) if covered else None,
                     join(label[d] for d in shared),join(label[d] for d in diseases(A&B)),join(c for c in (a,b) if not strict[c]),
                     join(c for c in (a,b) if context[c] and not strict[c])])
    out=pd.DataFrame(rows,columns='chemical_a chemical_b status genes_a genes_b shared_genes shared_ids shared_mental_count shared_mental same_gene_mental missing_screen context_only_materials'.split())
    assert len(out)==48 and sum(out.status=='baseline')==7
    for exclude in ['PubChem','EPA','PubChem|EPA']:
        retained = e[(e.tier=='screen')&~e.source.isin(exclude.split('|'))]
        sets = retained.groupby('chemical').gene_id.agg(set).to_dict()
        def overlap(a,b):
            return len(sets[a]&sets[b]) if a in sets and b in sets else None
        out['common_without_'+exclude.replace('|','_')] = [overlap(a,b) for a,b in zip(out.chemical_a,out.chemical_b)]
    out.to_csv(T/'expanded_pairs.csv',index=False,float_format='%.0f')
    path=pd.DataFrame(paths,columns='chemical_a chemical_b status chemical gene_id symbol sources disease_id disease disease_pmids common_gene'.split())
    path.to_csv(T/'expanded_paths.csv',index=False)
    print(out.status.value_counts().to_dict())
    draw(path)
    overview(path)

def display_label(name):
    return {'d-Phenothrin':'Phenothrin (26002-80-2)','Zeta-Cypermethrin':'Cypermethrin (52315-07-8)'}.get(name,name)

def draw(path):
    # Candidate and two contrasts. Preserve adjacency; no causal arrows.
    pbo='Piperonyl butoxide'
    base=read(T/'network48_diseases.csv')
    base=base[(base.chemical_a==pbo)&(base.chemical_b=='Pyrethrins')]
    groups=[]
    cg=set()
    gd=set()
    for r in base.itertuples():
        for c,genes in [(r.chemical_a,r.genes_a),(r.chemical_b,r.genes_b)]:
            for g in genes.split('|'):
                cg.add((c,g))
                gd.add((g,r.disease))
    groups.append(('Original pair   /   CTD only',[pbo,'Pyrethrins'],['IL1B','AKT1','CASP4','CYP1A1','CYP1A2','CYP2B6'],['Schizophrenia','Autism Spectrum Disorder'],cg,gd))
    scope=['Anxiety Disorders','Schizophrenia','Depressive Disorder','Bipolar Disorder']
    for a,b in [('Deltamethrin',pbo),('Prallethrin','d-Phenothrin')]:
        q=path[(path.chemical_a==a)&(path.chemical_b==b)&path.common_gene&path.disease.isin(scope)]
        cg=set(zip(q.chemical,q.symbol))
        gd=set(zip(q.symbol,q.disease))
        order=['SLC6A3','TNF','COL3A1','CCL2','NR3C1']
        genes=sorted(set(q.symbol),key=lambda g: (order.index(g) if g in order else 3.5,g))
        groups.append(('Expanded screen   /   shared genes',[a,b],genes,[d for d in scope if d in set(q.disease)],cg,gd))
    fig=plt.figure(figsize=(11,10.8),facecolor='white')
    ink='#17354B'
    colors=['#006B68','#27538B','#843E65']
    fig.suptitle('Chemical, gene and mental disorder connections',y=.981,fontsize=19,weight='bold',color=ink)
    fig.text(.5,.938,'Solid lines show chemical records. Dashed lines show separate gene–disorder associations.',ha='center',fontsize=11,color=ink)
    xs=[.18,.49,.793]
    for x,s,col in zip(xs,['CHEMICAL','HUMAN GENE','DISORDER TERM'],colors):
        fig.text(.04+.92*x,.898,s,ha='center',fontsize=10,weight='bold',color=col)
    for j,(heading,cs,gs,ds,cg,gd) in enumerate(groups):
        assert set(gs)=={v for _,v in cg}=={v for v,_ in gd} and len(gs)<=6
        ax=fig.add_axes([.04,.64-.252*j,.92,.243])
        ax.set(xlim=(0,1),ylim=(0,1))
        ax.axis('off')
        ax.axhline(.995,color='#C7D6DD',lw=1)
        ax.text(.014,.887,'ABC'[j]+'    '+heading,fontsize=11,weight='bold',color=ink)
        pos={}
        for col,items in enumerate([cs,gs,ds]):
            for i,name in enumerate(items):
                y=.435+(.72 if col else .47)*(.5-i/(len(items)-1)) if len(items)>1 else .435
                pos[name]=(xs[col],y)
                ax.text(xs[col],y,display_label(name),ha='center',va='center',color='white' if col!=1 else colors[1],
                        fontsize=10.5,weight='bold' if col==1 else 'normal',
                        bbox=dict(boxstyle='round,pad=.33',fc=colors[col] if col!=1 else '#E9F1FB',ec=colors[col],lw=1),zorder=3)
        for k,edges in enumerate([cg,gd]):
            for left,right in sorted(edges):
                x,y=pos[left]
                u,v=pos[right]
                ax.plot([x,u],[y,v],color=['#539A97','#A46587'][k],ls=['-','--'][k],lw=1.45,zorder=1)
    fig.text(.055,.086,'A    All shared CTD mental disorder terms under the restricted rule. Different genes can lead to the same term.',color=ink,fontsize=10)
    fig.text(.055,.061,'B–C    Shared genes linked to four selected terms. The expanded screen includes human targets in laboratory assays.',color=ink,fontsize=10)
    fig.text(.055,.026,'Lines indicate database associations. They do not establish a clinical diagnosis, causality or a combined effect.',color=ink,weight='bold',fontsize=10)
    fig.savefig(F/'mental_network.png',dpi=320,facecolor='white')
    plt.close(fig)

def overview(path):
    ds=['Anxiety Disorders','Schizophrenia','Depressive Disorder','Bipolar Disorder']
    q=path[(path.status=='added')&path.common_gene&path.disease.isin(ds)]
    cs=['Prallethrin','Piperonyl butoxide','Zeta-Cypermethrin','Calcium dodecylbenzenesulfonate','d-Phenothrin','Deltamethrin','Sodium dodecyl sulfate','Lambda-cyhalothrin','Polyoxyethylene(1,1,3,3-tetramethylbutyl) phenyl ether','Bis(2-ethylhexyl) maleate']
    gs=['SLC6A3','TNF','COL3A1','NR3C1','CCL2','TP53','IL6']
    assert set(q.symbol)==set(gs) and set(q.chemical)==set(cs)
    cg=set(zip(q.chemical,q.symbol))
    gd=set(zip(q.symbol,q.disease))
    fig,ax=plt.subplots(figsize=(12,7.6))
    fig.subplots_adjust(left=.02,right=.98,bottom=.15,top=.795)
    ax.axis('off')
    ax.set(xlim=(0,1),ylim=(-.06,1.06))
    ink='#17354B'
    fig.suptitle('Shared genes across newly covered pairs',y=.97,fontsize=20,weight='bold',color=ink)
    n=len(q[['chemical_a','chemical_b']].drop_duplicates())
    fig.text(.5,.896,f'{n} pairs have a common gene linked to at least one of the four selected disorder terms',ha='center',color=ink,fontsize=12)
    pos={}
    for k,(items,x,color,header) in enumerate([(cs,.303,'#006B68','CHEMICAL'),(gs,.548,'#27538B','GENE'),(ds,.787,'#843E65','DISORDER TERM')]):
        ax.text(x,1.09,header,color=color,weight='bold',ha=['right','center','left'][k],fontsize=10)
        for j,name in enumerate(items):
            y=1-j/(len(items)-1)
            pos[name]=x,y
            display='Octylphenol ethoxylate (9036-19-5)' if name.startswith('Polyoxyethylene(') else name
            if k==1:
                ax.text(x,y,name,ha='center',va='center',color=color,weight='bold',fontsize=11,bbox=dict(boxstyle='round,pad=.34',fc='#E9F1FB',ec=color),zorder=4)
            else:
                sign=1 if k==2 else -1
                ax.scatter(x,y,s=85,color=color,zorder=3)
                ax.text(x+.016*sign,y,display_label(display),ha='left' if sign==1 else 'right',va='center',fontsize=11,color=ink)
    for k,edges in enumerate([cg,gd]):
        for a,b in sorted(edges):
            x,y=pos[a]
            u,v=pos[b]
            ax.plot([x,u],[y,v],lw=1.25,ls='--' if k else '-',color='#A46587' if k else '#539A97',alpha=.85 if k else .64,zorder=1)
    fig.text(.04,.078,'Solid lines represent chemical–gene records. Dashed lines represent literature associations with disorder terms.',fontsize=10,color=ink)
    fig.text(.04,.042,'Only observed product pairs were screened. A shared node does not establish joint exposure or a health effect.',fontsize=10,color=ink)
    fig.savefig(F/'mental_overview.png',dpi=320,facecolor='white')
    plt.close(fig)

if __name__=='__main__':
    main()
