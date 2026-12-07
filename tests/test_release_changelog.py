"""scripts/release_changelog.py and scripts/changelog_guard.py on synthetic repositories with a fake `gh`."""
import importlib.util
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).parents[1] / 'scripts'
spec = importlib.util.spec_from_file_location('release_changelog', SCRIPTS / 'release_changelog.py')
release = importlib.util.module_from_spec(spec)
spec.loader.exec_module(release)

FAKE_GH = f'''#!{sys.executable}
import json, os, sys
with open(os.environ['FAKE_GH_ARGS'], 'a') as out:
    out.write(json.dumps(sys.argv[1:]) + '\\n')
if sys.argv[1:3] == ['api', 'graphql']:
    sys.stdout.write(open(os.environ['FAKE_GH_GRAPHQL']).read())
elif sys.argv[1] == 'api':
    sha = sys.argv[2].split('/commits/')[1].split('/')[0]
    sys.stdout.write(json.dumps(json.load(open(os.environ['FAKE_GH_COMMITS'])).get(sha, [])))
else:
    sys.stdout.write(open(os.environ['FAKE_GH_PRS']).read())
'''
OLD_CHANGELOG = '''# Changelog

## Unreleased

- A hand-written entry from before the release workflow.

## 0.1.0 - 2026-01-01

- First release.
'''


def git(cwd, *args):
    return subprocess.run(['git', '-C', str(cwd), *args], check=True, capture_output=True, text=True).stdout.strip()


def commit(cwd, name, text, message):
    (Path(cwd) / name).write_text(text)
    git(cwd, 'add', name)
    git(cwd, 'commit', '-q', '-m', message)
    return git(cwd, 'rev-parse', 'HEAD')


def pyproject(version):
    return f'[project]\nname = "fixture"\nversion = "{version}"\n'


@pytest.fixture
def repo(tmp_path, monkeypatch):
    for key, value in {'GIT_AUTHOR_NAME': 'Fixture', 'GIT_AUTHOR_EMAIL': 'fixture@example.invalid',
                       'GIT_COMMITTER_NAME': 'Fixture', 'GIT_COMMITTER_EMAIL': 'fixture@example.invalid'}.items():
        monkeypatch.setenv(key, value)
    repo = tmp_path / 'repo'
    git(tmp_path, 'init', '-q', '-b', 'main', str(repo))
    (repo / 'scripts').mkdir()
    for name in ('release_changelog.py', 'changelog_guard.py'):
        shutil.copy(SCRIPTS / name, repo / 'scripts' / name)
    (repo / 'CHANGELOG.md').write_text(OLD_CHANGELOG)
    git(repo, 'add', 'scripts', 'CHANGELOG.md')
    return repo


def pull(number, oid, merged_at, body):
    return {'number': number, 'title': f'PR {number}', 'url': f'https://example.invalid/pull/{number}',
            'mergedAt': merged_at, 'mergeCommit': {'oid': oid}, 'body': body}


def run_release(repo, tmp_path, pulls, *args, edited=None, by_commit=None):
    bin_dir = tmp_path / 'bin'
    bin_dir.mkdir(exist_ok=True)
    (bin_dir / 'gh').write_text(FAKE_GH)
    (bin_dir / 'gh').chmod(0o755)
    (tmp_path / 'prs.json').write_text(json.dumps(pulls))
    (tmp_path / 'graphql.json').write_text(json.dumps({'data': {'repository': {
        f'pr{number}': {'lastEditedAt': at} for number, at in (edited or {}).items()}}}))
    env = {**os.environ, 'PATH': f'{bin_dir}{os.pathsep}{os.environ["PATH"]}',
           'FAKE_GH_PRS': str(tmp_path / 'prs.json'), 'FAKE_GH_ARGS': str(tmp_path / 'gh-args.jsonl'),
           'FAKE_GH_GRAPHQL': str(tmp_path / 'graphql.json'), 'FAKE_GH_COMMITS': str(tmp_path / 'commits.json')}
    (tmp_path / 'commits.json').write_text(json.dumps(by_commit or {}))
    return subprocess.run([sys.executable, str(repo / 'scripts/release_changelog.py'), '--branch', 'main',
                           '--repo', 'acme/widget', '--date', '2026-02-01', *args],
                          cwd=repo, env=env, capture_output=True, text=True)


def publish(repo, tmp_path, pulls, *args):
    """Preview, then write with the digest the preview reported, as the Release workflow's two runs do."""
    preview = run_release(repo, tmp_path, pulls, '--report', str(tmp_path / 'preview.md'))
    assert preview.returncode == 0, preview.stderr
    digest = next(line.split('`')[1] for line in (tmp_path / 'preview.md').read_text().splitlines()
                  if line.startswith('Digest:'))
    return run_release(repo, tmp_path, pulls, '--write', '--expect-digest', digest, *args)


def test_section_is_the_text_under_the_changelog_heading():
    body = 'Closes #1.\r\n\r\n## Changelog\r\n\r\n- Added a thing.\r\n\r\n### Detail\r\n\r\nMore.\r\n\r\n## Checks\r\n\r\nRan.'
    assert release.changelog_section(body) == '- Added a thing.\n\n### Detail\n\nMore.'


def test_section_heading_is_case_insensitive_and_runs_to_the_end():
    assert release.changelog_section('## changelog ##\n- Fixed it.') == '- Fixed it.'


def test_a_heading_inside_a_code_fence_does_not_end_the_section():
    body = '## Changelog\n\n- Config:\n\n  ```\n  ## not a heading\n  ```\n\n# Next'
    assert release.changelog_section(body) == '- Config:\n\n  ```\n  ## not a heading\n  ```'


@pytest.mark.parametrize('body', [None, '', 'No section.', '## Changelog\n\n<!-- Describe the change. -->\n\n## Checks',
                                  '### Changelog\n- Too deep.'])
def test_missing_or_empty_sections_give_no_entry(body):
    assert release.changelog_section(body) is None


def test_release_collects_sections_newest_first_and_folds_unreleased(repo, tmp_path):
    commit(repo, 'pyproject.toml', pyproject('0.1.0'), 'Cut 0.1.0')
    before_tag = commit(repo, 'a.txt', 'a', 'Merge pull request #1')
    git(repo, 'tag', '-a', 'v0.1.0', '-m', 'v0.1.0')
    second = commit(repo, 'b.txt', 'b', 'Merge pull request #2')
    third = commit(repo, 'c.txt', 'c', 'Merge pull request #3')
    no_section = commit(repo, 'd.txt', 'd', 'Merge pull request #5')
    git(repo, 'checkout', '-q', '-b', 'other')
    elsewhere = commit(repo, 'e.txt', 'e', 'Merge pull request #4 into other')
    git(repo, 'checkout', '-q', 'main')
    commit(repo, 'pyproject.toml', pyproject('0.2.0'), 'Bump to 0.2.0')
    pulls = [pull(1, before_tag, '2026-01-01T00:00:00Z', '## Changelog\n- Already released.'),
             pull(2, second, '2026-01-10T00:00:00Z', 'Why.\r\n\r\n## Changelog\r\n\r\n<!-- hint -->\r\n- Second.\r\n'),
             pull(3, third, '2026-01-20T00:00:00Z', '## Changelog\n\n- Third.\n\n## Checks\n\nRan.'),
             pull(5, no_section, '2026-01-25T00:00:00Z', 'Internal refactor.'),
             pull(4, elsewhere, '2026-01-30T00:00:00Z', '## Changelog\n- Not on main.'),
             pull(6, None, '2026-01-30T00:00:00Z', '## Changelog\n- No merge commit.')]
    pulls[-1]['mergeCommit'] = None

    result = publish(repo, tmp_path, pulls, '--notes-out', str(tmp_path / 'notes.md'))

    assert result.returncode == 0, result.stderr
    assert (repo / 'CHANGELOG.md').read_text() == release.HEADER + '''
## 0.2.0 - 2026-02-01

- Third.

- Second.

- A hand-written entry from before the release workflow.

## 0.1.0 - 2026-01-01

- First release.
'''
    assert (tmp_path / 'notes.md').read_text() == ('- Third.\n\n- Second.\n\n'
                                                   '- A hand-written entry from before the release workflow.\n')
    assert '3 pull requests since v0.1.0, 2 with a Changelog section' in result.stderr
    gh_args = json.loads((tmp_path / 'gh-args.jsonl').read_text().splitlines()[0])
    tag_day = git(repo, 'log', '-1', '--format=%cs', 'v0.1.0')
    assert gh_args[gh_args.index('--base') + 1] == 'main'
    assert gh_args[gh_args.index('--search') + 1].startswith('merged:>=')
    assert gh_args[gh_args.index('--search') + 1] <= f'merged:>={tag_day}'


def test_preview_prints_the_section_and_writes_nothing(repo, tmp_path):
    first = commit(repo, 'pyproject.toml', pyproject('1.0.0'), 'First')

    result = run_release(repo, tmp_path, [pull(1, first, '2026-01-01T00:00:00Z', '## Changelog\n- Hello.')])

    assert result.returncode == 0, result.stderr
    assert result.stdout == '## 1.0.0 - 2026-02-01\n\n- Hello.\n\n- A hand-written entry from before the release workflow.\n'
    assert (repo / 'CHANGELOG.md').read_text() == OLD_CHANGELOG


def test_a_release_without_entries_says_so():
    text, section = release.render('# Changelog\n\n## 0.1.0 - 2026-01-01\n\n- First.\n', '0.2.0', '2026-02-01', [])
    assert section == f'## 0.2.0 - 2026-02-01\n\n{release.NO_ENTRIES}\n'
    assert text.endswith(section + '\n## 0.1.0 - 2026-01-01\n\n- First.\n')


def test_a_version_that_is_already_tagged_is_refused(repo, tmp_path):
    commit(repo, 'pyproject.toml', pyproject('0.1.0'), 'Cut 0.1.0')
    git(repo, 'tag', '-a', 'v0.1.0', '-m', 'v0.1.0')
    commit(repo, 'a.txt', 'a', 'Later work')

    result = run_release(repo, tmp_path, [])

    assert result.returncode == 1
    assert 'v0.1.0 is already tagged' in result.stderr
    assert (repo / 'CHANGELOG.md').read_text() == OLD_CHANGELOG


def test_a_plugin_manifest_with_another_version_is_refused(repo, tmp_path):
    (repo / 'plugins/reader').mkdir(parents=True)
    (repo / 'plugins/reader/manifest.json').write_text('{"id": "reader", "version": "0.9.0"}')
    commit(repo, 'pyproject.toml', pyproject('1.0.0'), 'First')

    result = run_release(repo, tmp_path, [])

    assert result.returncode == 1
    assert "plugins/reader/manifest.json version '0.9.0' differs" in result.stderr
    assert (repo / 'CHANGELOG.md').read_text() == OLD_CHANGELOG


def run_guard(repo, base, head):
    return subprocess.run([sys.executable, str(repo / 'scripts/changelog_guard.py'), base, head],
                          capture_output=True, text=True)


def test_guard_fails_a_branch_that_changes_the_changelog(repo):
    base = commit(repo, 'a.txt', 'a', 'Base')
    git(repo, 'checkout', '-q', '-b', 'feature')
    head = commit(repo, 'CHANGELOG.md', OLD_CHANGELOG + '\n- Sneaky.\n', 'Edit changelog')

    result = run_guard(repo, base, head)

    assert result.returncode == 1
    assert '## Changelog' in result.stderr


def test_guard_passes_other_changes_and_reverted_edits(repo):
    base = commit(repo, 'a.txt', 'a', 'Base')
    git(repo, 'checkout', '-q', '-b', 'feature')
    commit(repo, 'CHANGELOG.md', OLD_CHANGELOG + '\n- Oops.\n', 'Edit changelog')
    commit(repo, 'CHANGELOG.md', OLD_CHANGELOG, 'Revert changelog')
    head = commit(repo, 'b.txt', 'b', 'Real work')

    assert run_guard(repo, base, head).returncode == 0
    assert run_guard(repo, '0' * 40, head).returncode == 0


def test_guard_ignores_changelog_changes_already_on_the_base(repo):
    commit(repo, 'a.txt', 'a', 'Base')
    git(repo, 'checkout', '-q', '-b', 'feature')
    head = commit(repo, 'b.txt', 'b', 'Feature work')
    git(repo, 'checkout', '-q', 'main')
    base = commit(repo, 'CHANGELOG.md', OLD_CHANGELOG + '\n## 0.0.1\n', 'Release commit on main')

    assert run_guard(repo, base, head).returncode == 0


def test_guard_reports_an_unknown_commit(repo):
    head = commit(repo, 'a.txt', 'a', 'Base')

    result = run_guard(repo, 'f' * 40, head)

    assert result.returncode == 1
    assert 'git diff' in result.stderr


def test_the_pull_request_template_gives_no_entry_until_filled_in():
    template = (Path(__file__).parents[1] / '.github/pull_request_template.md').read_text()
    assert release.changelog_section(template) is None
    filled = template.replace('## Changelog\n', '## Changelog\n\n- Search finds misspelled titles.\n', 1)
    assert release.changelog_section(filled) == '- Search finds misspelled titles.'


def test_a_fenced_example_heading_does_not_start_the_section():
    body = ('Example:\n\n```markdown\n## Changelog\n\n- Example entry.\n```\n\n'
            '## Changelog\n\n- Real entry.\n\n## Test plan\n\nRan pytest.')
    assert release.changelog_section(body) == '- Real entry.'


def test_an_unclosed_fence_does_not_swallow_the_rest_of_the_body_or_open_a_block_in_the_changelog():
    body = '## Changelog\n\n- Entry.\n\n```\nnever closed\n\n## Test plan\n\nRan pytest.'
    assert release.changelog_section(body) == '- Entry.\n\n\\```\nnever closed'


def test_an_unclosed_fence_after_the_section_keeps_its_closed_blocks():
    body = ('## Changelog\n\n- Run:\n\n  ```sh\n  # a comment, not a heading\n  reader index\n  ```\n\n'
            '## Test plan\n\n```\nnever closed')
    assert release.changelog_section(body) == '- Run:\n\n  ```sh\n  # a comment, not a heading\n  reader index\n  ```'


def test_an_unclosed_fence_before_the_heading_does_not_hide_it():
    assert release.changelog_section('```\nstray\n\n## Changelog\n\n- Entry.') == '- Entry.'


def test_a_line_starting_with_inline_code_is_not_a_fence():
    body = '## Changelog\n\n```x``` is inline code.\n\n## Test plan\n\nRan.'
    assert release.changelog_section(body) == '```x``` is inline code.'


def test_an_indented_heading_ends_the_section():
    assert release.changelog_section('## Changelog\n- Entry.\n   ## Test plan\nRan.') == '- Entry.'


@pytest.mark.parametrize('heading', ['## Unreleased', '## [Unreleased]', '## unreleased  '])
@pytest.mark.parametrize('newline', ['\n', '\r\n'])
def test_unreleased_variants_fold_into_the_release(heading, newline):
    text = newline.join(['# Changelog', '', heading, '', '- Old entry.', '', '## 0.1.0 - 2026-01-01', '', '- First.', ''])
    new, section = release.render(text, '0.2.0', '2026-02-01', ['- New.'])
    assert section == '## 0.2.0 - 2026-02-01\n\n- New.\n\n- Old entry.\n'
    assert 'nreleased' not in new
    assert new.endswith('## 0.1.0 - 2026-01-01\n\n- First.\n')


def test_a_pre_release_tag_is_not_the_previous_release(repo, tmp_path):
    commit(repo, 'pyproject.toml', pyproject('0.1.0'), 'Cut 0.1.0')
    git(repo, 'tag', '-a', 'v0.1.0', '-m', 'v0.1.0')
    in_release = commit(repo, 'a.txt', 'a', 'Merge pull request #2')
    git(repo, 'tag', '-a', 'v0.2.0-rc1', '-m', 'rc')
    commit(repo, 'pyproject.toml', pyproject('0.2.0'), 'Bump')

    result = run_release(repo, tmp_path, [pull(2, in_release, '2026-01-10T00:00:00Z', '## Changelog\n- Two.')])

    assert result.returncode == 0, result.stderr
    assert '- Two.' in result.stdout
    assert 'since v0.1.0' in result.stderr


def test_a_full_page_of_pull_requests_is_refused(repo, tmp_path):
    first = commit(repo, 'pyproject.toml', pyproject('1.0.0'), 'First')
    pulls = [pull(n, first, '2026-01-01T00:00:00Z', '') for n in range(1000)]

    result = run_release(repo, tmp_path, pulls)

    assert result.returncode == 1
    assert '1000' in result.stderr
    assert (repo / 'CHANGELOG.md').read_text() == OLD_CHANGELOG


def test_the_report_lists_each_pull_request_and_flags_bodies_edited_after_merge(repo, tmp_path):
    commit(repo, 'pyproject.toml', pyproject('0.1.0'), 'Cut 0.1.0')
    git(repo, 'tag', '-a', 'v0.1.0', '-m', 'v0.1.0')
    second = commit(repo, 'b.txt', 'b', 'Merge pull request #2')
    third = commit(repo, 'c.txt', 'c', 'Merge pull request #3')
    commit(repo, 'pyproject.toml', pyproject('0.2.0'), 'Bump')
    pulls = [pull(2, second, '2026-01-10T00:00:00Z', 'No section.'),
             pull(3, third, '2026-01-20T00:00:00Z', '## Changelog\n- Three.')]
    pulls[1]['title'] = 'Pipes | in title'

    result = run_release(repo, tmp_path, pulls, '--report', str(tmp_path / 'report.md'),
                         edited={2: '2026-01-09T00:00:00Z', 3: '2026-01-21T00:00:00Z'})

    assert result.returncode == 0, result.stderr
    report = (tmp_path / 'report.md').read_text()
    assert '| [#3](https://example.invalid/pull/3) Pipes \\| in title | 2026-01-20 | yes | **yes** |' in report
    assert '| [#2](https://example.invalid/pull/2) PR 2 | 2026-01-10 | no | no |' in report
    assert report.endswith('## 0.2.0 - 2026-02-01\n\n- Three.\n\n- A hand-written entry from before the release workflow.\n')


def test_unreleased_as_the_last_line_is_folded():
    new, section = release.render('# Changelog\n\n## Unreleased', '0.2.0', '2026-02-01', ['- New.'])
    assert 'nreleased' not in new
    assert section == '## 0.2.0 - 2026-02-01\n\n- New.\n'


def test_notes_for_ignores_headings_inside_fences(repo):
    (repo / 'CHANGELOG.md').write_text(release.HEADER + '\n## 0.2.0 - 2026-02-01\n\n- Shows:\n\n```markdown\n'
                                       '## Changelog\n```\n\n## 0.1.0 - 2026-01-01\n\n- One.\n')

    result = subprocess.run([sys.executable, str(repo / 'scripts/release_changelog.py'), '--notes-for', '0.2.0'],
                            capture_output=True, text=True)

    assert result.stdout == '- Shows:\n\n```markdown\n## Changelog\n```\n'


def test_publishing_requires_the_digest_of_the_previewed_section(repo, tmp_path):
    first = commit(repo, 'pyproject.toml', pyproject('1.0.0'), 'First')
    pulls = [pull(1, first, '2026-01-01T00:00:00Z', '## Changelog\n- Hello.')]

    preview = run_release(repo, tmp_path, pulls, '--report', str(tmp_path / 'report.md'))
    digest = next(line.split('`')[1] for line in (tmp_path / 'report.md').read_text().splitlines()
                  if line.startswith('Digest:'))
    pulls[0]['body'] = '## Changelog\n- Edited after the preview.'
    refused = run_release(repo, tmp_path, pulls, '--write', '--expect-digest', digest)
    pulls[0]['body'] = '## Changelog\n- Hello.'
    accepted = run_release(repo, tmp_path, pulls, '--write', '--expect-digest', digest)

    assert preview.returncode == 0, preview.stderr
    assert refused.returncode == 1
    assert 'differs from the preview' in refused.stderr
    assert accepted.returncode == 0, accepted.stderr
    assert '- Hello.' in (repo / 'CHANGELOG.md').read_text()


def test_writing_without_a_digest_is_refused(repo, tmp_path):
    commit(repo, 'pyproject.toml', pyproject('1.0.0'), 'First')

    result = run_release(repo, tmp_path, [], '--write')

    assert result.returncode == 2
    assert '--expect-digest' in result.stderr


def test_a_pull_request_missing_from_search_is_found_through_its_commit(repo, tmp_path):
    commit(repo, 'pyproject.toml', pyproject('0.1.0'), 'Cut 0.1.0')
    git(repo, 'tag', '-a', 'v0.1.0', '-m', 'v0.1.0')
    unindexed = commit(repo, 'a.txt', 'a', 'Merge pull request #7')
    direct = commit(repo, 'pyproject.toml', pyproject('0.2.0'), 'Bump without a pull request')
    rest = {'number': 7, 'title': 'Late index', 'body': '## Changelog\n- Found by commit.',
            'merged_at': '2026-01-15T00:00:00Z', 'merge_commit_sha': unindexed, 'base': {'ref': 'main'},
            'html_url': 'https://example.invalid/pull/7'}

    result = run_release(repo, tmp_path, [], '--report', str(tmp_path / 'report.md'), by_commit={unindexed: [rest]})

    assert result.returncode == 0, result.stderr
    assert '- Found by commit.' in result.stdout
    report = (tmp_path / 'report.md').read_text()
    assert '[#7](https://example.invalid/pull/7) Late index' in report
    assert f'`{direct[:7]}` Bump without a pull request' in report


def test_notes_for_prints_a_released_section(repo, tmp_path):
    (repo / 'CHANGELOG.md').write_text(release.HEADER + '\n## 0.2.0 - 2026-02-01\n\n- Two.\n\n## 0.1.0 - 2026-01-01\n\n- One.\n')

    result = subprocess.run([sys.executable, str(repo / 'scripts/release_changelog.py'), '--notes-for', '0.2.0'],
                            capture_output=True, text=True)

    assert result.returncode == 0, result.stderr
    assert result.stdout == '- Two.\n'


def test_comment_markers_in_code_are_not_comments():
    body = ('## Changelog\n\n- Notes: `<!--` starts a comment.\n\n  ```html\n  <!-- kept -->\n  ```\n\n'
            '## Test plan\n\n<!-- hint -->\nRan the suite.')
    assert release.changelog_section(body) == ('- Notes: `<!--` starts a comment.\n\n  ```html\n  <!-- kept -->\n'
                                               '  ```')


def test_a_fence_opened_after_a_list_bullet_holds_its_headings():
    body = '## Changelog\n\n- ```sh\n  ## not a heading\n  ```\n\n## Test plan\n\nRan.'
    assert release.changelog_section(body) == '- ```sh\n  ## not a heading\n  ```'


def test_a_fence_inside_a_blockquote_holds_its_headings():
    body = '## Changelog\n\n> ```\n> ## not a heading\n> ```\n\n## Test plan\n\nRan.'
    assert release.changelog_section(body) == '> ```\n> ## not a heading\n> ```'


def test_an_unclosed_fence_after_a_bullet_is_escaped_at_the_fence():
    assert release.changelog_section('## Changelog\n\n- ```sh\n  stray\n\n## Test plan') == '- \\```sh\n  stray'


def test_publishing_refuses_when_commits_arrive_after_the_preview(repo, tmp_path):
    first = commit(repo, 'pyproject.toml', pyproject('1.0.0'), 'First')
    pulls = [pull(1, first, '2026-01-01T00:00:00Z', '## Changelog\n- Hello.')]
    preview = run_release(repo, tmp_path, pulls, '--report', str(tmp_path / 'report.md'))
    digest = next(line.split('`')[1] for line in (tmp_path / 'report.md').read_text().splitlines()
                  if line.startswith('Digest:'))
    commit(repo, 'b.txt', 'b', 'Direct commit after the preview')

    result = run_release(repo, tmp_path, pulls, '--write', '--expect-digest', digest)

    assert preview.returncode == 0, preview.stderr
    assert result.returncode == 1
    assert 'differs from the preview' in result.stderr


def test_publishing_refuses_when_the_version_changes_after_the_preview(repo, tmp_path):
    first = commit(repo, 'pyproject.toml', pyproject('1.0.0'), 'First')
    pulls = [pull(1, first, '2026-01-01T00:00:00Z', '## Changelog\n- Hello.')]
    run_release(repo, tmp_path, pulls, '--report', str(tmp_path / 'report.md'))
    digest = next(line.split('`')[1] for line in (tmp_path / 'report.md').read_text().splitlines()
                  if line.startswith('Digest:'))
    (repo / 'pyproject.toml').write_text(pyproject('1.0.1'))

    result = run_release(repo, tmp_path, pulls, '--write', '--expect-digest', digest)

    assert result.returncode == 1
    assert 'differs from the preview' in result.stderr


@pytest.mark.parametrize('before', ['Press \\` to open the console.', 'One `unpaired backtick.'])
def test_an_unpaired_backtick_does_not_shield_the_template_hint(before):
    template = (Path(__file__).parents[1] / '.github/pull_request_template.md').read_text()
    body = template.replace('## What changes\n', f'## What changes\n\n{before}\n', 1).replace(
        '## Test plan\n', '## Test plan\n\nRan `pytest`.\n', 1)
    assert release.changelog_section(body) is None
    filled = body.replace('## Changelog\n', '## Changelog\n\n- Entry.\n', 1)
    assert release.changelog_section(filled) == '- Entry.'


def test_a_code_span_does_not_cross_a_blank_line():
    body = '## Changelog\n\n- Uses `x\n\n<!-- hint -->\n\nand `y`.'
    assert release.changelog_section(body) == '- Uses `x\n\n\n\nand `y`.'


INDENTED = '    ```\n    code\n    ```'


@pytest.mark.parametrize('indent', ['    ', '\t'])
def test_an_entry_keeps_its_first_line_indentation(indent):
    body = f'## Changelog\n\n\n{indent}```\n{indent}code\n{indent}```\n\n- Later line.\n\n## Test plan\n'
    assert release.changelog_section(body) == f'{indent}```\n{indent}code\n{indent}```\n\n- Later line.'


def test_an_indented_entry_does_not_swallow_older_releases():
    text = '# Changelog\n\n## 0.1.0 - 2026-01-01\n\n- First.\n'
    new, section = release.render(text, '0.2.0', '2026-02-01', [INDENTED, '- Next entry.'])
    assert section == f'## 0.2.0 - 2026-02-01\n\n{INDENTED}\n\n- Next entry.\n'
    assert new.endswith('## 0.1.0 - 2026-01-01\n\n- First.\n')


def test_unreleased_and_notes_keep_first_line_indentation(repo):
    new, section = release.render(f'# Changelog\n\n## Unreleased\n\n{INDENTED}\n\n## 0.1.0 - 2026-01-01\n\n- One.\n',
                                  '0.2.0', '2026-02-01', [])
    assert section == f'## 0.2.0 - 2026-02-01\n\n{INDENTED}\n'
    (repo / 'CHANGELOG.md').write_text(new)
    result = subprocess.run([sys.executable, str(repo / 'scripts/release_changelog.py'), '--notes-for', '0.2.0'],
                            capture_output=True, text=True)
    assert result.stdout == INDENTED + '\n'
