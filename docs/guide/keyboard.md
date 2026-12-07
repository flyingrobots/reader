# The keyboard

Reader can be driven entirely from the keyboard, in the style of the Vim text editor: single letters move you around,
and short sequences of keys run commands. This page explains the three ideas behind it. You can ignore all of them and
click instead; come back when you want to go faster.

## Keys act on the page, not on a text box

When you are reading, letters are commands. `j` scrolls down, `k` scrolls up, `gg` (press `g` twice) goes to the
beginning and `G` to the end. A number first repeats a move: `5j` scrolls five steps.

When the cursor is in a text box, such as a comment or the search field, letters type as usual and no command runs.
Press Escape to leave the box and return to the page.

## Space starts a command, and Reader shows what can follow

Most commands are two keys: `Space`, then a letter. Press `Space` and wait. A menu lists every key that can come next
and what it does.

![A menu above the footer after pressing Space: slash for search, e for files, h for home, r for queue, n for next, t for threads](../images/guide/keyboard-leader.png)

Press one of the listed keys to run it, or Escape to cancel. The same thing happens after `]` or `g`: the footer lists
the keys that can follow. So you never need to memorize a sequence. Start it and read the menu.

The comma works in place of `Space`, if you prefer it.

## The colon opens a command line

Press `:` and the footer becomes a command line. Start typing and Reader suggests commands that match.

![The command line in the footer with "the" typed and two suggestions: theme, and themes](../images/guide/keyboard-command-line.png)

Tab fills in the highlighted suggestion, Enter runs it and Escape cancels. For example, `:home` then Enter returns to
the front page, and `:theme paper` then Enter switches to the Paper theme.

## A short list to begin with

| Keys | What happens |
| --- | --- |
| `j` / `k` | Scroll down / up |
| `gg` / `G` | Beginning / end of the document |
| `]]` | Next heading |
| `/` | Find a word in the open document; `n` goes to the next match |
| `Space` `e` | Show or hide the File Explorer |
| `Space` `h` | Front page |
| `?` | The full map of keys |
| Escape | Cancel, or close what is open |

## Related reference

[Modal keyboard](../web.md#modal-keyboard-visual-the-command-line-registers-and-lists) covers selecting text from the
keyboard, marks and registers. [Keyboard feedback and completion](../web.md#keyboard-feedback-and-completion)
describes the menus in the footer.
