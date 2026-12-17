"""Offline human context. No exposure attribution from survey biomarkers."""
import json
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from expanded import D, T, F, read, join

J = D/'human/joint'


def survey():
    a = pd.read_csv(D/'human/nhanes_2013_adults.csv')
    a = a.merge(pd.read_csv(J/'tcpyr.csv'), on='SEQN', how='left', validate='1:1', indicator=True)
    assert a._merge.eq('both').all()
    # SAS XPORT numeric zero may decode to ~5.4e-79.
    a['URDCPMLC'] = a.URDCPMLC.mask(a.URDCPMLC.abs()<1e-60, 0)
    assert a.URDCPMLC.dropna().isin([0,1]).all()
    q = a[[f'DPQ0{i}0' for i in range(1,10)]]
    a['score'] = q.where(q.isin(range(4))).sum(axis=1,min_count=9)
    valid = (a.RIDAGEYR.ge(20) & a.score.notna() & a.DMDEDUC2.isin(range(1,6))
             & a.RIAGENDR.isin([1,2]) & a[['WTSC2YR','URXOPM','URXCPM','URXUCR']].gt(0).all(axis=1)
             & a[['URDOPMLC','URDCPMLC','SDMVSTRA','SDMVPSU']].notna().all(axis=1))
    rows = []
    for model in ['Single','Joint','Product','Detected']:
        d = a[valid & ((a.URDOPMLC.eq(0) & a.URDCPMLC.eq(0)) if model=='Detected' else True)]
        w, y = d.WTSC2YR.to_numpy(), d.score.to_numpy()
        z = np.log2(d[['URXOPM','URXCPM']].to_numpy())
        b,c = (z-np.average(z,axis=0,weights=w)).T
        terms = {'3-PBA':b}
        if model!='Single':
            terms['TCPy'] = c
        if model in ['Product','Detected']:
            terms['3-PBA x TCPy'] = b*c
        x = np.column_stack([np.ones(len(d)),*terms.values(),(d.RIDAGEYR-50)/10,
                             d.RIAGENDR==2,np.log2(d.URXUCR),*[d.DMDEDUC2==j for j in range(2,6)]])
        bread = np.linalg.inv(x.T @ (w[:,None]*x))
        beta = bread @ (x.T @ (w*y))
        sw = np.sqrt(w)
        np.testing.assert_allclose(beta,np.linalg.lstsq(x*sw[:,None],y*sw,rcond=None)[0],atol=1e-9)
        for i,term in enumerate(terms,1):
            score = (x @ bread[:,i])*w*(y-x @ beta)
            psu = d.assign(inf=score).groupby(['SDMVSTRA','SDMVPSU']).inf.sum()
            groups = psu.groupby(level=0)
            assert len(psu)==30 and groups.size().eq(2).all()
            se = np.sqrt((groups.var()*groups.size()).sum())
            delta = 2.131449546*se
            rows.append([model,term,len(d),int(d.URDOPMLC.sum()),int(d.URDCPMLC.sum()),
                         beta[i],se,beta[i]-delta,beta[i]+delta])
    r = pd.DataFrame(rows,columns='model term n below_pba below_tcpy beta se low high'.split())
    r.to_csv(T/'joint_markers.csv',index=False,float_format='%.8f')
    return r


def evidence():
    p = read(J/'proteins.csv').merge(read(J/'tissue.csv'),on=['gene','ensembl'],validate='1:1')
    assert len(p)==12 and p.entrez.is_unique
    e = read(T/'expanded_edges.csv')
    pair = ['Piperonyl butoxide','Pyrethrins']
    e = e[e.chemical.isin(pair)&e.tier.eq('screen')]
    shared = set(e.groupby('gene_id').chemical.nunique().loc[lambda x:x==2].index)
    assert len(shared)==7 and shared<=set(p.entrez)
    assays = []
    for f,db,col in [('epaextra_edges','EPA','assay_endpoint'),('pubextra_active_targets','PubChem','assay_name')]:
        for a in read(D/(f+'.csv')).itertuples():
            if a.chemical_name in pair and a.gene_id in shared:
                assays.append([a.chemical_name,a.gene_id,db,a.aid,getattr(a,col),a.source_url])
    for a in read(D/'chembl_human_target_activities.csv').itertuples():
        if (a.chemical_name in pair and a.target_organism=='Homo sapiens' and a.target_type=='SINGLE PROTEIN'
                and a.activity_evidence_class=='active' and a.identity_match_level.startswith('exact')):
            for i in p.loc[p.accession.eq(a.uniprot_accession)&p.gene.eq(a.gene_symbol),'entrez']:
                if i in shared:
                    assays.append([a.chemical_name,i,'ChEMBL',a.assay_chembl_id,a.assay_description,a.source_url])
    m = pd.DataFrame(sorted(set(map(tuple,assays))),columns='chemical entrez db assay_id endpoint url'.split())
    m['same_id_both'] = m.groupby(['db','assay_id','entrez']).chemical.transform('nunique').eq(2)
    m.merge(p[['entrez','gene']],on='entrez',validate='m:1').to_csv(T/'joint_assay.csv',index=False)
    dis = read(D/'ctd_neuro_mental_gene_disease.csv')
    dis = dis[dis.slim_mappings.str.contains('Mental disorder') & ~dis.slim_mappings.str.contains('Nervous system disease')]
    exp = read(D/'human_neuro_expression_evidence.csv')
    paths, links = [], []
    for a in p.itertuples():
        matches = e[e.gene_id.eq(a.entrez)]
        assert matches.symbol.eq(a.gene).all()
        sources = [join(matches.loc[matches.chemical.eq(c),'source']) for c in pair]
        dd = dis[dis.gene_id.eq(a.entrez)]
        ex = exp[exp.gene_symbol.eq(a.gene)&exp.study_id.isin(['GSE53987','GSE251778'])]
        for key,name in sorted(json.loads(a.reactome).items()):
            paths.append([a.gene,a.accession,key,name])
        links.append([a.gene,a.entrez,a.accession,a.entrez in shared,*sources,a.brain_distribution,
                      dd.disease_id.nunique(),join(dd.disease_name),join(dd.pubmed_ids),join(ex.study_id+' / '+ex.gene_id+' / '+ex.contrast_id)])
    pd.DataFrame(paths,columns='gene accession reactome_id pathway'.split()).to_csv(T/'joint_pathways.csv',index=False)
    pd.DataFrame(links,columns='gene entrez accession shared pbo pyrethrins brain_RNA mental_n terms pmids expression_contrasts'.split()).to_csv(T/'joint_links.csv',index=False)


def plot(r):
    with plt.rc_context({'font.family':'DejaVu Sans','font.size':11,'font.weight':'normal'}):
        fig,axes = plt.subplots(2,1,figsize=(11,5.8),gridspec_kw={'height_ratios':[3,2]})
        fig.suptitle('Urinary pesticide markers and depressive symptoms',fontsize=18,y=.98,weight='bold')
        fig.text(.5,.89,'NHANES 2013–2014   |   Adults aged 20+   |   Adjusted estimates and 95% confidence intervals',ha='center')
        for ax,ids,labels,title,color in zip(axes,[[0,1,2],[5,8]],
                [['3-PBA alone','3-PBA with TCPy','TCPy with 3-PBA'],['All complete records','Both detected']],
                ['PHQ-9 points per doubling','Change in the 3-PBA slope per doubling of TCPy'],['#16658A','#99491D']):
            ax.set_title(title,fontsize=12,loc='left',weight='bold',pad=9)
            ax.axvline(0,color='#555555',lw=1)
            for y,a in enumerate(r.iloc[ids].itertuples()):
                ax.errorbar(a.beta,y,xerr=2.131449546*a.se,fmt='o',capsize=4,color=color,lw=2)
                ax.text(1.03,y,f'{a.beta:+.3f}  [{a.low:+.3f}, {a.high:+.3f}]',transform=ax.get_yaxis_transform(),va='center')
            ax.set_yticks(range(len(ids)),[f'{l}  (n={n:,})' for l,n in zip(labels,r.iloc[ids].n)])
            ax.set_ylim(len(ids)-.5,-.5)
            ax.grid(axis='x',alpha=.18)
            ax.spines[['left','right','top']].set_visible(False)
        fig.subplots_adjust(left=.30,right=.74,bottom=.15,top=.77,hspace=.82)
        fig.text(.5,.025,'These markers do not identify exposure to the selected product pair. PHQ-9 measures symptoms, not a diagnosis.',ha='center',fontsize=10)
        fig.savefig(F/'joint_markers.png',dpi=300,facecolor='white',bbox_inches=None)
        plt.close(fig)


def main():
    evidence()
    plot(survey())


if __name__=='__main__':
    main()
