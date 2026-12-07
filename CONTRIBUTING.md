# Contributing to Reader

A change reaches Reader through a pull request into `main`. Its user-facing description goes in the pull request body, not in `CHANGELOG.md`, because the release workflow writes the changelog. This page covers the changelog entry, the guard that keeps the file generated, how a release is cut, and how to recover when one goes wrong. Tests and the sandbox they run in are in [Running tests in the sandbox](docs/testing.md); filing issues is in [Filing issues](docs/issues.md).

## Changelog

Write your changelog entry in the pull request description under a `## Changelog` heading. When the next release is cut, the release workflow copies that section into [CHANGELOG.md](CHANGELOG.md) word for word, as Listing 1 shows.

```markdown
## Changelog

- Settings has an Article width for continuous reading: Narrow, Standard, Wide, Wider or Full window.
```

_Listing 1. A `## Changelog` section in a pull request description. Everything up to the next `#` or `##` heading becomes the entry; `###` subheadings and code blocks stay in it._

The section follows a few rules, which Table 1 lists.

| Rule | Detail |
| --- | --- |
| Heading | Exactly `## Changelog`, in any letter case. A `###` heading isn't picked up. |
| Extent | The section runs until the next `#` or `##` heading outside a code block, or the end of the description. A `## Changelog` heading inside a code block, such as an example, doesn't start it. A code fence that is never closed counts as plain text, and is escaped so it can't open a code block in `CHANGELOG.md`. |
| No entry | Delete the section, or leave it empty, for a change users won't notice. HTML comments (`<!-- -->`) are removed, so the template's hint alone counts as empty. |
| Edits | The workflow reads the description at release time, so you can fix an entry after the merge by editing the pull request. The release preview flags every description edited after its merge, so a maintainer checks it before publishing. |
| Audience | Describe what a Reader user sees or must do, in one or a few bullets. |

_Table 1. How the release workflow reads a pull request's `## Changelog` section._

Don't edit `CHANGELOG.md` yourself. The **Changelog** workflow (`.github/workflows/changelog.yml`) runs `scripts/changelog_guard.py` on every pull request and every push to `main`, and fails when the change differs from its base in `CHANGELOG.md`. A pull request that edits the file and then reverts the edit passes. The guard can't see the release workflow's own commit, because GitHub starts no workflow for pushes made with the workflow token. If the guard fails, revert your change to `CHANGELOG.md` and move the text into the description.

The guard has one exception. A maintainer may correct an entry that is already released, which the workflow can't regenerate, in a pull request labelled `changelog-correction`. The guard passes that pull request and its merge to `main`.

The `changelog-guard` ruleset requires a passing `changelog` check from GitHub Actions before anything reaches `main`, with no bypass for any role and no requirement that a branch be up to date, so a pull request that changes `CHANGELOG.md` can't merge. The ruleset also covers the release workflow's own push, and a repository owned by a user account can't exempt GitHub Actions from a ruleset. So the publish job attests its commit: it pushes the release commit to a temporary `release-attest/vX.Y.Z` branch, records a passing `changelog` check run on it with the workflow token, then moves `main` to that commit and deletes the temporary branch. A pull request can also change the guard itself, as with any check that runs from the pull request's own files, so reviewers watch `.github/workflows/changelog.yml`, `scripts/changelog_guard.py` and `.github/workflows/release.yml`. They also watch any workflow that asks for `checks: write`: such a workflow can post a passing `changelog` check on any commit, as the release job does. Like editing the guard, that takes write access to this repository; it isn't open to forks.

Apart from a labelled correction, an entry in a pull request is the only way into the changelog.

## Releases

A release is a `vX.Y.Z` tag on `main` with a GitHub release whose notes are the new changelog section. Reader ships as source: people install it from a checkout ([separate-vault setup](docs/separate-vault.md)), and the Obsidian plugin in `plugins/reader` is built from that same checkout, so it has the same version and needs no separate publication. To cut a release:

1. Merge a pull request that sets the new version in `pyproject.toml`, `uv.lock` (run `uv lock`), `plugins/reader/manifest.json` and `plugins/reader/package.json`. The release workflow refuses to run while the plugin manifest disagrees with `pyproject.toml`.
2. Run the **Release** workflow from the repository's Actions tab with the digest left empty, or `gh workflow run release.yml -f branch=main`. This preview run changes nothing. Its summary lists each pull request in the release, whether it has a Changelog section and whether its description was edited after it merged, then any commit on the branch with no pull request, the new section, and its digest. Read every entry, and every flagged description above all: anyone who opened a pull request can still edit its description.
3. Run it again with that digest, or `gh workflow run release.yml -f branch=main -f digest=<digest>`. The digest covers the version, the released commits and every entry. The publish run rebuilds them and refuses if the digest differs, so nothing that changed after your preview goes out unread; its summary shows the release as it now stands, and you preview again.

The workflow runs `scripts/release_changelog.py`, which finds the highest `vX.Y.Z` tag reachable from the branch (pre-release tags such as `v1.2.0-rc1` don't count). The release is every commit on the branch's first-parent history since that tag. The script finds each commit's pull request in a GitHub search of pull requests merged into the branch, or, when the search missed it, through GitHub's commit-to-pull-request lookup, and adds their `## Changelog` sections newest merge first under a `## X.Y.Z - YYYY-MM-DD` heading. A hand-written `## Unreleased` section from before this workflow existed moves into the release below them. The workflow then commits `CHANGELOG.md` as `github-actions[bot]`, tags `vX.Y.Z`, attests the commit as described under [Changelog](#changelog), pushes the commit and tag together, and creates the GitHub release. It refuses a version that is already tagged, and refuses to write anything when GitHub returns 1000 pull requests, its search limit, since some could be missing.

To see what the next release would contain without changing anything, run the script with Python 3.11 or newer from a checkout of the release branch. It prints the section and writes nothing unless you pass `--write`:

```sh
uv run python scripts/release_changelog.py --branch main --repo flyingrobots/reader
```

It refuses while the version in `pyproject.toml` is already tagged, so try it on a branch that bumps the version.

## When a release goes wrong

A release can fail partway, or publish an entry that needs correcting. Table 2 lists what to do in each case.

| What happened | What to do |
| --- | --- |
| The run failed before **Push the release** | Nothing reached `main` and no tag was pushed; the cleanup step deletes any `release-attest/vX.Y.Z` branch. Fix the cause and run the workflow again. |
| The push was rejected because `main` moved (a non-fast-forward error) | The push is atomic, so neither the commit nor the tag landed. The new commits change the digest, so preview again and publish with the new digest. |
| The push was rejected by a rule (the error names `changelog-guard` or a required check) | The attestation didn't satisfy the ruleset, and publishing again will fail the same way. Check the **Attest the release commit** step and the `changelog` check run on the release commit (its app must be GitHub Actions). To release meanwhile, set the `changelog-guard` ruleset to disabled, publish, then enable it again. |
| The tag was pushed but **Create the GitHub release** failed | Rerunning refuses because the version is tagged. Check out the tag (`git fetch --tags && git checkout vX.Y.Z`), then create the release from the committed section: `gh release create vX.Y.Z --verify-tag --title "Reader vX.Y.Z" --notes-file <(uv run python scripts/release_changelog.py --notes-for X.Y.Z)` |
| A released entry is wrong | Correct `CHANGELOG.md` in a pull request labelled `changelog-correction`, then edit the GitHub release's notes to match. |

_Table 2. Recovering from a failed or wrong release. No case needs the tag moved or `main` rewritten._

Each case ends with `CHANGELOG.md`, the tag and the GitHub release agreeing again.
