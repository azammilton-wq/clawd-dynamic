OpenDuet, portable for Windows
==============================

This folder runs OpenDuet on one Windows PC with nothing installed. It needs
no Docker, no installer and no administrator rights.

What's inside
-------------

- bin\bun.exe runs the OpenDuet service and the web page.
- Claude Code is not in the folder. The app installs it for you with
  Anthropic's installer, or uses the one you already have.
- bin\posix holds the shell (sh) and basic tools the agent's commands run with. They come from Git for Windows.
- python\ is a portable Python 3.12. It holds the API-key engine's packages,
  plus pandas and openpyxl for spreadsheets.
- hermes-src\ is the pinned Hermes engine.
- node_modules\ holds the JavaScript packages, including a portable
  PostgreSQL from npm.
- data\ is created on the first start. It holds your database, files, keys
  and settings.

Starting it
-----------

1. Unzip the folder somewhere whose path has no spaces, such as C:\OpenDuet.
   Your user folder works too if your user name has no spaces.
2. Double-click Start-OpenDuet.cmd. A window opens, and once OpenDuet is
   ready your browser opens at http://localhost:3101.
3. Replies come from Claude Code, signed in with your own Claude account
   (Pro, Max or a work plan). If Claude Code isn't on this PC yet, a line at
   the top of the app says so. Click Set up, then:
   - Install Claude Code. This runs Anthropic's own installer for your
     Windows user. It needs no administrator rights.
   - Sign in to Claude Code. A window opens running Claude Code's own
     sign-in, and your browser shows Claude's sign-in page. OpenDuet never
     sees your password or token; Claude Code keeps the sign-in itself.
   Once both steps show a tick, start a chat.

   If you already use Claude Code here, OpenDuet finds it and skips both.

To stop OpenDuet, close its window.

Using an API key instead
------------------------

Open data\settings.env in Notepad, change OPENDUET_RUNTIME_ADAPTER=claude-code
to OPENDUET_RUNTIME_ADAPTER=hermes, and add a key such as
ANTHROPIC_API_KEY=... from console.anthropic.com. Save, close the OpenDuet
window and start it again.

To stop OpenDuet, close its window.

What the agent can do on this PC
--------------------------------

The agent's computer is this PC. There is no container around it.

- With Claude Code, each chat works in its own folder under data\work\.
  Claude Code may change files there and run commands without asking. Any
  step that would need its permission prompt is refused, since nobody is at
  the prompt. To let it work in more folders, list them in
  OPENDUET_CLAUDE_ADD_DIRS in data\settings.env, separated by ;.

- Commands and Python run as your Windows user, so they can read and change
  anything you can. Each space gets its own folder in data\computer\, and
  that is where the agent starts.
- The agent sees your screen and can use the mouse and keyboard through the
  computer tools. It opens web pages in your normal browser. To keep it to
  commands only, set OPENDUET_LOCAL_SCREEN=off in data\settings.env.
- There is no separate browser worker.

Everything runs on 127.0.0.1, so other machines on the network can't reach
it.

Moving or backing up
--------------------

Copy the whole folder, data\ included, while OpenDuet is stopped. The keys
in data\keys.json unlock your saved connections, so keep that file with the
rest.
