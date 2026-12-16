# The inbox

New documents don't go straight into the library. They wait in the inbox, where you can look at them first. Filing
them (choosing a place in the library and cataloging them) is a job Reader gives to an AI program, the librarian.

## See what is waiting

The **Backstage** button at the right end of the footer shows a number when documents are waiting: **Backstage · 3**
in the demo. Click it to open Reader Admin, then click **Inbox** in the list on the left.

![The Inbox page in Reader Admin: a You got mail button and a list of arrivals waiting to be filed](../images/guide/inbox.png)

Each arrival shows where it came from and whether its receipt is intact. A receipt is the record a sending program
leaves with its delivery; a file you add by hand has none.

## Look at an arrival

Click an arrival to read it. The page is labelled **Inbox preview · not yet filed**, and reading it there doesn't mark
it as read. Your browser's Back button returns to the inbox.

## Hold one back

**Hold** on an arrival keeps it out of the next filing run. The arrival then reads **On hold**, and **Release** makes
it eligible again. Use this for something you aren't ready to add, or don't want an AI program to read.

## Add a document yourself

Put a file in the `inbox` folder inside your library's folder. It appears in the list the next time you open the Inbox
page.

## File the arrivals

**You got mail** starts inbox processing. Even in the demo, the inbox can call a real AI provider available on your computer and may consume model usage. Open the inbox without starting a run if you only want to inspect the sample arrivals.

If no configured provider can classify an arrival, Reader reports the provider failure and retains the unresolved arrival for retry. The demo’s scripted chat voices are separate from inbox processing.

**Back to Library** at the lower left leaves Reader Admin.

## Related reference

[Inbox and You got mail](../web.md#inbox-and-you-got-mail) describes the page. [Deterministic inbox
runner](../inbox-runner.md) explains what a filing run does, and [optional connections](../../README.md#optional-connections)
lists the programs the librarian can use.
