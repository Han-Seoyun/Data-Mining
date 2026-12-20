"""Traceable displays and ranking checks for the current course project."""
import csv
import hashlib
import io
import json
from pathlib import Path
import week14_tables
from priority import FIGURES

ROOT=Path(__file__).resolve().parents[2]
EXP=ROOT/'experiment'
SCRIPTS='skill/scripts/'
TABLES={
    'identifier_trail':'audit5_stable','tissue_denominators':'h5_geo_set_summary',
    'slope_modifiers':'h5_nhanes_modifiers','joins':'join_audit','shared':'joint_links',
    'candidates':'candidate_assessment','markers':'joint_markers','node_sensitivity':'week14_nodes',
}
FIGS={
    **{name:info[3] for name,info in FIGURES.items()},
    'candidate_comparison':'candidate_assessment audit_pair_diseases',
    'mental_sensitivity':'audit_mental_unique_links audit_pair_diseases candidate_assessment',
    'human_variability':'human_observations literature_evidence',
    'mental_overview':'expanded_paths','joint_markers':'joint_markers',
    'network48':'network48','mental_network':'network48_diseases expanded_paths',
    'human_survey':'survey_estimates',
    'database_extract_coverage':'data/database_collection_summary.csv',
    'database_connection_map':'join_audit data/chemical_inventory.csv',
    'aop442_key_event_chain':'data/aop442_key_event_chain.csv',
    'human_neurotox_gene_priority':'data/human_neurotox_gene_priority.csv',
    'pubchem_assay_human_context':'data/pubchem_aop442_neuro_assays.csv',
    'pair_shared_gene_annotations':'data/chemical_inventory.csv data/ctd_human_chemical_gene_interactions.csv',
    'week14_network':'week14_edges audit5_assays joint_pathways audit_mental_unique_links data/ctd_human_chemical_gene_interactions.csv',
}
def table_path(name):
    return name if '/' in name else 'experiment/tables/'+name+'.csv'


def additional_tables():
    with (EXP/'tables/week14_nodes.csv').open(encoding='utf-8-sig',newline='') as f:
        rows=list(csv.DictReader(f))
    selected={('Piperonyl butoxide','Pyrethrins'):'PBO + pyrethrins',
              ('Piperonyl butoxide','Prallethrin'):'PBO + prallethrin',
              ('Permethrin','Prallethrin'):'Permethrin + prallethrin'}
    out=[['Ingredients','Sources','Genes','MeSH IDs','Nodes','Rank','Fixed rank']]
    for r in rows:
        label=selected.get((r['a'],r['b']))
        if label:
            out.append([label,'Full' if r['scenario']=='all' else 'Reduced',
                        *(r[k] for k in ('genes','mental_ids','nodes','rank','fixed_rank'))])
    if len(out)!=7:
        raise ValueError('Incomplete node sensitivity analysis')
    return {**week14_tables.report_tables(),'node_sensitivity':out}


def display_rows(charts,tables):
    for key,meta in charts.items():
        paths=[table_path(p) for p in FIGS.get(key,'').split()] or list(meta['tables'])
        if key in FIGURES:
            script='skill/scripts/analysis/'+FIGURES[key][0]+'.py'
        elif key in ('week14_network','network48'):
            script='skill/scripts/analysis/'+key+'.py'
        elif key.startswith(('audit5_','net5_','h5_')):
            script='skill/scripts/analysis/'+('charts5' if key.startswith('audit') else
                    'net5_analyze' if key.startswith('net') else 'h5_analyze')+'.py'
        elif 'source' not in meta:
            script='skill/scripts/report_charts.py'
        else:
            script='skill/scripts/analysis/analyze_data_links.py'
        if 'source' in meta:
            paths.append(meta['source'])
        else:
            paths.append('experiment/tables/figure_selection.csv')
        yield ('FIG',key,'',script,paths)
    for key,rows in tables.items():
        if key in week14_tables.SUPPORT_FILES:
            yield ("TABLE",key,"",SCRIPTS+"week14_tables.py",
                   ["experiment/tables/"+key+".csv",*week14_tables.SUPPORT_FILES[key]])
        elif key in TABLES:
            script='skill/scripts/analysis/week14_nodes.py' if key=='node_sensitivity' else SCRIPTS+'compose.py'
            yield ('TABLE',key,'',script,[table_path(TABLES[key])])
        else:
            # Keep all archived traces addressable even when a printed table shows a subset.
            if key in ("analysis_corrections","db_questions"):
                rows=week14_tables.tables()[key]
            for row in rows[1:]:
                paths=week14_tables.trace_map()[row[-1]].split('; ')
                yield ('TABLE',key,row[-1],SCRIPTS+'week14_tables.py',['experiment/tables/'+key+'.csv',*paths])


def encoded(rows):
    buf=io.StringIO()
    csv.writer(buf,lineterminator='\n').writerows(rows)
    return buf.getvalue().encode('utf8')


def inventory(charts,tables,*,initialize=False):
    outputs={EXP/'tables'/(k+'.csv'):encoded(v) for k,v in {**week14_tables.tables(), **week14_tables.comparison_tables()}.items()}
    traces=[['kind','key','code','generator','evidence_files','sha256_in_file_order','rendered_png_sha256']]
    for kind,key,code,script,paths in display_rows(charts,tables):
        if not (ROOT/script).is_file() or not any(p.startswith('experiment/') for p in paths):
            raise ValueError('Cannot trace '+key)
        hashes=[]
        for p in paths:
            file=ROOT/p
            data=outputs[file] if file in outputs else file.read_bytes()
            hashes.append(hashlib.sha256(data).hexdigest())
        traces.append([kind,key,code,script,'; '.join(paths),'; '.join(hashes),charts[key]['sha256'] if kind=='FIG' else ''])
    outputs[EXP/'display_sources.csv']=encoded(traces)
    for file,data in outputs.items():
        if initialize:
            file.write_bytes(data)
        elif file.read_bytes()!=data:
            raise ValueError('Display provenance changed: '+file.name)
    return traces


def selected_links(folder,sections):
    with (EXP/'display_sources.csv').open(encoding='utf-8-sig',newline='') as f:
        rows=list(csv.DictReader(f))
    counts={'FIG':0,'TABLE':0}
    used=[]
    for item in (item for items in sections for item in items if item[0] in counts):
        kind,key=item[:2]
        counts[kind]+=1
        matches=[row for row in rows if row['kind']==kind and row['key']==key]
        if not matches:
            raise ValueError('Missing source for '+key)
        used.extend(dict(number=counts[kind],**r) for r in matches)
    (folder/'display-links.json').write_text(json.dumps(used,indent=2),encoding='utf8')

