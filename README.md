<div align="center">

# Threadback · 續線

**Capture a thought. Follow a branch. Pick up where you left off.**

讓每一次離開，都有回來的地方。

A local-first, portable workspace for notes, tasks, and interrupted work on Windows.

[![Windows build](https://github.com/ytingchou/threadback/actions/workflows/windows.yml/badge.svg)](https://github.com/ytingchou/threadback/actions/workflows/windows.yml)
[![Release](https://img.shields.io/github/v/release/ytingchou/threadback)](https://github.com/ytingchou/threadback/releases)
![Platform](https://img.shields.io/badge/platform-Windows%2011%20x64-0078D4)
![Portable](https://img.shields.io/badge/portable-no%20installation-315e48)

[Download](#download) · [Screenshots](#screenshots) · [Features](#features) · [Getting started](#getting-started) · [Keyboard shortcuts](#keyboard-shortcuts) · [Development](#development)

</div>

---

## Overview

Threadback is a desktop workspace for people who frequently switch between projects, investigate problems, write AI prompts, and handle unexpected interruptions.

It keeps your writing, next steps, and return points together so you can capture a new thought without losing your place. Everything stays on your device; no account, cloud service, or AI subscription is required.

## Screenshots

Screenshots of the running Qt application with a fictional local workspace (desktop rendering; Windows title bars and fonts may differ).

![Threadback workspace](docs/screenshots/workspace.png)

### Dark appearance and focus mode

The original redesign uses a quiet, three-pane workspace (navigation, notes, writing), native Qt widgets, restrained indigo accents, and lightweight custom-painted rows. Focus mode hides both navigation panes and centers the writing surface, without changing the active note.

| Dark appearance | Focus mode |
| --- | --- |
| ![Dark appearance](docs/screenshots/dark.png) | ![Focus mode](docs/screenshots/focus.png) |

### First-run walkthrough

![17-topic interactive walkthrough](docs/screenshots/onboarding.png)

<details>
<summary>View more screenshots — quick capture, interruption recovery, tasks, VS Code import and backup</summary>

| Quick capture | Resume interrupted work |
| --- | --- |
| ![Quick capture](docs/screenshots/capture.png) | ![Return point](docs/screenshots/return.png) |

| Tasks & reminders | VS Code unsaved tabs |
| --- | --- |
| ![Tasks and reminders](docs/screenshots/tasks.png) | ![Import unsaved VS Code tabs](docs/screenshots/vscode-import.png) |

| Resume center | Context stack |
| --- | --- |
| ![Resume center](docs/screenshots/resume.png) | ![Context stack](docs/screenshots/stack.png) |

| Thought parking | Branch timeline |
| --- | --- |
| ![Thought parking](docs/screenshots/parking.png) | ![Branch timeline](docs/screenshots/timeline.png) |

| Project workspace | Pinned work |
| --- | --- |
| ![Project workspace](docs/screenshots/project-workspace.png) | ![Pinned work](docs/screenshots/pinned.png) |

| Parking conditions | History search |
| --- | --- |
| ![Parking conditions](docs/screenshots/park-settings.png) | ![History search](docs/screenshots/history-search.png) |

| Command palette | Global hotkey settings |
| --- | --- |
| ![Command palette](docs/screenshots/command-palette.png) | ![Global hotkey settings](docs/screenshots/hotkey.png) |

![Backup and export](docs/screenshots/backup.png)

</details>

## Features

| Feature | Description |
| --- | --- |
| Guided onboarding | 17 illustrated topics covering the full P0 feature set; jump directly to any topic, skip, or reopen anytime. |
| Quick capture | Open a small writing window from anywhere and capture text without naming or classifying it first. |
| Interruption recovery | Turn a capture into a work item and return to the previous note, cursor, and scroll position. |
| Context stack | Jump to any saved return point without consuming the others. |
| Resume center | See last active work, pending return points, ready parked ideas and due tasks in one place. |
| Thought parking | Park work until a time, completion of another item, or activation of a project; also retrieve manually. |
| Project workspaces | Scope recent notes, search and tasks by project in the same local database; pin key notes. |
| Command palette | Ctrl+Shift+P to find actions quickly. |
| History and search | Trigram search (including Chinese and code), past revision search, tree, diff and restore. |
| Branching thoughts | Explore a separate approach and bring selected conclusions back to the original work. |
| VS Code import | Recover unsaved text backups across workspaces or import a live export; preview and select individual tabs. |
| Markdown workspace | Write, preview, search, and organize notes by project. |
| Tasks and reminders | Set independent due dates and reminder times, complete tasks, snooze reminders, or reopen the source note. |
| Context handoff | Create an editable Markdown context package for another conversation or AI tool. |
| Local persistence | Automatically save text and work position with SQLite; recover prior revisions and deleted notes. |
| Backup and restore | Export a consistent database backup or Markdown with metadata; restore to a new database. |
| Desktop experience | Native three-pane workspace, light/dark themes, focus mode, Markdown syntax accents, system tray and configurable global capture shortcut. |

## Download

**Supported target:** Windows 11 (64-bit). The portable package includes the executable and its runtime dependencies. No Python installation or administrator privileges are required.

### Option 1 — GitHub Releases

1. Open the [latest release](https://github.com/ytingchou/threadback/releases/latest).
2. Download the portable ZIP.
3. Extract the entire archive and run **Threadback.exe** in the extracted **Threadback** folder.

The executable must remain alongside its bundled dependencies.

### Option 2 — Clone a release tag

For networks where GitHub Release downloads are unavailable, the same portable ZIP is stored directly in each released Git tag as an ordinary Git file (not Git LFS).

Example for v0.3.0:

~~~powershell
git clone --depth 1 --branch v0.3.0 https://github.com/ytingchou/threadback.git threadback-v0.3.0
cd threadback-v0.3.0
Expand-Archive -Path release/Threadback-portable-win-x64.zip -DestinationPath portable
.\portable\Threadback\Threadback.exe
~~~

The SHA-256 checksum is included in **release/Threadback-portable-win-x64.sha256**. Inspect the checksum and compare it with:

~~~powershell
Get-FileHash release/Threadback-portable-win-x64.zip -Algorithm SHA256
~~~

### Option 3 — CI builds

Development snapshots are available from successful [Windows portable build](https://github.com/ytingchou/threadback/actions/workflows/windows.yml) runs as the **Threadback-portable-win-x64** artifact. Extract the downloaded artifact and its inner ZIP.

## Getting started

A new, empty workspace displays the 17-topic **新手引導** on first launch. Skip or finish to start writing immediately; reopen it anytime using the sidebar button or Ctrl+Shift+P → 新手引導. Use the topic dropdown to jump directly to any feature, especially after an upgrade. Existing users are not forced through onboarding again. Existing workspaces are migrated automatically to schema 2; the resume center opens on launch by default (can be disabled). The screenshots use sample data only; the guide does not create any notes.

1. **Write:** Open Threadback and start typing. A title and project are optional.
2. **Capture:** Press Ctrl+Alt+Space (if available) to open a quick-capture window. Write or paste an idea.
3. **Handle an interruption:** Select **現在處理** to work on the captured idea while leaving a return point.
4. **Resume:** Select **回去接著做** to return to the previous work.
5. **Explore:** Use **試另一條路** to create a branch, then **帶回結論** to bring selected findings back.
6. **Create a task:** Write a Markdown checkbox or use **設為待辦**, then open the task dialog to set dates and reminders.

~~~markdown
# API investigation

- Compare the execution plans.
- [ ] Collect the query trace
- [ ] Verify the proposed fix
~~~

### Explore the complete walkthrough

The topic selector includes the following lessons; no example notes are inserted into your database.

| Topics | Contents |
| --- | --- |
| 1–4 | Resume center, Markdown workspace, quick capture, interruption recovery |
| 5–7 | Arbitrary return points, all four parking conditions, retrieving parked thoughts |
| 8–9 | Project workspaces, pinned items, completion/reopen |
| 10–11 | Branch timeline, version diff/restore, current and historical text search |
| 12–13 | Command palette, configurable Windows global capture hotkey and single-instance behavior |
| 14–17 | Focus mode, theme switching, due dates/reminders, VS Code import, verified backup/restore |

## Import unsaved VS Code tabs

Open **匯入 VS Code 分頁** in the sidebar.

- **Backup mode (no extension):** Threadback scans the standard VS Code, Insiders, and Code OSS Hot Exit backup folders on Windows. For portable or custom installations, select the Backups folder, user-data folder, or portable VS Code root. Backups can contain old workspaces or omit the latest in-memory changes, so preview before importing.
- **Live mode (optional extension):** Install the included `threadback-vscode-drafts.vsix` from the extracted Threadback folder using VS Code's **Extensions: Install from VSIX...** command. Run **Threadback: Export Unsaved Tabs** in the Command Palette and save the JSON locally. In Threadback, select **開啟即時匯出 JSON**. This exports dirty and untitled text tabs across all tab groups in the current VS Code window; repeat in other windows. Notebooks and custom editors are not supported.
- Preview, select and import. Notes appear under **VS Code 匯入**. Identical snapshots from the same source are skipped, changed snapshots create new notes, and no existing notes or VS Code files are overwritten. Backup and live-export identities are separate, so switching between modes may produce duplicate notes.
- The importer holds up to 16 MiB per backup/text tab and 100 MiB per scan/export. Unreadable, unsupported or changing files are reported rather than silently truncated. Live export JSON is plaintext: keep it private.
- No VS Code data is uploaded. Installing the extension is optional and subject to your organization's extension policy.

## Keyboard shortcuts

| Shortcut | Action |
| --- | --- |
| Ctrl + Alt + Space | Global quick capture (Windows, if available) |
| Ctrl + Shift + P | Command palette |
| Ctrl + Shift + F | Toggle focus mode |
| Ctrl + N | Quick capture |
| Ctrl + K | Focus search |
| Ctrl + Alt + Left | Return to the previous interruption point |
| Ctrl + Shift + B | Create a thought branch |
| Ctrl + Shift + T | Convert current line into a task |
| Ctrl + S | Save immediately |
| Ctrl + Enter | Finish a quick capture |
| Esc | Close quick capture while retaining its draft |

## Data and privacy

Threadback stores its data locally in **data/threadback.db**, next to the executable. SQLite WAL with FULL synchronization protects successfully committed changes. Text is saved automatically after a short interval; input not yet committed may be lost if the process is forcibly terminated.

- A second instance using the same database activates the existing window. The global capture shortcut is configurable from the command palette. Closing the window hides it to the system tray when available. Use **完全退出** to exit completely.
- Reminders are checked while the app is running. Overdue reminders are checked on the next launch; notifications are best effort.
- Automatic daily backups retain seven snapshots. Backups are checked for SQLite integrity and SHA-256 before publication; restores verify the archive again. Old revisions are losslessly compressed in background batches without deleting branch history.
- Use **備份與資料** to export a complete database backup, export Markdown and metadata, or restore to a new database.
- Backups are not encrypted. Move or copy the entire portable directory only after exiting the application.

To open a restored database:

~~~powershell
.\Threadback.exe --data "D:\path\restored.db"
~~~

## Development

### Tech stack

- Python 3.12
- PySide6 / Qt Widgets
- SQLite
- PyInstaller (portable packaging)

The desktop UI uses Qt Widgets without an embedded web engine.

### Run from source

~~~powershell
git clone https://github.com/ytingchou/threadback.git
cd threadback
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
~~~

### Run tests

~~~powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
~~~

### Benchmark

Run `python scripts/benchmark.py --count 10000` for a synthetic offscreen Qt/SQLite workload. Windows CI stores results in the `Threadback-benchmark` artifact. Measures workspace open, p95 switch/search latency, working-set memory and short tray-idle CPU. These are not a cold-start or long-duration company VM benchmark.

### Regenerate screenshots

Run `python scripts/capture_screenshots.py` from the repository root. It creates a temporary demo workspace and captures the real Qt widgets; it never opens your normal database. Pillow is optional for PNG compression.

### Project structure

~~~text
threadback/
├── main.py                     # Desktop entry point
├── threadback/
│   ├── __init__.py             # Application version
│   ├── store.py                # SQLite storage, history, tasks and backups
│   ├── ui.py                   # Qt desktop interface
│   ├── design.py               # Native visual system, icons, list delegates and Markdown accents
│   ├── onboarding.py           # First-run walkthrough
│   └── vscode_import.py        # Read-only VS Code recovery and export parser
├── tests/                      # Storage and UI tests
├── vscode-extension/           # Optional live unsaved-tab exporter
├── docs/screenshots/           # Actual UI captures, bundled for the guide
├── scripts/capture_screenshots.py # Reproduce captures with a temporary demo workspace
├── requirements.txt
└── .github/
    ├── release-version          # Requested release version
    └── workflows/
        ├── windows.yml         # Build, test and package
        └── release.yml         # Publish binary tag and GitHub Release
~~~

## Release process

The main branch contains source code. Released tags contain the source plus the portable package and its SHA-256 checksum under **release/**.

Before releasing a user-facing feature, update the illustrated onboarding topics in `threadback/onboarding.py`, regenerate its actual UI screenshots with `scripts/capture_screenshots.py`, and update the README. The UI and packaged smoke tests check that every tutorial image is available.

To publish a new version, update **threadback/__init__.py** and **.github/release-version** together on main. The release workflow:

1. Runs the automated tests on Windows.
2. Builds the portable executable and runs a packaged smoke test.
3. Creates the portable ZIP and checksum.
4. Commits the binary and creates an immutable version tag.
5. Verifies the binary through a fresh clone of that tag.
6. Publishes the same ZIP and checksum as GitHub Release assets.

Existing release tags are never overwritten. A manual retry for a missing release must use the original release source commit.

## Roadmap

Threadback is an early preview. Areas planned for further development include:

- [ ] Managed images and attachments
- [ ] Stable task anchors across text edits
- [ ] Richer external context packages and application navigation
- [ ] Accessibility, DPI and extended Windows VM soak testing
- [ ] Signed Windows builds

The current release supports text-based workflows. Synthetic 10,000-note benchmarks are automated; real company VM and long-running performance remain to be validated. External application state, such as VS Code sessions, is not restored. The unsigned executable may be subject to your organization's execution policy.

## Feedback

Use [GitHub Issues](https://github.com/ytingchou/threadback/issues) to report bugs or suggest improvements. Please include the application version, Windows version, and steps to reproduce. Do not attach private workspace databases or confidential notes.

## License

Source is provided for the repository owner's use and review. No open-source license has been granted yet. Third-party dependencies retain their applicable license terms; review redistribution requirements before broader distribution.

