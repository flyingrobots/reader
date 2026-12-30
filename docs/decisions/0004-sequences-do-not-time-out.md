# ADR 0004: Unfinished key sequences do not time out

Date: 2026-12-05

Status: Accepted; implemented.

A key sequence you have started waits until you finish it, start another
shortcut or press Escape. Reader no longer cancels or runs it after a pause. This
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

The keymap keeps no time. No deadline cancels an unfinished sequence, and no
deadline runs one. For a prefix that does not yet name a command, the
following inputs end the sequence.

| Input | Result |
| --- | --- |
| A key that completes a command | The command runs |
| A key that cannot continue it but starts another shortcut | The old sequence is **Cancelled** and the new one starts |
| Any other key that reaches the parser | The whole sequence is **Unrecognized** |
| Escape | The sequence is **Cancelled** |

The key handler routes [completion keys](0002-keyboard-feedback.md#completion-at-the-point-of-input)
before the parser sees them. Up and Down leave a single choice selected or
cycle through several choices. Either way, the sequence stays pending.
Keys typed in an editable field belong to that field.

### A command that also starts a longer one

Some sequences are a command and also the start of a longer one: on the
homepage, `]` is the next issue and `]q` the next location while a location
list exists. A timer used to settle this by running the shorter command after
650 ms. Now the next key determines what happens.

- Unless Enter itself continues the sequence, Reader offers **Enter** first.
  Pressing it runs the shorter command even if you highlight a longer one.
- Tab or Right Arrow accepts the highlighted completion. If the longer
  commands become unavailable and only Enter remains, Up and Down still
  leave the shorter command pending.
- A key that extends the sequence continues the longer command.
- Escape cancels without running anything.
- Any other key that reaches the parser runs the shorter command first and
  is then handled as a new key. This is what Vim does with `notimeout`.

The parser no longer records a **Timed out** outcome, no longer needs the
rule that rescued a key typed in time but handled after the deadline, and
`prefix()` no longer takes a wait in milliseconds.

## Alternatives

- Keep the timer only for the ambiguous case. Rejected: a pause would still
  run a command you had not confirmed, and the keymap would keep two rules
  for waiting.
- Run the shorter command at once and drop the longer binding. Rejected: it
  removes working keys such as `]q` from the homepage.

## Consequences

- A sequence left pending stays pending, with its keys in the footer, until
  you act. If you walk away after pressing `g`, the next `g` goes to the top.
  Escape clears it.
- To run the shorter command directly, press Enter or accept the Enter
  completion. You can browse the choices without committing to either command.
- When a prefix does not yet name a command, the parser rejects an unknown
  key together with the prefix. If the pending keys already name a command,
  the parser runs that command and handles the unknown key separately.
- Split panes run their own keymap and follow the same rule.

## Verification

[Parser tests](../../tests/keys.test.mjs) use a controlled clock to advance far
past the former deadlines after an ordinary prefix, the leader and Ctrl-w, and
check that each still waits and its continuation runs once. They also cover
the ambiguous command: no timer runs or rejects it, and Enter, a longer key,
an unrelated key and Escape each resolve it as above.
[Feedback tests](../../tests/keyboard-feedback.test.mjs) check that a waiting
sequence records no outcome, that guarded text entry leaves it pending, and
that Enter is the first completion. They route Up and Down with one and
multiple choices, then verify which command Enter, Tab or Right Arrow runs.
[Browser acceptance](../../tests/web_keyboard_history.cjs)
checks that the pending keys remain in the footer after five seconds.
