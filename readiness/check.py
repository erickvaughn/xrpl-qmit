"""Validate QMIT readiness snapshot structure, not cryptographic security.

The checker deliberately cannot infer production readiness from test counts.
It checks the initial schema's evidence references against the checkout.
"""
import argparse
import ast
import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REGISTER = ROOT / 'readiness' / 'criteria.json'
DOMAINS = {
    'AUTH': 'Account authorization',
    'AGIL': 'Cryptographic algorithm migration',
    'OBLG': 'Financial obligation continuity',
    'TXNS': 'Transaction and Batch security',
    'WALT': 'Wallet recovery and signer safety',
    'CONS': 'Validator and consensus authentication',
    'HIST': 'Historical ledger integrity',
    'RETR': 'Classical cryptographic retirement',
}
FIELDS = {'id', 'domain', 'criterion', 'acceptance', 'required_evidence',
          'current_evidence', 'status', 'references', 'limitations'}
INITIAL_LEVELS = {'none', 'model', 'local'}
REQUIRED = {'native', 'rehearsal', 'review'}


def validate(data, root=ROOT):
    errors = []
    if not isinstance(data, dict) or data.get('schema_version') != 1:
        return ['unsupported register schema']
    base = data.get('baseline')
    if not isinstance(base, dict):
        errors.append('missing baseline')
    else:
        if not re.fullmatch(r'[0-9a-f]{40}', str(base.get('commit', ''))):
            errors.append('baseline must pin a full commit')
        if not re.fullmatch(r'https://github\.com/erickvaughn/xrpl-qmit/actions/runs/[0-9]+',
                            str(base.get('ci_run', ''))):
            errors.append('baseline must name a CI run')
        if type(base.get('suite_tests')) is not int or base['suite_tests'] <= 0:
            errors.append('invalid baseline suite count')
        if base.get('python_versions') != ['3.10', '3.11', '3.12', '3.13', '3.14']:
            errors.append('baseline Python matrix changed')
    rows = data.get('criteria')
    if not isinstance(rows, list):
        return errors + ['criteria must be a list']
    seen = set()
    names = {}
    for row in rows:
        if not isinstance(row, dict) or set(row) != FIELDS:
            errors.append('invalid criterion fields')
            continue
        ident = row['id']
        if not isinstance(ident, str) or not re.fullmatch(r'[A-Z]{4}-[0-9]{2}', ident):
            errors.append('invalid criterion ID')
            continue
        if ident in seen:
            errors.append(f'{ident}: duplicate ID')
        seen.add(ident)
        if DOMAINS.get(ident[:4]) != row['domain']:
            errors.append(f'{ident}: unknown or mismatched domain')
        for field in ('criterion', 'acceptance', 'limitations'):
            if not isinstance(row[field], str) or not row[field].strip():
                errors.append(f'{ident}: missing {field}')
        level = row['current_evidence']
        if not isinstance(level, str) or level not in INITIAL_LEVELS:
            errors.append(f'{ident}: unsupported evidence; extend schema before promotion')
            continue
        if not isinstance(row['required_evidence'], str) or row['required_evidence'] not in REQUIRED:
            errors.append(f'{ident}: invalid required evidence')
        expected_status = 'unverified' if level == 'none' else 'partial'
        if row['status'] != expected_status:
            errors.append(f'{ident}: status exceeds evidence')
        refs = row['references']
        if (not isinstance(refs, list) or
                any(not isinstance(ref, str) for ref in refs)):
            errors.append(f'{ident}: invalid references')
            continue
        if len(set(refs)) != len(refs) or bool(refs) != (level != 'none'):
            errors.append(f'{ident}: missing, duplicate or unexpected references')
        for ref in refs:
            match = re.fullmatch(r'(test_[a-z0-9_]+\.py)::(test_[a-z0-9_]+)', ref)
            if not match:
                errors.append(f'{ident}: invalid test reference {ref}')
                continue
            file, test = match.groups()
            if level == 'local' and file != 'test_durable_signer_state.py':
                errors.append(f'{ident}: local evidence must cite the local adapter suite')
            if file not in names:
                try:
                    tree = ast.parse((root / file).read_text(encoding='utf-8'))
                    names[file] = {node.name for node in ast.walk(tree)
                                   if isinstance(node, ast.FunctionDef)}
                except (OSError, SyntaxError):
                    names[file] = set()
            if test not in names[file]:
                errors.append(f'{ident}: missing referenced test {ref}')
    expected = {f'{prefix}-{n:02}' for prefix in DOMAINS for n in range(1, 5)}
    if seen != expected:
        errors.append('initial register must contain four criteria in each of eight domains')
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--register', type=Path, default=REGISTER)
    args = parser.parse_args()
    try:
        data = json.loads(args.register.read_text(encoding='utf-8'))
        errors = validate(data)
    except (OSError, ValueError) as exc:
        parser.exit(1, f'invalid register: {exc}\n')
    if errors:
        parser.exit(1, '\n'.join(errors) + '\n')
    counts = Counter(row['current_evidence'] for row in data['criteria'])
    print(f"Criteria: {len(data['criteria'])}")
    for level in ('model', 'local', 'none'):
        print(f'{level}: {counts[level]}')
    print('No activation decision is inferred. All initial criteria remain open.')


if __name__ == '__main__':
    main()
