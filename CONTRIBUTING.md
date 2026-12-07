# Contributing to Reader

A change reaches Reader through a pull request into `main`. Its user-facing description goes in the pull request body, not in `CHANGELOG.md`, because the release workflow writes the changelog. This page covers the changelog entry, the guard that keeps the file generated, and how a release is cut. Tests and the sandbox they run in are in [Running tests in the sandbox](docs/testing.md); filing issues is in [Filing issues](docs/issues.md).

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
| Extent | The section runs until the next `#` or `##` heading outside a code block, or the end of the description. |
| No entry | Delete the section, or leave it empty, for a change users won't notice. HTML comments (`<!-- -->`) are removed, so the template's hint alone counts as empty. |
| Edits | The workflow reads the description at release time, so you can fix an entry after the merge by editing the pull request. |
| Audience | Describe what a Reader user sees or must do, in one or a few bullets. |

_Table 1. How the release workflow reads a pull request's `## Changelog` section._

Don't edit `CHANGELOG.md` yourself. The `changelog` job in `.github/workflows/checks.yml` runs `scripts/changelog_guard.py` on every pull request and every push to `main`, and fails when the change differs from its base in `CHANGELOG.md`. A pull request that edits the file and then reverts the edit passes. The guard can't see the release workflow's own commit, because GitHub starts no workflow for pushes made with the workflow token. If the guard fails, revert your change to `CHANGELOG.md` and move the text into the description.

An entry in the pull request is the only way into the changelog.

## Releases

A release is a `vX.Y.Z` tag on `main` with a GitHub release whose notes are the new changelog section. Reader ships as source: people install it from a checkout ([separate-vault setup](docs/separate-vault.md)), and the Obsidian plugin in `plugins/reader` is built from that same checkout, so it has the same version and needs no separate publication. To cut a release:

1. Merge a pull request that sets the new version in `pyproject.toml`, `uv.lock` (run `uv lock`), `plugins/reader/manifest.json` and `plugins/reader/package.json`. The release workflow refuses to run while the plugin manifest disagrees with `pyproject.toml`.
2. Run the **Release** workflow from the repository's Actions tab (`gh workflow run release.yml -f branch=main`).

The workflow runs `scripts/release_changelog.py`, which finds the previous `vX.Y.Z` tag reachable from the branch and asks GitHub for the pull requests merged into that branch since. It keeps those whose merge commit is on the branch but not in the previous tag, and adds their `## Changelog` sections newest merge first under a `## X.Y.Z - YYYY-MM-DD` heading. A hand-written `## Unreleased` section from before this workflow existed moves into the release below them. The workflow then commits `CHANGELOG.md` as `github-actions[bot]`, tags `vX.Y.Z`, pushes both, and creates the GitHub release. It refuses a version that is already tagged.

To see what the next release would contain without changing anything, run the script with Python 3.11 or newer from a checkout of the release branch. It prints the section and writes nothing unless you pass `--write`:

```sh
uv run python scripts/release_changelog.py --branch main --repo flyingrobots/reader
```

It refuses while the version in `pyproject.toml` is already tagged, so try it on a branch that bumps the version.
