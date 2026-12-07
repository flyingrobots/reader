Closes #

<!-- Open this as a draft before implementing. Name the issue above (Closes #N, or Closes owner/repo#N in another repository); a Taskalisk task's Test Plan and acceptance criteria come from that issue. -->

## What changes

<!-- What a reviewer will find in the diff, and why. Name the kind of change: bug fix, feature, deliberate behaviour change (cite the ADR), refactor, docs. -->

## Changelog

<!-- Optional. What a Reader user sees or must do, as one or a few bullets. The release workflow copies this section into CHANGELOG.md word for word; delete it, or leave only this comment, for a change users won't notice. Never edit CHANGELOG.md itself: CI fails a pull request that does (CONTRIBUTING.md#changelog). -->

## Test plan

<!-- The issue's Test Plan cases, each shown RED for the intended reason before the fix and GREEN after it. Say which commit holds the failing tests. -->

## Checks

<!-- The repository gates you ran and what they showed (scripts/check_container.py kinds, scripts/test_jail.py runs, browser suites). Name any failure that also happens on main and cite its issue. -->

- [ ] Tests use synthetic fixtures; no vault content, private excerpts or machine-local paths in code, tests or this description.
- [ ] Gates pass in the bounded Docker workers, or each failure is named above.
- [ ] Documentation matches the change (docs/, README.md, AGENTS.md).
- [ ] `CHANGELOG.md` is untouched; any entry is in the Changelog section above.

## Review

<!-- Baker Street verdict and who ran it (a fresh context, not the author's), review-bot status, open threads. A decision issue needs a human merge. -->
