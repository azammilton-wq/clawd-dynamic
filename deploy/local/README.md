OpenDuet, portable for Windows
==============================

This folder runs OpenDuet on one Windows PC with nothing installed. It needs
no Docker, no installer and no administrator rights.

What's inside
-------------

- bin\bun.exe runs the OpenDuet service and the web page.
- bin\posix holds the shell (sh) and basic tools the agent's commands run with. They come from Git for Windows.
- python\ is a portable Python 3.12. It holds the Hermes engine's packages,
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
3. On the first start, open data\settings.env in Notepad and add a model key.
   For Claude, that is an Anthropic API key from console.anthropic.com
   (ANTHROPIC_API_KEY=...). Save the file, close the OpenDuet window and
   start it again. You can also add a key in the app under Settings, Models.

To stop OpenDuet, close its window.

What the agent can do on this PC
--------------------------------

The agent's computer is this PC. There is no container around it.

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
