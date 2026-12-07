#!/usr/bin/env python3
"""Write CHANGELOG.md for a release from the `## Changelog` sections of the pull requests it contains.

The release workflow (.github/workflows/release.yml) runs it; nobody else edits CHANGELOG.md (CONTRIBUTING.md).

    python3 scripts/release_changelog.py --branch main --repo OWNER/NAME --notes-out notes.md

The release version is the one in pyproject.toml; plugins/reader/manifest.json must match it. The previous release is the newest `vX.Y.Z` tag reachable from the
branch. A pull request belongs to this release when its base is the branch and its merge commit is reachable from the
branch but not from the previous tag. Each one's `## Changelog` section, if present and not empty, becomes an entry;
entries run newest merge first. Entries still under a hand-written `## Unreleased` heading move into the release, below
the pull request entries, and that heading goes away.

Without --write it prints the new release section and changes nothing. --report writes a Markdown preview that lists
the pull requests and flags any whose description was edited after it merged. --notes-for X.Y.Z prints a released
section's entries, for recreating a GitHub release.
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
VERSION = re.compile(r'\d+\.\d+\.\d+')
RELEASE_TAG = re.compile(r'v(\d+)\.(\d+)\.(\d+)')
HEADING = re.compile(r'^ {0,3}##[ \t]+changelog[ \t#]*$', re.IGNORECASE)
SECTION_END = re.compile(r'^ {0,3}#{1,2}(?:[ \t]|$)')
FENCE = re.compile(r'^ {0,3}(`{3,}|~{3,})')
UNRELEASED = re.compile(r'## [ \t]*\[?unreleased\]?[ \t]*\n', re.IGNORECASE)
PAGE_LIMIT = 1000
COMMENT = re.compile(r'<!--.*?-->', re.DOTALL)
HEADER = """# Changelog

The release workflow writes this file from the `## Changelog` section of each merged pull request. Don't edit it by hand: [CONTRIBUTING.md](CONTRIBUTING.md#changelog) explains how to add an entry.
"""
NO_ENTRIES = '- No user-facing changes.'


def changelog_section(body):
    """Return the text under a pull request body's `## Changelog` heading, or None when it is absent or empty."""
    lines = COMMENT.sub('', (body or '').replace('\r\n', '\n')).split('\n')
    fences = fence_states(lines)
    start = next((i + 1 for i, line in enumerate(lines) if not fences[i] and HEADING.match(line.rstrip())), None)
    if start is None:
        return None
    end = next((i for i in range(start, len(lines)) if not fences[i] and SECTION_END.match(lines[i])), len(lines))
    if fences[-1]:
        # A fence left open would hide every later heading; end the section at the next one regardless.
        end = next((i for i in range(start, end) if SECTION_END.match(lines[i])), end)
    return '\n'.join(lines[start:end]).strip() or None


def fence_states(lines):
    """Return, per line, whether it is inside a fenced code block (fence lines themselves count as inside).

    The last element is True when the text ends with a fence still open."""
    states, opener = [], None
    for line in lines:
        match = FENCE.match(line)
        if opener is None and match:
            opener = match.group(1)
            states.append(True)
        elif opener is not None:
            states.append(True)
            if match and match.group(1)[0] == opener[0] and len(match.group(1)) >= len(opener) \
                    and not line.strip()[len(match.group(1)):].strip():
                opener = None
        else:
            states.append(False)
    return [*states, opener is not None]


def split_changelog(text):
    """Split CHANGELOG.md into (unreleased entries, older release sections), dropping the preamble."""
    match = re.search(r'^## ', text, re.MULTILINE)
    if not match:
        return '', ''
    rest = text[match.start():]
    if not UNRELEASED.match(rest):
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
    unreleased, older = split_changelog(text.replace('\r\n', '\n'))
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
    """Return the highest vX.Y.Z tag reachable from ref; pre-release and other tags never count."""
    tags = [tag for tag in run('git', 'tag', '--merged', ref).split() if RELEASE_TAG.fullmatch(tag)]
    return max(tags, key=lambda tag: tuple(map(int, RELEASE_TAG.fullmatch(tag).groups())), default=None)


def merged_pull_requests(repo, branch, since, gh=run):
    """List pull requests merged into branch on or after the day before `since` (a date), as gh reports them."""
    search = f'merged:>={(since - datetime.timedelta(days=1)).isoformat()}' if since else ''
    pulls = json.loads(gh('gh', 'pr', 'list', '--repo', repo, '--base', branch, '--state', 'merged',
                          '--limit', str(PAGE_LIMIT), '--search', search,
                          '--json', 'number,title,body,mergedAt,mergeCommit,url'))
    if len(pulls) >= PAGE_LIMIT:
        raise SystemExit(f'GitHub returned {len(pulls)} pull requests, its search limit of {PAGE_LIMIT}; some may be '
                         'missing, so no changelog was written')
    return pulls


def edited_after_merge(repo, pulls, gh=run):
    """Return the numbers of the pulls whose description was edited after they merged."""
    if not pulls:
        return set()
    owner, name = repo.split('/', 1)
    fields = ' '.join(f'pr{pull["number"]}: pullRequest(number: {int(pull["number"])}) {{ lastEditedAt }}'
                      for pull in pulls)
    query = f'query($owner: String!, $name: String!) {{ repository(owner: $owner, name: $name) {{ {fields} }} }}'
    found = json.loads(gh('gh', 'api', 'graphql', '-f', f'query={query}', '-F', f'owner={owner}', '-F', f'name={name}'))
    repository = found['data']['repository']
    return {pull['number'] for pull in pulls
            if (repository.get(f'pr{pull["number"]}') or {}).get('lastEditedAt')
            and repository[f'pr{pull["number"]}']['lastEditedAt'] > pull['mergedAt']}


def report(version, tag, included, edited, section):
    """Return the Markdown preview: one row per pull request in the release, then the new section."""
    rows = [f'| [#{pull["number"]}]({pull["url"]}) {pull["title"].replace("|", chr(92) + "|")} | '
            f'{pull["mergedAt"][:10]} | {"yes" if changelog_section(pull.get("body")) else "no"} | '
            f'{"**yes**" if pull["number"] in edited else "no"} |' for pull in included]
    table = ['| Pull request | Merged | Changelog section | Description edited after merge |',
             '| --- | --- | --- | --- |', *rows] if rows else ['No pull requests were merged.']
    return '\n'.join([f'# Release preview: v{version}', '',
                      f'Pull requests merged since {tag or "the first commit"}, newest first. Check every entry, and '
                      'above all any description edited after its merge, before you publish.', '',
                      *table, '', section])


def released_notes(text, version):
    """Return the entries of an existing `## version` section of CHANGELOG.md."""
    match = re.search(rf'^## {re.escape(version)} - [^\n]*\n(.*?)(?=^## |\Z)', text, re.MULTILINE | re.DOTALL)
    if not match:
        raise SystemExit(f'CHANGELOG.md has no {version} section')
    return match.group(1).strip() + '\n'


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
    parser.add_argument('--branch', help='release branch; its checked-out HEAD is released')
    parser.add_argument('--repo', help='GitHub OWNER/NAME to read pull requests from')
    parser.add_argument('--date', default=datetime.date.today().isoformat(), help='release date (default: today)')
    parser.add_argument('--notes-out', type=Path, help='also write the release notes to this file')
    parser.add_argument('--report', type=Path, help='also write a Markdown preview of the release to this file')
    parser.add_argument('--write', action='store_true', help='rewrite CHANGELOG.md (default: print only)')
    parser.add_argument('--notes-for', metavar='X.Y.Z', help='print the entries of a released version and exit')
    args = parser.parse_args(argv)
    path = ROOT / 'CHANGELOG.md'
    if args.notes_for:
        print(released_notes(path.read_text(), args.notes_for), end='')
        return 0
    if not (args.branch and args.repo):
        parser.error('--branch and --repo are required unless --notes-for is given')
    version = project_version()
    if run('git', 'tag', '--list', f'v{version}').strip():
        raise SystemExit(f'v{version} is already tagged; bump the version in pyproject.toml and uv.lock first')
    tag = previous_tag('HEAD')
    since = datetime.date.fromisoformat(run('git', 'log', '-1', '--format=%cs', tag).strip()) if tag else None
    entries, included = release_entries(merged_pull_requests(args.repo, args.branch, since), 'HEAD', tag)
    text, section = render(path.read_text() if path.exists() else '', version, args.date, entries)
    print(f'v{version}: {len(included)} pull requests since {tag or "the first commit"}, {len(entries)} with a '
          f'Changelog section', file=sys.stderr)
    if args.report:
        args.report.write_text(report(version, tag, included, edited_after_merge(args.repo, included), section))
    if args.notes_out:
        args.notes_out.write_text(section.split('\n', 2)[2])
    if args.write:
        path.write_text(text)
    else:
        print(section, end='')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
