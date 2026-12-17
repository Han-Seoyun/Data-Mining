"""Offline analysis, instruction and evidence packaging; no model/API calls."""
import tempfile
import argparse
import csv
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
SKILLS = ROOT / 'skill'

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def contract(name):
    return SKILLS / 'references/contract' / name


def check():
    config = json.loads(contract('project.json').read_text(encoding='utf-8'))
    from pipeline import check_frozen_sources, check_data, check_author_inputs
    from priority import check as check_priority
    from grounding import build_facts
    check_frozen_sources()
    check_data()
    check_priority()
    build_facts()
    sizes = check_author_inputs()
    return {"mode": config["mode"], "analysis_ready": True,
            "analysis_requirements": config["analysis_requirements"],
            "author_input_bytes": sizes, "report_status": "not_evaluated",
            "post_generation_checks": config["post_generation_checks"],
            "note": "Frozen inputs and author packets checked offline. Inspect completion.json for each new run."}

def prepare(run_id):
    if not run_id or any(c not in 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_' for c in run_id):
        raise ValueError('run-id must contain only letters, digits, hyphen and underscore')
    import scratch
    scratch.configure()
    readiness = check()
    run = Path(tempfile.mkdtemp(prefix='mining-inputs-')) / run_id
    if run.exists():
        raise ValueError('Run already exists; choose a new run-id')
    spec = importlib.util.spec_from_file_location('bundle_builder', SKILLS / 'scripts/build_instructions.py')
    builder = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(builder)
    bundle = builder.build_bundle('data-mining', skills_root=SKILLS)
    modules = ['project-harness', 'data-evidence', 'evidence-integration', 'mixture-assessment', 'figure-selection', 'solar-docx-author', 'reproduction-review']
    for module in modules:
        path = SKILLS / 'references' / ('author.md' if module=='solar-docx-author' else 'modules/'+module+'.md')
        relative = path.relative_to(SKILLS).as_posix()
        bundle['instructions'] += '\n\nFILE: ' + relative + '\n' + path.read_text(encoding='utf-8')
        bundle['instruction_files'].append(relative)
        bundle['hashes'][relative] = digest(path)
    for resource in ['references/study/chart-labels.json',
                     'scripts/harness.py']:
        bundle['hashes'][resource] = digest(SKILLS / resource)
    run.mkdir(parents=True)
    subprocess.run([sys.executable, '-B', str(SKILLS / 'scripts/report_charts.py'),
                    str(run / 'charts')], check=True)
    (run / 'instructions.json').write_text(json.dumps(bundle, ensure_ascii=False, indent=2), encoding='utf-8')
    base_files = {}
    files = []
    for folder in ['data', 'experiment', 'skill']:
        files.extend(f for f in (ROOT / folder).rglob('*') if f.is_file() and not any(s.startswith('.') or s == '__pycache__' for s in f.relative_to(ROOT).parts))
    hashes = []
    base_files.update({f.relative_to(ROOT).as_posix(): f for f in files})
    for rel, path in sorted(base_files.items()):
        dest = run / 'inputs' / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, dest)
        hashes.append({'path': 'inputs/' + rel, 'sha256': digest(dest)})
    facts = {}
    for name in ['chemical_identifier_crosswalk', 'case_pair_shared_evidence', 'chemical_target_evidence_edges', 'chemical_gene_disease_bridges', 'candidate_assessment', 'audit_pair_diseases', 'audit_mental_unique_links', 'human_observations', 'literature_evidence', 'survey_estimates', 'brain_context_summary', 'human_pathway_context', 'network48', 'network48_diseases', 'network48_direction', 'expanded_pairs', 'expanded_paths', 'expanded_edges', 'joint_links', 'joint_markers', 'joint_assay', 'joint_pathways']:
        with (run / 'inputs/experiment/tables' / (name + '.csv')).open(encoding='utf-8-sig') as stream:
            facts[name + '_rows'] = sum(1 for _ in csv.DictReader(stream))
    with (run / 'inputs/experiment/tables/figure_selection.csv').open(encoding='utf-8-sig') as stream:
        facts["primary_figures"] = [row["figure"] for row in csv.DictReader(stream) if row["role"] == "primary"]
    facts['report_figures'] = sorted(p.name for p in (run / 'charts').glob('*.png'))
    (run / 'facts.json').write_text(json.dumps(facts, indent=2))
    (run / 'input_manifest.json').write_text(json.dumps(hashes, indent=2))
    (run / 'readiness.json').write_text(json.dumps(readiness, indent=2))
    from compose import packet
    (run / 'solar_packet.txt').write_bytes(packet('complete').encode('utf-8'))
    print(run)
    print('Prepared only. Solar generation, DOCX rendering and final review remain pending.')

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    sub.add_parser('check')
    prepare_parser = sub.add_parser('prepare')
    prepare_parser.add_argument('--run-id', required=True)
    args = parser.parse_args()
    try:
        if args.command == 'check':
            print(json.dumps(check(), ensure_ascii=False, indent=2))
        else:
            prepare(args.run_id)
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        parser.exit(1, str(error) + '\n')

if __name__ == '__main__':
    main()
