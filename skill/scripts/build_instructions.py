"""Build explicit common + course instruction bundles without API calls."""
import argparse
import hashlib
import json
from pathlib import Path

COMMON_DOCS = (
    'overview.md', 'scientific-evidence.md', 'report-format.md',
    'scientific-writing.md', 'visualization.md',
    'upstream-adaptation.md', 'reproduction.md',
    'source-adaptation.md',
)
PROFILES = {
    'data-mining': ('references/study', (
        'overview.md', 'integration-workflow.md',
        'current-study.md', 'figure-replay.md',
        'editorial.md')),
}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build_bundle(course, *, include_fentanyl=False, skills_root=None):
    if course not in PROFILES:
        raise ValueError(f'Unknown course: {course}')
    if include_fentanyl and course != 'data-mining':
        raise ValueError('The fentanyl project contract is data-mining only')
    root = (Path(skills_root) if skills_root else Path(__file__).resolve().parents[1]).resolve()
    profile_name, course_docs = PROFILES[course]
    document_paths = [root / 'references/common' / name for name in COMMON_DOCS]
    document_paths += [(root / profile_name / name).resolve() for name in course_docs]
    document_paths.append(root / 'assets/page-layout.md')
    if include_fentanyl:
        document_paths.append(root / profile_name / 'fentanyl-project.md')
    instructions, hashes = [], {}
    for path in document_paths:
        if not path.resolve().is_relative_to(root) or not path.is_file():
            raise ValueError(f'Missing or invalid instruction file: {path}')
        relative = path.relative_to(root).as_posix()
        hashes[relative] = digest(path)
        instructions.append(f'FILE: {relative}\n{path.read_text(encoding="utf-8")}')
    for folder in (root / 'references/common', root / profile_name):
        for path in sorted(folder.rglob('*')):
            relative = path.relative_to(folder)
            if path.is_file() and not any(part.startswith('.') or part == '__pycache__'
                                          for part in relative.parts):
                if path.suffix in {'.py', '.txt'}:
                    if not path.resolve().is_relative_to(root):
                        raise ValueError(f'Invalid resource: {path}')
                    hashes[path.relative_to(root).as_posix()] = digest(path)
    return {'schema_version': 1, 'course': course,
            'instructions': '\n\n'.join(instructions), 'hashes': hashes,
            'instruction_files': [p.relative_to(root).as_posix() for p in document_paths]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--course', required=True, choices=PROFILES)
    parser.add_argument('--include-fentanyl', action='store_true')
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    try:
        result = build_bundle(args.course, include_fentanyl=args.include_fentanyl)
    except ValueError as error:
        parser.error(str(error))
    payload = json.dumps(result, ensure_ascii=False, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open('x', encoding='utf-8') as output:
            output.write(payload)
        print(args.output.resolve())
    else:
        print(payload)


if __name__ == '__main__':
    main()
