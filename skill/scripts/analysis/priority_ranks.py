"""Full rank versus fixed-cohort source removal. Use saved counts and ranks."""
import csv
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

ROOT = Path(__file__).resolve().parents[3] / 'experiment'
PAIRS = [('Piperonyl butoxide','Prallethrin'), ('Permethrin','Prallethrin'),
         ('Piperonyl butoxide','Pyrethrins')]
SCENARIOS = ['all','without_PubChem','without_EPA','without_EPA_PubChem']


def draw():
    with (ROOT/'tables/recheck_node_sensitivity.csv').open(encoding='utf-8-sig',newline='') as f:
        data = {(r['scenario'],(r['a'],r['b'])):r for r in csv.DictReader(f)}
    navy, teal, blue = '#15334E', '#147871', '#37578A'
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':11,'text.color':navy})
    fig = plt.figure(figsize=(10,5.7))
    fig.suptitle('Candidate ranks depend on the screening sources',fontsize=17,weight='bold',y=.977)
    fig.text(.04,.862,'A    All sources',fontsize=13,weight='bold')
    fig.text(.269,.862,'Shared genes',color=teal,weight='bold')
    fig.text(.475,.862,'Psychiatric MeSH IDs via shared genes',color=blue,weight='bold')
    ax = fig.add_axes([.30,.56,.68,.27])
    ax.axis('off')
    ax.set(xlim=(0,80),ylim=(2.55,-.55))
    labels = [a.replace('Piperonyl butoxide','PBO')+' + '+b.lower() for a,b in PAIRS]
    for i,pair in enumerate(PAIRS):
        r=data['all',pair]
        g,d=int(r['shared_genes']),int(r['mental_nodes'])
        ax.text(-1.7,i,labels[i],ha='right',va='center',fontsize=11.5)
        for left,n,col in [(0,g,teal),(g,d,blue)]:
            ax.barh(i,n,left=left,height=.68,color=col)
            ax.text(left+n/2,i,str(n),color='white',weight='bold',va='center',ha='center')
        ax.text(g+d+1.2,i,f"{g+d}  ({r['combined_rank_available']})",weight='bold',va='center')
    fig.text(.04,.475,'B    Same 12 pairs under each source condition',fontsize=13,weight='bold')
    ax = fig.add_axes([.30,.112,.68,.28])
    ax.axis('off')
    ax.set(xlim=(0,4),ylim=(3,0))
    for j,(scenario,label) in enumerate(zip(SCENARIOS,['All sources','Omit PubChem','Omit EPA','Omit both'])):
        ax.text(j+.5,-.145,label,ha='center',weight='bold')
        for i,pair in enumerate(PAIRS):
            r=data[scenario,pair]
            rank=int(r['combined_rank_fixed12'].split('/')[0])
            if j==0:
                ax.text(-.08,i+.5,labels[i],ha='right',va='center',fontsize=11.5)
            ax.add_patch(Rectangle((j,i),1,1,fc=navy if rank==1 else '#E6EFF3',ec='white',lw=3))
            ax.text(j+.5,i+.5,f"{r['combined_nodes']}  ({rank}/12)",weight='bold' if rank==1 else 'normal',
                    va='center',ha='center',color='white' if rank==1 else navy,fontsize=12)
    fig.text(.04,.044,'Cells show node count (rank). Dark cells mark first place. Ties share rank. PBO = piperonyl butoxide.',fontsize=10.2)
    fig.savefig(ROOT/'figures/priority_ranks.png',dpi=300)
    plt.close(fig)


if __name__ == '__main__':
    draw()
