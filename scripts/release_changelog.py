#!/usr/bin/env python3
"""Write CHANGELOG.md for a release from the `## Changelog` sections of the pull requests it contains.

The release workflow (.github/workflows/release.yml) runs it; nobody else edits CHANGELOG.md (CONTRIBUTING.md).

    python3 scripts/release_changelog.py --branch main --repo OWNER/NAME --notes-out notes.md

The release version is the one in pyproject.toml; plugins/reader/manifest.json must match it. The previous release is the newest `vX.Y.Z` tag reachable from the
branch. A pull request belongs to this release when its base is the branch and its merge commit is reachable from the
branch but not from the previous tag. Each one's `## Changelog` section, if present and not empty, becomes an entry;
entries run newest merge first. Entries still under a hand-written `## Unreleased` heading move into the release, below
the pull request entries, and that heading goes away.

Without --write it prints the new release section and changes nothing.
"""
import argparse
import datetime
import json
import re
import subprocess
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLUGIN_MANIFEST = 'plugins/reader/manifest.json'
TAG_PATTERN = 'v[0-9]*.[0-9]*.[0-9]*'
VERSION = re.compile(r'\d+\.\d+\.\d+')
HEADING = re.compile(r'^##[ \t]+changelog[ \t#]*$', re.IGNORECASE)
SECTION_END = re.compile(r'^#{1,2}[ \t]')
FENCE = re.compile(r'^[ \t]{0,3}(```|~~~)')
COMMENT = re.compile(r'<!--.*?-->', re.DOTALL)
HEADER = """# Changelog

The release workflow writes this file from the `## Changelog` section of each merged pull request. Don't edit it by hand: [CONTRIBUTING.md](CONTRIBUTING.md#changelog) explains how to add an entry.
"""
NO_ENTRIES = '- No user-facing changes.'


def changelog_section(body):
    """Return the text under a pull request body's `## Changelog` heading, or None when it is absent or empty."""
    lines = COMMENT.sub('', (body or '').replace('\r\n', '\n')).split('\n')
    start = next((i + 1 for i, line in enumerate(lines) if HEADING.match(line.strip())), None)
    if start is None:
        return None
    section, fenced = [], False
    for line in lines[start:]:
        if FENCE.match(line):
            fenced = not fenced
        elif not fenced and SECTION_END.match(line):
            break
        section.append(line)
    return '\n'.join(section).strip() or None


def split_changelog(text):
    """Split CHANGELOG.md into (unreleased entries, older release sections), dropping the preamble."""
    match = re.search(r'^## ', text, re.MULTILINE)
    if not match:
        return '', ''
    rest = text[match.start():]
    if not re.match(r'## [ \t]*unreleased[ \t]*\n', rest, re.IGNORECASE):
        return '', rest
    following = re.search(r'^## ', rest[3:], re.MULTILINE)
    end = following.start() + 3 if following else len(rest)
    return rest[:end].split('\n', 1)[1].strip(), rest[end:]


def release_section(version, date, entries, unreleased):
    """Return the release's heading and entries: pull requests newest first, then any hand-written Unreleased."""
    body = '\n\n'.join([*entries, unreleased] if unreleased else entries) or NO_ENTRIES
    return f'## {version} - {date}\n\n{body}\n'


def render(text, version, date, entries):
    """Return the new CHANGELOG.md text and the new release section."""
    unreleased, older = split_changelog(text)
    section = release_section(version, date, entries, unreleased)
    return '\n'.join(part for part in (HEADER, section, older.strip() + '\n' if older.strip() else '') if part), section


def run(*args):
    result = subprocess.run(args, cwd=ROOT, capture_output=True, text=True)
    if result.returncode:
        raise SystemExit(f'{" ".join(args[:3])} failed: {result.stderr.strip()}')
    return result.stdout


def is_ancestor(commit, ref):
    return subprocess.run(['git', 'merge-base', '--is-ancestor', commit, ref], cwd=ROOT, capture_output=True).returncode == 0


def previous_tag(ref):
    result = subprocess.run(['git', 'describe', '--tags', '--abbrev=0', '--match', TAG_PATTERN, ref], cwd=ROOT,
                            capture_output=True, text=True)
    return result.stdout.strip() or None


def merged_pull_requests(repo, branch, since, gh=run):
    """List pull requests merged into branch on or after the day before `since` (a date), as gh reports them."""
    search = f'merged:>={(since - datetime.timedelta(days=1)).isoformat()}' if since else ''
    output = gh('gh', 'pr', 'list', '--repo', repo, '--base', branch, '--state', 'merged', '--limit', '1000',
                '--search', search, '--json', 'number,title,body,mergedAt,mergeCommit,url')
    return json.loads(output)


def release_entries(pulls, ref, tag, contains=is_ancestor):
    """Return the Changelog sections of the pulls merged after tag and reachable from ref, newest merge first."""
    included = [pull for pull in pulls if (pull.get('mergeCommit') or {}).get('oid')
                and contains(pull['mergeCommit']['oid'], ref)
                and not (tag and contains(pull['mergeCommit']['oid'], tag))]
    included.sort(key=lambda pull: pull['mergedAt'], reverse=True)
    return [section for pull in included if (section := changelog_section(pull.get('body')))], included


def project_version():
    version = tomllib.loads((ROOT / 'pyproject.toml').read_text())['project']['version']
    if not VERSION.fullmatch(version):
        raise SystemExit(f'pyproject.toml version {version!r} is not X.Y.Z')
    manifest = ROOT / PLUGIN_MANIFEST
    if manifest.exists() and (plugin := json.loads(manifest.read_text()).get('version')) != version:
        raise SystemExit(f'{PLUGIN_MANIFEST} version {plugin!r} differs from pyproject.toml {version!r}; the plugin '
                         'ships with Reader at the same version')
    return version


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    parser.add_argument('--branch', required=True, help='release branch; its checked-out HEAD is released')
    parser.add_argument('--repo', required=True, help='GitHub OWNER/NAME to read pull requests from')
    parser.add_argument('--date', default=datetime.date.today().isoformat(), help='release date (default: today)')
    parser.add_argument('--notes-out', type=Path, help='also write the release notes to this file')
    parser.add_argument('--write', action='store_true', help='rewrite CHANGELOG.md (default: print only)')
    args = parser.parse_args(argv)
    version = project_version()
    if previous_tag('HEAD') == f'v{version}' or run('git', 'tag', '--list', f'v{version}').strip():
        raise SystemExit(f'v{version} is already tagged; bump the version in pyproject.toml and uv.lock first')
    tag = previous_tag('HEAD')
    since = datetime.date.fromisoformat(run('git', 'log', '-1', '--format=%cs', tag).strip()) if tag else None
    entries, included = release_entries(merged_pull_requests(args.repo, args.branch, since), 'HEAD', tag)
    path = ROOT / 'CHANGELOG.md'
    text, section = render(path.read_text() if path.exists() else '', version, args.date, entries)
    print(f'v{version}: {len(included)} pull requests since {tag or "the first commit"}, {len(entries)} with a '
          f'Changelog section', file=sys.stderr)
    if args.notes_out:
        args.notes_out.write_text(section.split('\n', 2)[2])
    if args.write:
        path.write_text(text)
    else:
        print(section, end='')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
