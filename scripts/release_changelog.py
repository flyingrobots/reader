#!/usr/bin/env python3
"""Write CHANGELOG.md for a release from the `## Changelog` sections of the pull requests it contains.

The release workflow (.github/workflows/release.yml) runs it; nobody else edits CHANGELOG.md (CONTRIBUTING.md).

    python3 scripts/release_changelog.py --branch main --repo OWNER/NAME --notes-out notes.md

The release version is the one in pyproject.toml; plugins/reader/manifest.json must match it. The previous release is
the highest `vX.Y.Z` tag reachable from the branch. The release contains the commits on the branch's first-parent
history since that tag. Each one's pull request comes from a GitHub search of pull requests merged into the branch, or,
when the search missed it, from GitHub's commit-to-pull-request lookup; a commit with no pull request is listed in the
report. Each pull request's `## Changelog` section, if present and not empty, becomes an entry; entries run newest
merge first. Entries still under a hand-written `## Unreleased` heading move into the release, below the pull request
entries, and that heading goes away.

Without --write it prints the new release section and changes nothing. --report writes a Markdown preview that lists
the pull requests, flags any whose description was edited after it merged, and gives a digest of the version, the
released commits and the entries.
--write requires --expect-digest with that digest, so what is published is what the preview showed. --notes-for X.Y.Z
prints a released section's entries, for recreating a GitHub release.
"""
import argparse
import datetime
import hashlib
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
# A fence may follow list bullets or blockquote markers, as GitHub renders those as code blocks too.
FENCE = re.compile(r'^[ \t]*(?:(?:[-*+]|\d{1,9}[.)])[ \t]+|>[ \t]?)*(`{3,}|~{3,})')
# A code span opens on an unescaped backtick run, closes on a run of the same length, and never crosses a blank line.
COMMENT_OR_CODE = re.compile(r'(?<![`\\])(`+)(?!`)(?:(?!\n[ \t]*\n).)*?(?<!`)\1(?!`)|<!--.*?-->', re.DOTALL)
UNRELEASED = re.compile(r'## [ \t]*\[?unreleased\]?[ \t]*(?:\n|\Z)', re.IGNORECASE)
PAGE_LIMIT = 1000
HEADER = """# Changelog

The release workflow writes this file from the `## Changelog` section of each merged pull request. Don't edit it by hand: [CONTRIBUTING.md](CONTRIBUTING.md#changelog) explains how to add an entry.
"""
NO_ENTRIES = '- No user-facing changes.'


def changelog_section(body):
    """Return the text under a pull request body's `## Changelog` heading, or None when it is absent or empty."""
    lines = strip_comments((body or '').replace('\r\n', '\n')).split('\n')
    fenced, stray = fence_states(lines)
    span = section_span(lines, fenced, lambda line: HEADING.match(line.rstrip()), SECTION_END.match)
    if span is None:
        return None
    # A fence that never closes is plain text; escape it so it can't open a code block in CHANGELOG.md.
    section = [escape_fence(line) if i in stray else line for i, line in enumerate(lines[span[0]:span[1]], span[0])]
    return trim_blank_lines('\n'.join(section)) or None


def trim_blank_lines(text):
    """Drop blank lines at both ends of text, keeping the first line's indentation."""
    lines = text.split('\n')
    while lines and not lines[0].strip():
        lines.pop(0)
    while lines and not lines[-1].strip():
        lines.pop()
    return '\n'.join(lines)


def escape_fence(line):
    """Return line with a backslash before its fence characters, so they render as text."""
    start = FENCE.match(line).start(1)
    return line[:start] + '\\' + line[start:]


def strip_comments(text):
    """Remove HTML comments outside fenced code blocks and inline code spans."""
    lines = text.split('\n')
    fenced, _ = fence_states(lines)
    out, prose = [], []
    for line, inside in [*zip(lines, fenced), (None, True)]:
        if not inside:
            prose.append(line)
            continue
        if prose:
            out.append(COMMENT_OR_CODE.sub(keep_code, '\n'.join(prose)))
            prose = []
        if line is not None:
            out.append(line)
    return '\n'.join(out)


def keep_code(match):
    return match.group(0) if match.group(1) else ''


def section_span(lines, fenced, is_start, is_end):
    """Return (first, end) line indexes of the text after the first start heading, up to the next end heading."""
    start = next((i + 1 for i, line in enumerate(lines) if not fenced[i] and is_start(line)), None)
    if start is None:
        return None
    return start, next((i for i in range(start, len(lines)) if not fenced[i] and is_end(lines[i])), len(lines))


def fence_states(lines):
    """Return (per-line flags for lines in a fenced code block, indexes of fence lines that never close).

    A fence that never closes is treated as plain text, as GitHub would otherwise hide every later heading in it."""
    stray = set()
    while (unclosed := scan_fences(lines, stray)[1]) is not None:
        stray.add(unclosed)
    return scan_fences(lines, stray)[0], stray


def scan_fences(lines, stray):
    """Return (per-line fenced flags, index of the fence still open at the end or None), skipping stray lines."""
    states, opener, opened_at = [], None, None
    for i, line in enumerate(lines):
        match = None if i in stray else FENCE.match(line)
        # A backtick fence's info string can't contain a backtick: such a line is inline code.
        if match and match.group(1)[0] == '`' and '`' in line[match.end():]:
            match = None
        if opener is None and match:
            opener, opened_at = match.group(1), i
            states.append(True)
        elif opener is not None:
            states.append(True)
            if match and match.group(1)[0] == opener[0] and len(match.group(1)) >= len(opener) \
                    and not line[match.end():].strip():
                opener = None
        else:
            states.append(False)
    return states, opened_at if opener is not None else None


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
    return trim_blank_lines(rest[:end].partition('\n')[2]), rest[end:]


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


def release_commits(tag):
    """Return (sha, subject) for each commit on HEAD's first-parent history since tag, newest first."""
    output = run('git', 'log', '--first-parent', '--format=%H %s', f'{tag}..HEAD' if tag else 'HEAD')
    return [tuple(line.split(' ', 1)) if ' ' in line else (line, '') for line in output.splitlines()]


def pull_for_commit(repo, branch, sha, gh=run):
    """Return the pull request merged into branch as commit sha, in `gh pr list` form, or None."""
    for found in json.loads(gh('gh', 'api', f'repos/{repo}/commits/{sha}/pulls')):
        if found.get('merge_commit_sha') == sha and found.get('merged_at') and found['base']['ref'] == branch:
            return {'number': found['number'], 'title': found['title'], 'body': found.get('body') or '',
                    'mergedAt': found['merged_at'], 'mergeCommit': {'oid': sha}, 'url': found['html_url']}
    return None


def release_pulls(repo, branch, commits, searched, gh=run):
    """Return (pull requests in the release newest merge first, (sha, subject) of commits with none)."""
    by_commit = {pull['mergeCommit']['oid']: pull for pull in searched if (pull.get('mergeCommit') or {}).get('oid')}
    included, direct = [], []
    for sha, subject in commits:
        pull = by_commit.get(sha) or pull_for_commit(repo, branch, sha, gh)
        if pull:
            included.append(pull)
        else:
            direct.append((sha, subject))
    included.sort(key=lambda pull: pull['mergedAt'], reverse=True)
    return included, direct


def digest(version, commits, section):
    """Return a short digest of the version, the released commits and the section's entries (not its date)."""
    material = '\n'.join([version, *(sha for sha, _ in commits), section.split('\n', 2)[2]])
    return hashlib.sha256(material.encode()).hexdigest()[:16]


def edited_after_merge(repo, pulls, gh=run):
    """Return the numbers of the pulls whose description was edited after they merged."""
    if not pulls:
        return set()
    owner, name = repo.split('/', 1)
    fields = ' '.join(f'pr{pull["number"]}: pullRequest(number: {int(pull["number"])}) {{ lastEditedAt }}'
                      for pull in pulls)
    query = f'query($owner: String!, $name: String!) {{ repository(owner: $owner, name: $name) {{ {fields} }} }}'
    found = json.loads(gh('gh', 'api', 'graphql', '-f', f'query={query}', '-f', f'owner={owner}', '-f', f'name={name}'))
    repository = found['data']['repository']
    return {pull['number'] for pull in pulls
            if (repository.get(f'pr{pull["number"]}') or {}).get('lastEditedAt')
            and repository[f'pr{pull["number"]}']['lastEditedAt'] > pull['mergedAt']}


def report(version, tag, included, edited, direct, section, signature):
    """Return the Markdown preview: the pull requests in the release, commits without one, the digest and section."""
    rows = [f'| [#{pull["number"]}]({pull["url"]}) {pull["title"].replace("|", chr(92) + "|")} | '
            f'{pull["mergedAt"][:10]} | {"yes" if changelog_section(pull.get("body")) else "no"} | '
            f'{"**yes**" if pull["number"] in edited else "no"} |' for pull in included]
    table = ['| Pull request | Merged | Changelog section | Description edited after merge |',
             '| --- | --- | --- | --- |', *rows] if rows else ['No pull requests were merged.']
    commits = ['', 'Commits on the branch with no pull request:', '',
               *(f'- `{sha[:7]}` {subject}' for sha, subject in direct)] if direct else []
    return '\n'.join([f'# Release preview: v{version}', '',
                      f'Pull requests merged since {tag or "the first commit"}, newest first. Check every entry, and '
                      'above all any description edited after its merge, before you publish.', '',
                      *table, *commits, '',
                      f'Digest: `{signature}`. Publish with this digest; if the version, the commits or any entry '
                      'change first, the publish run refuses and you preview again.', '', section])


def released_notes(text, version):
    """Return the entries of an existing `## version` section of CHANGELOG.md, ignoring headings in code blocks."""
    lines = text.replace('\r\n', '\n').split('\n')
    fenced, _ = fence_states(lines)
    span = section_span(lines, fenced, lambda line: line.startswith(f'## {version} - '),
                        lambda line: line.startswith('## '))
    if span is None:
        raise SystemExit(f'CHANGELOG.md has no {version} section')
    return trim_blank_lines('\n'.join(lines[span[0]:span[1]])) + '\n'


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
    parser.add_argument('--expect-digest', help='with --write: the digest the preview reported; refuse if it changed')
    parser.add_argument('--notes-for', metavar='X.Y.Z', help='print the entries of a released version and exit')
    args = parser.parse_args(argv)
    path = ROOT / 'CHANGELOG.md'
    if args.notes_for:
        print(released_notes(path.read_text(), args.notes_for), end='')
        return 0
    if not (args.branch and args.repo):
        parser.error('--branch and --repo are required unless --notes-for is given')
    if args.write and not args.expect_digest:
        parser.error('--write needs --expect-digest, the digest a preview (--report) reported')
    version = project_version()
    if run('git', 'tag', '--list', f'v{version}').strip():
        raise SystemExit(f'v{version} is already tagged; bump the version in pyproject.toml and uv.lock first')
    tag = previous_tag('HEAD')
    since = datetime.date.fromisoformat(run('git', 'log', '-1', '--format=%cs', tag).strip()) if tag else None
    commits = release_commits(tag)
    included, direct = release_pulls(args.repo, args.branch, commits, merged_pull_requests(args.repo, args.branch, since))
    entries = [section for pull in included if (section := changelog_section(pull.get('body')))]
    text, section = render(path.read_text() if path.exists() else '', version, args.date, entries)
    signature = digest(version, commits, section)
    print(f'v{version}: {len(included)} pull requests since {tag or "the first commit"}, {len(entries)} with a '
          f'Changelog section', file=sys.stderr)
    if args.report:
        args.report.write_text(report(version, tag, included, edited_after_merge(args.repo, included), direct, section,
                                      signature))
    if args.notes_out:
        args.notes_out.write_text(section.split('\n', 2)[2])
    if args.write and signature != args.expect_digest:
        raise SystemExit(f'The release differs from the preview (digest {signature}, expected '
                         f'{args.expect_digest}): the version, the commits or an entry changed, so preview again')
    if args.write:
        path.write_text(text)
    else:
        print(section, end='')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
