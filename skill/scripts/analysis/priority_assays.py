"""Offline exact-AID sensitivity and pathway contrasts for the full-screen leader."""
import csv
from collections import defaultdict
from pathlib import Path
import re
from scipy.stats import hypergeom
from net5_analyze import LIBRARIES, parse_gmt, read_kegg_ids, pathway_id, benjamini_hochberg

EXP = Path(__file__).resolve().parents[3] / 'experiment'
D = EXP.parent / 'data'
T = EXP / 'tables'
LEAD = ('Piperonyl butoxide', 'Prallethrin')


def read(path):
    with path.open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def save(key, rows):
    with (T / ('priority_' + key + '.csv')).open('w', encoding='utf8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


def strict_assays():
    refs = read(T / 'recheck_node_sensitivity.csv')
    pairs = {(r['a'], r['b']): r for r in refs if r['scenario'] == 'all'}
    inv = {r['chemical_name']: r for r in read(D / 'chemical_inventory.csv')}
    raw = read(D / 'pubextra_active_targets.csv')
    targets = defaultdict(set)
    for r in raw:
        targets[r['aid']].add((r['gene_id'], r['target_organism']))
    keys = defaultdict(dict)
    kept = defaultdict(set)
    for r in raw:
        c, g, aid, title = (r[k] for k in ('chemical_name', 'gene_id', 'aid', 'assay_name'))
        if r['target_organism'] != 'Homo sapiens':
            continue
        if (r['cas'], r['pubchem_cid']) != (inv[c]['cas'], inv[c]['pubchem_cid']):
            raise ValueError((c, 'inventory ID mismatch'))
        reason = ''
        if 'DT40' in title.upper():
            reason = 'DT40 cell context'
        elif len(set(re.findall(r'CYP\d+[A-Z]\d+', title.upper()))) > 1:
            reason = 'conflicting CYP title'
        elif len(targets[aid]) > 1:
            reason = 'multiple target IDs in extract'
        keys[c][g, aid] = (r, reason)
        if not reason:
            kept[c].add((g, aid))
    mesh = defaultdict(set)
    for r in read(T / 'expanded_paths.csv'):
        if r['common_gene'] == 'True':
            mesh[r['chemical_a'], r['chemical_b'], r['gene_id']].add(r['disease_id'])
    detail, summary = [], []
    for (a,b), base in pairs.items():
        allowed = set(base['gene_ids'].split('|')) - {''}
        common = sorted(k for k in keys[a].keys() & keys[b].keys() if k[0] in allowed)
        for g, aid in common:
            r, reason = keys[a][g,aid]
            other, other_reason = keys[b][g,aid]
            if r['assay_name'] != other['assay_name'] or reason != other_reason:
                raise ValueError((a,b,aid))
            detail.append(dict(a=a,b=b,cid_a=r['pubchem_cid'],cid_b=other['pubchem_cid'],
                               gene_id=g,symbol=r['gene_symbol'],aid=aid,organism=r['target_organism'],
                               endpoint=r['assay_name'],exclude=reason,url=r['source_url']))
        eligible = bool(kept[a] and kept[b] and base['evaluable']=='1')
        retained = set(common) & kept[a] & kept[b]
        genes = {g for g,aid in retained}
        terms = {d for g in genes for d in mesh[a,b,g]}
        summary.append(dict(a=a,b=b,evaluable=int(eligible),full_nodes=base['combined_nodes'],
                            matched_aids=len({aid for g,aid in common}) if keys[a] and keys[b] else '',
                            retained_aids=len({aid for g,aid in retained}) if eligible else '',
                            genes=len(genes) if eligible else '',mental=len(terms) if eligible else '',
                            nodes=len(genes)+len(terms) if eligible else '',gene_ids='|'.join(sorted(genes))))
    pool = [r for r in summary if r['evaluable']]
    for r in summary:
        for k in ('full_nodes','nodes'):
            r[k+'_rank'] = (f"{1+sum(int(x[k])>int(r[k]) for x in pool)}/{len(pool)}"
                            if r['evaluable'] else '')
    save('matched_assays',detail)
    save('assay_sensitivity',summary)
    return pairs[LEAD], next(r for r in pool if (r['a'],r['b'])==LEAD)


def pathways(full, strict):
    directory = D / 'net5'
    symbols = {r['entrez_gene_id']:r['gene_symbol'].upper() for r in read(directory/'net5_gene_sets.csv')
               if r['gene_set']=='project_mapped_background'}
    union = {r['gene_id'] for r in read(T/'expanded_edges.csv')
             if r['tier']=='screen' and r['chemical'] in LEAD}
    ids = read_kegg_ids(directory / 'kegg_hsa_pathway_list.tsv')
    result = []
    for library, filename in LIBRARIES.items():
        terms = parse_gmt(directory / filename)
        for bg, universe in [('pair',union), ('project',set(symbols))]:
            background = {symbols[g] for g in universe}
            for label, hit in [('full',full),('strict',strict)]:
                genes = {symbols[g] for g in hit['gene_ids'].split('|')}
                if not genes <= background:
                    raise ValueError('Background mismatch')
                family = []
                for name, members in sorted(terms.items()):
                    available = background & members
                    if not available:
                        continue
                    overlap = genes & available
                    p = hypergeom.sf(len(overlap)-1,len(background),len(available),len(genes))
                    family.append(dict(library=library,background=bg,screen=label,n=len(background),
                                       selected=len(genes),pathway_id=pathway_id(library,name,ids),
                                       term=name,pathway_size=len(available),hits=len(overlap),
                                       genes='|'.join(sorted(overlap)),p=float(p)))
                for row,q in zip(family,benjamini_hochberg([r['p'] for r in family]),strict=True):
                    row.update(tests=len(family),q=float(q))
                result.extend(family)
    save('pathways',result)
    save('pathway_summary',[r for r in result if r['pathway_id'] in {'hsa00980','R-HSA-211981'}])


if __name__ == '__main__':
    pathways(*strict_assays())
