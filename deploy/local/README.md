OpenDuet, portable for Windows
==============================

This folder runs OpenDuet on one Windows PC with nothing installed. It needs
no Docker, no installer and no administrator rights.

What's inside
-------------

- OpenDuet.exe opens OpenDuet in its own window. It starts everything below
  and stops it again when you close the window.
- bin\bun.exe runs the OpenDuet service and the web page.
- bin\posix holds Git for Windows' bash, git and the usual command-line tools.
  Claude Code runs its commands with them.
- python\ is a full portable Python 3.12 with pip. It has the libraries for
  Office files, PDFs and charts: openpyxl, xlsxwriter, python-docx,
  python-pptx, pandas, matplotlib, pypdf, pdfplumber, pymupdf, reportlab,
  pillow, extract-msg and pywin32.
- node\ is a portable Node.js with docx, pptxgenjs, exceljs and pdf-lib.
- tools\ holds the read-only Outlook reader.
- hermes-src\ is the pinned Hermes engine (only used with an API key).
- node_modules\ holds the JavaScript packages, including a portable
  PostgreSQL from npm.
- Claude Code is not in the folder. The app's Install button downloads
  Anthropic's own copy into data\claude.
- data\ is created on the first start. It holds your database, files, keys,
  settings, Claude Code and its sign-in.

Starting it
-----------

1. Unzip the folder somewhere whose path has no spaces, such as C:\OpenDuet.
   Your user folder works too if your user name has no spaces.
2. Double-click OpenDuet.exe. A window shows "Starting OpenDuet"; the first
   start takes a minute. OpenDuet then opens, already signed in. There is no
   OpenDuet password: the window signs you in by itself each time.
   (Start-OpenDuet.cmd does the same in your normal browser.)
3. Replies come from Claude Code, signed in with your own Claude account
   (Pro, Max or a work plan). The first time, a line at the top of the app
   says Claude Code isn't set up. Click Set up, then:
   - Install Claude Code. This downloads Anthropic's own Claude Code into
     this folder and checks it against Anthropic's published checksum. It
     needs no administrator rights.
   - Sign in to Claude Code. A window opens running Claude Code's own
     sign-in, and your browser shows Claude's sign-in page. OpenDuet never
     sees your password or token; Claude Code keeps the sign-in itself.
   Once both steps show a tick, start a chat. Settings, Models lets you
   pick Opus, Sonnet or Haiku.

To stop OpenDuet, close its window.

Using an API key instead
------------------------

Open data\settings.env in Notepad, change OPENDUET_RUNTIME_ADAPTER=claude-code
to OPENDUET_RUNTIME_ADAPTER=hermes, and add a key such as
ANTHROPIC_API_KEY=... from console.anthropic.com. Save, close the OpenDuet
window and start it again.

What the agent can do on this PC
--------------------------------

The agent's computer is this PC. There is no container around it.

- With Claude Code, each chat works in its own folder under data\work\.
  Claude Code may change files there and run commands without asking.
  Anything outside that folder, and every read of your Outlook, asks you in
  the chat first: Allow once, Always allow for this chat, or Deny. To let it
  work in more folders without asking, list them in OPENDUET_CLAUDE_ADD_DIRS
  in data\settings.env, separated by ;.
- Outlook is read only. Claude can list, search and read mail and calendar
  items and save attachments into the chat's folder. It cannot send, reply,
  move, delete or change anything. Set OPENDUET_OUTLOOK=off in
  data\settings.env to remove it.
- Commands and Python run as your Windows user, so they can read and change
  anything you can. Each space gets its own folder in data\computer\, and
  that is where the agent starts.
- The agent sees your screen and can use the mouse and keyboard through the
  computer tools. It opens web pages in your normal browser. To keep it to
  commands only, set OPENDUET_LOCAL_SCREEN=off in data\settings.env.
- There is no separate browser worker.

Everything runs on 127.0.0.1, so other machines on the network can't reach
it.

Memory and thinking
-------------------

- OpenDuet learns from your chats as you work: who you work with, your
  rules and preferences. It reads each finished chat with your own Claude
  Code on the quickest model (Haiku), with no tools, so it uses a little of
  your Claude plan. See and edit what it saved under More, Memory. To stop
  it, set OPENDUET_CLAUDE_SIDE_CALLS=off in data\settings.env.
- While Claude thinks, a Thinking row shows its reasoning summary as it is
  written. It folds to Thought when Claude moves on; click it to read again.
- Voice, calls, texts and the company map are hidden: they need services
  this folder has no keys for.

Moving or backing up
--------------------

Copy the whole folder, data\ included, while OpenDuet is stopped. The keys
in data\keys.json unlock your saved connections, so keep that file with the
rest.
