"""Matplotlib fifth-cycle figures. All text and layouts are deterministic."""
from audit5 import D,T,F,A,B,read
import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
from matplotlib.colors import to_rgb
import numpy as np
navy,blue,orange,green,gray='#142E46','#006CA7','#B74B00','#106E63','#51677B'
mpl.rcdefaults()
mpl.rcParams.update({'font.family':'DejaVu Sans','text.color':navy,'font.size':11,'savefig.dpi':300})
def sheet(title,h):
    fig=plt.figure(figsize=(9,h),facecolor='white')
    fig.suptitle(title,x=.025,y=.98,ha='left',fontsize=16,weight='bold')
    ax=fig.add_axes([.02,.015,.96,1-.55/h])
    ax.set(xlim=(0,100),ylim=(0,100))
    ax.axis('off')
    return fig,ax
def node(ax,x,y,w,h,label,color=navy,fill=False,size=11):
    ax.add_patch(FancyBboxPatch((x-w/2,y-h/2),w,h,boxstyle='round,pad=0.1,rounding_size=1.3',
        edgecolor=color,facecolor=color if fill else 'white',linewidth=1.2))
    ax.text(x,y,label,ha='center',va='center',fontsize=size,color='white' if fill else color,weight='bold')
def export(fig,key):
    fig.savefig(F/('audit5_'+key+'.png'),metadata={'Software':'Matplotlib'})
    plt.close(fig)
def compare():
    fig,ax=sheet('Product frequency and gene overlap across five pairs',4.55)
    data=[r for r in read(T/'audit5_ranking.csv') if r['original']=='True' or (r['a']==A and r['b']=='Prallethrin')]
    data.sort(key=lambda r:(-int(r['cases']),r['original']!='True'))
    ax.text(1,94,'Product records',weight='bold',color=blue)
    ax.text(46,94,'Shared genes by database selection',weight='bold',color=green)
    ax.text(1,79,'Ingredient pair',color=gray)
    ax.text(38,79,'n / 111',ha='center',color=gray)
    columns=['ctd','shared_genes','common_without_PubChem','common_without_EPA','common_without_PubChem_EPA']
    for i,title in enumerate(['CTD\nonly','All\nsources','Without\nPubChem','Without\nEPA','Without\nboth']):
        ax.text(51+i*10.8,79,title,ha='center',va='center',fontsize=10,weight='bold')
    for j,r in enumerate(data):
        y=65-12*j
        label=r['a'].replace(A,'PBO')+' + '+r['b'].replace('페퍼민트오일','peppermint oil').replace('Sorbitan monooleate','sorbitan\nmonooleate')
        ax.text(1,y,label,va='center',fontsize=10.6,weight='bold' if j==0 else 'normal')
        n=int(r['cases'])
        ax.barh(y,1.38*n,left=31,height=8,color=blue,alpha=.2)
        ax.text(38,y,str(n),weight='bold',ha='center',va='center',color=blue)
        for i,k in enumerate(columns):
            v=int(r[k])
            ax.barh(y,10.45,left=45.78+i*10.8,height=11.4,color=green,alpha=.05+.95*(v/46)**.6)
            ax.text(51+i*10.8,y,str(v),ha='center',va='center',color='white' if v>=19 else navy,weight='bold')
    ax.text(1,3,'Four original candidates and the expanded-screen leader.  PBO = piperonyl butoxide.',color=gray,fontsize=10.5)
    export(fig,'comparison')
def mental():
    fig,ax=sheet('PBO + pyrethrins and psychiatric disease annotations',5.25)
    edges=read(T/'audit5_network.csv')
    d={r['start']:r['scope'] for r in edges if r['relation']=='disease annotation'}
    genes={r['end']:r['start'] for r in edges if r['relation']=='CTD standalone'}
    assert set(d)==set(genes)==set('CYP1A1 CYP1A2 CYP2B6 IL1B AKT1 CASP4'.split())
    ax.text(1,96,'A   CTD only   /   Different genes reach the same disease term',weight='bold')
    for idx,outcome in enumerate(['Autism Spectrum Disorder','Schizophrenia']):
        y=76-31*idx
        for j,g in enumerate(sorted((k for k in d if d[k]==outcome),key=lambda k:(genes[k],k))):
            v=y+9-9*j
            c=genes[g]
            color=blue if c==A else orange
            ax.plot([21,39],[76 if c==A else 45,v],color=color,lw=1.7)
            ax.plot([55,71],[v,y],color=gray,lw=1.35)
            node(ax,47,v,16,7.4,g,color)
        node(ax,84,y,26,14,outcome.replace('Spectrum Disorder','spectrum\ndisorder'),green)
    node(ax,11,76,20,11,'PBO',blue,True)
    node(ax,11,45,20,11,B,orange,True)
    ax.text(1,28,'B   Expanded sources   /   Disease terms reached through a shared gene',weight='bold')
    rows=[r for r in read(T/'audit5_influence.csv') if not r['omit_pmid']]
    for i,r in enumerate(rows):
        x=1+i*25
        ax.text(x,18,'Remove '+r['omit_gene'] if i else 'All genes',fontsize=10.6)
        n=int(r['n_remaining'])
        ax.barh(11,20,left=x,height=5,color='#E4EBEF')
        ax.barh(11,20*n/9,left=x,height=5,color=green)
        ax.text(x+21,11,str(n),va='center',weight='bold')
    ax.text(1,1.6,'Lines denote database links. Counts refer to annotated terms. PBO = piperonyl butoxide.',fontsize=10,color=gray)
    export(fig,'mental')
def bridge():
    fig,ax=sheet('PBO + pyrethrins in metabolism and neural assays',5.1)
    r=next(x for x in read(T/'audit5_stable.csv') if x['gene']=='CYP3A4')
    assert 'ChEMBL:5066653' in r['left'] and 'CTD' in r['right']
    assert any(p['accession']==r['uniprot'] and p['reactome_id']=='R-HSA-211945' for p in read(T/'joint_pathways.csv'))
    ax.text(1,95,'A   Metabolism   /   Identifiers retained after removing EPA and PubChem',weight='bold')
    for y,c,s in [(81,blue,'PBO  ·  ChEMBL activity 5066653'),(65,orange,'Pyrethrins  ·  CTD D011722')]:
        ax.plot([35,40],[y,73],color=c,lw=1.6)
        node(ax,18,y,34,12,s,c,False,10.4)
    ax.plot([63,69],[73,73],color=green,lw=1.6)
    node(ax,51.5,73,23,22,'CYP3A4\nEntrez '+r['entrez']+'\nUniProt '+r['uniprot'],navy,True)
    node(ax,84,73,30,18,'Reactome  R-HSA-211945\nPhase I metabolism',green,False,10.3)
    ax.text(1,51,'B   AOP 442   /   Developmental pathway and available assay context',weight='bold')
    events=read(T/'audit5_events.csv')
    ids=[x['event'] for x in events if x['chemical']==A]
    assert ids==['1353','1977','1983','2005','757','758','402']
    for j,(x,w,lab) in enumerate([(12,22,'Sodium channels\n1353 → 1977'),(37,21,'Action potentials\n1983'),(64,25,'Signaling and tissue\n2005 → 757 → 758'),(90,18,'Cognition\n402')]):
        if j:ax.annotate('',xy=(x-w/2,36),xytext=(prev,36),arrowprops=dict(arrowstyle='->',color=gray))
        node(ax,x,36,w,15,lab,blue if j==1 else gray,j==1,10)
        prev=x+w/2
    obs=[x for x in events if int(x['records'])]
    assert len(obs)==1 and obs[0]['event']=='1983' and obs[0]['species']=='Rattus norvegicus'
    ax.plot([37,37],[20,28],ls='--',color=blue)
    raw = [r for r in read(D/'pubchem_aop442_neuro_assays.csv')
           if r['chemical_name'] == A and r['aop442_event_id'] == '1983']
    controls = [r for r in raw if r['activity_outcome']=='Active' and 'LDH' in r['assay_name']]
    if len(raw)!=int(obs[0]['records']) or [r['aid'] for r in controls]!=['2284068']:
        raise ValueError("Check PBO event 1983 and its active LDH control")
    ax.text(1,14,f"PBO alone    {obs[0]['active']} of {len(raw)} rat readouts active, including one LDH cytotoxicity control.",fontsize=10.8,weight='bold')
    ax.text(1,4,'Pyrethrins had no records here. Arrows show the curated sequence. The dashed link is indirect.',fontsize=10,color=gray)
    export(fig,'bridge')
if __name__=='__main__':
    compare()
    mental()
    bridge()
