#!/usr/bin/env python3
"""Fail when a pull request or push changes CHANGELOG.md, which only the release workflow writes.

    python3 scripts/changelog_guard.py BASE HEAD

It compares HEAD with its merge base with BASE (`git diff BASE...HEAD`) and exits 1 if CHANGELOG.md differs, so
an edit that a later commit reverts passes. The release workflow's own commit never reaches this check: it pushes with the workflow token, and GitHub starts no workflow for those pushes.
A changelog entry goes in the pull request body instead (CONTRIBUTING.md#changelog).
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PATH = 'CHANGELOG.md'
MESSAGE = (f'{PATH} is written only by the release workflow. Revert your change to it and put the entry under a '
           '"## Changelog" heading in the pull request description instead (CONTRIBUTING.md#changelog).')


def changes_changelog(base, head, repo=ROOT):
    """Return whether head's tree differs from its merge base with base in CHANGELOG.md."""
    result = subprocess.run(['git', '-C', str(repo), 'diff', '--quiet', f'{base}...{head}', '--', PATH],
                            capture_output=True, text=True)
    if result.returncode > 1:
        raise SystemExit(f'git diff {base}...{head} failed: {result.stderr.strip()}')
    return result.returncode == 1


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 2:
        print('usage: changelog_guard.py BASE HEAD', file=sys.stderr)
        return 2
    base, head = args
    if set(base) == {'0'}:
        print(f'No base commit to compare with; {PATH} not checked.')
        return 0
    if not changes_changelog(base, head):
        print(f'{PATH} unchanged.')
        return 0
    print(MESSAGE, file=sys.stderr)
    return 1


if __name__ == '__main__':
    raise SystemExit(main())
