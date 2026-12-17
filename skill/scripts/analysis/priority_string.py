"""Reconstruct human STRING networks for the molecular lead from exact identifiers."""
import csv
from hashlib import sha256
from pathlib import Path

import networkx as nx

ROOT = Path(__file__).resolve().parents[3]
RAW = ROOT/'data/priority_string'
T = ROOT/'experiment/tables'
PAIR = ('Piperonyl butoxide', 'Prallethrin')


def read(path):
    with path.open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f, delimiter='\t' if path.suffix == '.tsv' else ','))


def write(name, rows):
    with (T/(name+'.csv')).open('w', encoding='utf8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


def main():
    for folder in (RAW, RAW/'resolved'):
        for source in read(folder/'sources.csv'):
            if sha256((folder/source['file']).read_bytes()).hexdigest() != source['sha256']:
                raise ValueError('Raw STRING checksum mismatch')
    genes = {r['symbol']:r['gene_id'] for r in read(T/'recheck_source_support.csv')
             if (r['a'],r['b']) == PAIR}
    strict, = [set(r['gene_ids'].split('|')) for r in read(T/'priority_assay_sensitivity.csv')
               if (r['a'],r['b']) == PAIR]
    raw = read(RAW/'mapping.tsv')
    match = {r['queryItem']:r for r in raw}
    if (len(genes)!=46 or len(match)!=len(raw) or set(match)-genes.keys() or
            not strict.issubset(set(genes.values()))):
        raise ValueError('Reconcile original Entrez to STRING mapping')
    ids, audit = {}, []
    for symbol, gene in sorted(genes.items()):
        r = match.get(symbol, {})
        protein = r.get('stringId','')
        name = r.get('preferredName','')
        reason = 'unmapped' if not r else 'alias mismatch' if symbol != name else 'exact'
        if reason == 'exact':
            if r['ncbiTaxonId'] != '9606' or protein in ids or not protein.startswith('9606.ENSP'):
                raise ValueError(protein)
            ids[protein] = symbol
        audit.append(dict(gene_id=gene, symbol=symbol, strict_gene=int(gene in strict),
                          string_id=protein, returned_name=name, status=reason))
    write('priority_string_mapping', audit)
    results = []
    for network in ('functional','physical'):
        records = read(RAW/'resolved'/(network+'.tsv'))
        edges = set()
        for r in records:
            edge = frozenset([r['stringId_A'],r['stringId_B']])
            if (r['ncbiTaxonId'] != '9606' or float(r['score'])<.7 or len(edge)!=2 or edge in edges or
                    any(ids.get(r['stringId_'+k])!=r['preferredName_'+k] for k in 'AB')):
                raise ValueError('Review STRING endpoint or threshold')
            edges.add(edge)
        filters = {'combined_700':lambda r: True}
        if network == 'functional':
            filters.update(
                nontext_support=lambda r: any(float(r[c+'score'])>0 for c in 'nfpaed'),
                experimental_support=lambda r: float(r['escore'])>0,
                experimental_700=lambda r: float(r['escore'])>=.7)
        for screen, selected in [('full', set(genes.values())), ('strict', strict)]:
            symbols = {s for s in ids.values() if genes[s] in selected}
            for label, accept in filters.items():
                graph = nx.Graph()
                graph.add_nodes_from(sorted(symbols))
                graph.add_edges_from((r['preferredName_A'],r['preferredName_B']) for r in records
                                     if accept(r) and {r['preferredName_A'],r['preferredName_B']} <= symbols)
                results.append(dict(screen=screen,network=network,channel_filter=label,
                    query_genes=len(selected),mapped=len(symbols),edges=graph.number_of_edges(),
                    isolates=nx.number_of_isolates(graph),components=nx.number_connected_components(graph),
                    largest_component=max(map(len,nx.connected_components(graph)))))
    write('priority_string', results)


if __name__ == '__main__':
    main()
