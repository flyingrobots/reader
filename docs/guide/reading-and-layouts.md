# Reading and layouts

Reader can show a document as one long scroll or as a two-page spread, and can put two documents side by side. This
page uses the demo's design proposal, **Lantern sync: how highlights travel between devices (v2)**.

## Scroll or turn pages

A document opens as a continuous scroll. To read it as a book, click **Pages** in the footer. The window becomes a
two-page spread.

![The design proposal as a two-page spread, with page numbers 1–2, 3–4 and 5–6 in the footer](../images/guide/layouts-pages.png)

- Click a page pair in the footer, or the arrows on either side of them, to turn.
- From the keyboard, `j` or `l` turns forward and `k` or `h` turns back.
- Click **Scroll** in the footer to return to continuous reading.

`:layout spread` and `:layout scroll` do the same from the command line.

In continuous reading, the slider in the footer sets how wide the column of text is.

## Jump by heading

Click **Outline** in the footer, or press `Space` then `o`, for the document's table of contents. Click a heading to go
there. The footer names the section you are in.

From the keyboard, `]]` goes to the next heading and `[[` to the start of the current section.

## Find a word in this document

Press `/`, type a word and press Enter. Reader goes to the first match and highlights it. `n` goes to the next match
and `N` to the previous one.

## Two documents side by side

Press `Ctrl-w` then `v`. The window splits in two and the new pane offers the File Explorer; click an article to open
it there. If your browser keeps `Ctrl-w` for closing the tab, press `Space` then `W` in its place.

![The window split in two: the design proposal on the left and the essay Of Studies on the right](../images/guide/layouts-split.png)

You can also name the document when you split: `:vsplit of studies` then Enter opens **Of Studies** in the new pane.

| Keys | What happens |
| --- | --- |
| `Ctrl-w` `v` | Split side by side |
| `Ctrl-w` `w` | Move to the other pane |
| `Ctrl-w` `q` | Close the pane you are in |

Splitting has no button; it is one of the few things in Reader that needs the keyboard.

## Hide everything but the text

`Space` then `z` hides the footer. Press it again to bring the footer back.

## Related reference

[Two-page mode and automatic bookmarks](../web.md#two-page-mode-and-automatic-bookmarks),
[Document outline](../web.md#document-outline) and [Split view](../web.md#split-view).
