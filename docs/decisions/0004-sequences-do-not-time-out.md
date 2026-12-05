# ADR 0004: Unfinished key sequences do not time out

Date: 2026-12-05

Status: Accepted; implemented.

A key sequence you have started waits until you finish it, start another
shortcut or press Escape. Reader no longer cancels it after a pause. This
agent-written record still needs human editorial review.

## Context

The keymap gave every unfinished sequence a deadline: 650 ms for a sequence
such as `g`, 1,200 ms after the leader (Space or `,`) and 1,500 ms after
Ctrl-w. When the deadline passed, the parser discarded the keys and
[ADR 0002](0002-keyboard-feedback.md) showed the sequence as **Timed out**.

That deadline punishes reading the hints. The leader and Ctrl-w show their
next keys in the status line and completion list, and a reader who stops to
look loses the sequence and must start again. Vim's own multi-key commands
(`g`, `z`, Ctrl-w, an operator awaiting its motion) wait without limit, so the
deadline also broke the habit the keymap is modelled on.

## Decision

No deadline cancels an unfinished sequence. It ends in one of these ways:

| Input | Result |
| --- | --- |
| A key that completes a command | The command runs |
| A key that cannot continue it but starts another shortcut | The old sequence is **Cancelled** and the new one starts |
| Any other key that reaches the parser | The whole sequence is **Unrecognized** |
| Escape | The sequence is **Cancelled** |

Keys the parser does not receive leave the sequence waiting: Up and Down
select a completion, Tab and Right Arrow accept one or keep their native
action, and keys typed in an editable field belong to that field
([ADR 0002](0002-keyboard-feedback.md#completion-at-the-point-of-input)).

One timer remains, and it runs a command instead of cancelling one. Some
sequences are a command and also the start of a longer one: on the homepage,
`]` is the next issue and `]q` the next location while a location list exists. The parser cannot tell which you mean until another key
arrives or does not. After the former deadline (650 ms; 1,200 ms after the
leader; the family's `ms` after a prefix such as Ctrl-w) with no further key,
the shorter command runs. Up and Down in the completion list restart that
wait. This is the behavior of Vim's `timeoutlen` for ambiguous mappings.

The parser no longer records a **Timed out** outcome, and no longer needs
the rule that rescued a key typed in time but handled after the deadline.

## Consequences

- A sequence left pending stays pending, with its keys in the footer, until
  you act. If you walk away after pressing `g`, the next `g` goes to the top.
  Escape clears it.
- While a sequence waits, an unknown key is still consumed as part of it.
- Split panes run their own keymap and follow the same rule.

## Verification

[Parser tests](../../tests/keys.test.mjs) cover a sequence and the leader
surviving a long pause under a controlled clock, and the shorter of two
ambiguous commands running after its wait.
[Feedback tests](../../tests/keyboard-feedback.test.mjs) check that a waiting
sequence records no outcome. [Browser acceptance](../../tests/web_keyboard_history.cjs)
checks that the pending keys remain in the footer after five seconds.
