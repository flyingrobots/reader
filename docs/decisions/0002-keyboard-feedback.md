# ADR 0002: Separate active keyboard input from command history

Date: 2026-11-28

Status: Accepted; implemented on the feature branch, not yet released.

The footer shows the current keyboard sequence with inline completion. Finished
sequences move into a temporary **Keyboard history** stack above it, paired with
their command or outcome. This makes it clear what Reader is waiting for and what
it just accepted, without leaving old keys in the active input display.

The maintainer accepted this interaction design. This agent-written record
still needs human editorial review.

## Context and decision

The previous footer combined a last-recognized key, a pending chord and a cloud
of suggestions. A recognized key remained visible after its sequence ended,
and the same area above the footer had to explain both future input and past
actions. We separate those jobs spatially and make the parser the authority
for outcomes. A keydown alone is not evidence that a command was accepted.

| State | Footer | History above the footer |
| --- | --- | --- |
| Waiting | Entered sequence, plus faint ghost continuation | Earlier outcomes remain independent |
| Accepted | Active sequence clears | Green keycaps alongside the applied command label |
| Unrecognized or unavailable | Active sequence clears | Red keycaps, brief flash, then quick fade |
| Cancelled | New sequence starts, or footer clears | Previous sequence with a neutral cancellation label |

An entry's keys and label move and fade as one row. The newest row is nearest
the footer; older rows move upward. Keep at most five outcomes in memory and
do not persist them. This is transient feedback, separate from `:` command
recall and document-reading history.

### Completion at the point of input

A single continuation appears as faint ghost keys immediately after entered
keys. Multiple possible continuations also open a compact completion list
anchored to that position. Each option pairs remaining keys with its command
label. The highlighted option supplies the inline ghost. The list may cover
history while open and disappears when the active sequence ends.

Up and Down keep a single continuation selected or cycle through multiple
continuations. Neither key runs a command or clears the pending sequence,
even when **Enter** is the only choice. Tab or Right Arrow accepts the
visible ghost. Clicking an option accepts its available literal continuation.
Complete commands run once through the same parser as typed input.
Incomplete prefixes remain active.

Argument slots such as a mark letter are never invented. Completion stops
before the slot and waits for the user. With no ghost, Tab retains native focus
navigation and Right Arrow retains its ordinary action. Editing, composition,
panel interceptors and existing guard rules keep their precedence. A completed
key forwarded to a command is that key, not the Tab used to accept it.

### Sequence lifecycle

For a mapped shortcut, a valid continuation extends the current sequence.
If the sequence already names a command,
[ADR 0004](0004-sequences-do-not-time-out.md#a-command-that-also-starts-a-longer-one)
defines how to run it. Otherwise, a key that cannot continue the sequence but
can start a fresh command or prefix cancels the previous sequence and starts
the new one. This also applies to leader sequences. Reader consumes unknown
leader input and records it as unrecognized.
Escape cancels pending input before exiting the current mode, as before.

An unfinished sequence has no deadline: [ADR 0004](0004-sequences-do-not-time-out.md)
replaced the timeout this decision first kept, and the **Timed out** outcome with it.
The active display does not fade while the parser is awaiting input.

History begins fading after 1,200 ms without shortcut input and disappears
400 ms later. Unrecognized input begins fading after 180 ms and disappears
400 ms later. New shortcut input restarts the idle delay for visible history;
expired entries never reappear. Reduced-motion preferences disable flashing
and movement, and replace gradual fading with disappearance when fading would start.

### Meaning and accessibility

Green means the matched handler accepted dispatch rather than declining it.
It does not certify completion of a network request or other asynchronous
operation. Those operations retain their existing error and progress feedback.
Command labels come from the matched binding, so different contexts may label
the same keys differently. Bindings should supply a concise `hint`; existing
help text or the binding notation remains a fallback for older registrations.

Use the existing shadcn Kbd, Item and Card primitives, semantic status fills,
text outcome labels and polite completion announcements. Colors supplement
labels rather than being the sole indication. The completion list does not
take focus from the reading surface. Feedback retains the existing desktop-only
visibility; mobile dock controls and editor keymaps are unchanged. Split panes
handle keys in their own embedded reader; their outcomes are not forwarded to
the outer footer history. Unifying that feedback is outside this decision.

## Alternatives and consequences

- Keeping accepted keys in the footer obscures whether Reader is waiting for
  input. Moving completed input to history gives the active area one meaning.
- Keeping the suggestion cloud above the footer competes with command history.
  Ghost keys and an anchored completion list put future input beside current input.
- A persistent key log adds noise and retention with no benefit to this brief
  feedback interaction. A bounded, expiring stack is enough.
- Treating every new key as a new sequence would break chords. The parser
  decides continuation, cancellation and acceptance; the renderer does not guess.
- Completing argument placeholders would choose actions the user did not type.
  Only literal continuation keys can be accepted automatically.

The deliberate compatibility change is that a valid fresh shortcut can replace
an unfinished leader sequence. Up/Down and Tab/Right are reserved for completion
only under the conditions above. Existing third-party bindings without labels
still work, but their history label may be less descriptive until annotated.

## Verification and operating documentation

The [keyboard guide](../web.md#keyboard-feedback-and-completion) describes use.
The [synthetic interface capture](../images/keyboard-history.png) shows the stack
with each command label attached to its sequence.
[Parser tests](../../tests/keyboard-feedback.test.mjs) cover full accepted
sequences, replacement, rejection, guard behavior, completion, arguments,
waiting, event forwarding, declined candidates and bounded history.
[Browser acceptance](../../tests/web_keyboard_history.cjs) checks rendered
labels, stack geometry, green/red keycaps, completion, cancellation, controlled
expiry, editable fields and mobile visibility against a synthetic vault.
The existing keymap and mobile dock suites remain regression checks.

These checks do not establish physical-device behavior, a screen-reader user
evaluation, deployment or release. Delivery of this ADR to a personal Reader
inbox is a local workflow preference, not a software requirement for other users.
