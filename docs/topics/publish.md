# Publish

## Overview

Publish uploads documents into your private vault and files them, showing each step. Publishing here means filing. Nothing on this page makes a document public.

## Choose files

Drop files on the page or choose them. The first file is the main document, and the rest are its attachments. An upload has at most 64 files, 32 MB per file and 64 MB in total. The page suggests a title from the first file's name.

## Who can read it

Each upload picks a level, and the page shows what it means before you send it.

Normal is the initial default. Choose a level and select **Use this choice as the default** to save Normal or No cloud models for future uploads.

- **No cloud models** is optional. Only a local model reads the document. The document and its logged excerpts are still committed and pushed with your vault.
- **Normal** lets Codex, Claude Code, agy or a local model read excerpts, in that order.
- **This machine only** encrypts the document with a passphrase only you know. It never joins your vault or leaves this machine, and no model, voice or search can find it through Reader. It works only in a browser on the computer that holds your library, at its local address such as `http://127.0.0.1:8766/#admin/publish`. A Tailscale address, even on that computer, shows a note instead of this option.

## Progress

Publish asks Reader to file this upload. When automatic filing has already picked it up, Publish follows that run. The page lists each model it tries and why it moved on. Keep the page open to follow this upload.

- **Filed** means the run finished with a verified commit and Reader found the intact delivery in the library. Moving the files can happen while the page still shows **Filing**.
- **Not filed** means it stays safely in the inbox with its receipt, and the page says why. For example, a No cloud models upload waits if no local model can answer. Retry from the [Inbox](#admin/inbox) page, which files everything waiting.
- **Upload unconfirmed** means Reader may have received the files even though the browser could not confirm delivery. Check [Inbox](#admin/inbox) and the library before uploading again. For **This machine only**, check [Encrypted](#admin/encrypted) instead.
- **Filing unconfirmed** means Reader could not verify the outcome. The browser may have lost the start response, a newer run may have taken over, or filing may have stopped after moving the files. Select **Check Inbox** and review the run details before uploading again.

## On this machine only

The first use installs a small pinned tool and asks you to choose a passphrase. **There is no recovery:** if you lose it, these files are gone, and nothing backs them up.

Once unlocked, you can open, download or delete these documents here or on the [Encrypted](#admin/encrypted) page. They open in the regular reader, but without search, highlights, bookmarks, reading history, art or chat, because those would save readable text in your vault. Opening one on screen doesn't lock it again when storage locks, so close it when you're done. They stay unlocked in this browser until you press **Lock**, Reader restarts, or 15 minutes pass without use. Deleting removes a document from encrypted storage, but it doesn't securely erase the disk.

While it's unlocked, you can also select deliveries waiting in the inbox and press **Encrypt selected** instead of filing them. Each inbox copy is removed once its encrypted copy has been checked. If one fails, the batch stops there and says which, and the rest stay selected.

This protects Reader's copy. The original file you uploaded stays wherever it was, and agents running as you can still read that copy, so remove it if it matters.

## Delivery tokens

A token lets another machine or agent send documents to your inbox over HTTPS. It can't read your library or start filing, so what it sends waits until you file it. Each token gets 200 uploads and 512 MB a day. Create one here, copy it right away because it's shown only once, and revoke it when it's no longer needed.

## Access

The page is available to a browser on this machine and to approved Tailscale logins, the same as every other Reader Admin action. Other machines and agents can deliver over SSH or with a delivery token.
