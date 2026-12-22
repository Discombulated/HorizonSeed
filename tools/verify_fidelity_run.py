"""Check the byte bindings and case alignment of a saved fidelity run."""
import argparse
import hashlib
import json
from pathlib import Path
import re


def verify(record_path, selection_path, results_path, prior_path=None):
    def digest(path):
        return hashlib.sha256(path.read_bytes()).hexdigest()

    record = json.loads(record_path.read_bytes())
    selection = json.loads(selection_path.read_bytes())
    results = json.loads(results_path.read_bytes())
    errors = []
    for key, path in [('selection_sha256', selection_path), ('results_sha256', results_path)]:
        if record.get(key) != digest(path):
            errors.append(key)
    if not re.fullmatch(r'[0-9a-f]{40}', record.get('git_head', '')):
        errors.append('git_head')
    expected = {c['index']: c for c in selection['cases']}
    actual = record.get('cases', [])
    indices = [c['index'] for c in actual]
    if len(expected) != len(selection['cases']) or len(indices) != len(set(indices)) or set(indices) != set(expected):
        errors.append('case_indices')
    if [c['index'] for c in results['cases']] != indices:
        errors.append('result_indices')
    for case in actual:
        source = expected.get(case['index'], {})
        for key in ('pdf_sha256', 'reference_sha256'):
            if case.get(key) != source.get(key) or not re.fullmatch(r'[0-9a-f]{64}', case.get(key, '')):
                errors.append(f"case_{case['index']}_{key}")
        if not re.fullmatch(r'[0-9a-f]{64}', case.get('extracted_text_sha256', '')):
            errors.append(f"case_{case['index']}_extracted_text_sha256")
    if prior_path:
        if record.get('prior_results_sha256') != digest(prior_path):
            errors.append('prior_results_sha256')
        prior = json.loads(prior_path.read_bytes())
        if record.get('prior_cases_match') != (prior['cases'] == results['cases']):
            errors.append('prior_cases_match')
        if record.get('prior_totals_match') != (prior['totals'] == results['totals']):
            errors.append('prior_totals_match')
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('record', 'selection', 'results'):
        parser.add_argument(name, type=Path)
    parser.add_argument('--prior', type=Path)
    args = parser.parse_args()
    errors = verify(args.record, args.selection, args.results, args.prior)
    print(json.dumps({'pass': not errors, 'errors': errors}, indent=2))
    raise SystemExit(bool(errors))


if __name__ == '__main__':
    main()
