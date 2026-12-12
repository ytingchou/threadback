# 續線 Threadback — v0.1.0 preview

Windows 11 x64 portable, local-first context scratchpad. **讓每一次離開，都有回來的地方。**

## Get the portable build

Open [Actions](https://github.com/ytingchou/threadback/actions), choose a successful **Windows portable build** run, and download its `Threadback-portable-win-x64` artifact. Extract the outer artifact and the inner ZIP, then run `Threadback/Threadback.exe`. Keep the entire folder together. No Python installation or administrator permission is required by the packaged app. The Windows build and memory targets must still be validated on a real Windows 11 machine.

## Download through Git clone (restricted networks)

```powershell
git clone --depth 1 --branch v0.1.0 https://github.com/ytingchou/threadback.git threadback-v0.1.0
cd threadback-v0.1.0
Expand-Archive -Path release/Threadback-portable-win-x64.zip -DestinationPath portable
.\portable\Threadback\Threadback.exe
```

Each release tag contains the actual portable ZIP and SHA-256 checksum as normal Git blobs, not Git LFS pointers. The main branch stays source-only. GitHub Releases carry the same files. To publish a new version, update `threadback/__init__.py` and `.github/release-version` together on main; the Release workflow builds, tests, creates a binary commit, pushes an immutable version tag, verifies a fresh clone, then publishes the release. Manual reruns use the version file; existing tags are never overwritten.

## Workflow

- Start typing directly; no title required. Every confirmed edit starts a 250 ms save timer. SQLite WAL + FULL synchronization stores committed text locally. The last uncommitted input may be lost during a forced shutdown.
- **先放這裡** (`Ctrl+Alt+Space` globally on Windows if available): jot down text; Ctrl+Enter finishes the capture; Esc retains the draft. **現在處理** turns the same capture into work and leaves a return point.
- **試另一條路** creates independent text with a source revision; **帶回結論** appends chosen results without replacing the original.
- **回去接著做** restores the saved item and cursor/scroll. Ordinary search navigation does not create interruption frames.
- `- [ ] task` creates a task. The task dialog supports independent due date and reminder time, completion, ten-minute snooze, and return to source. Times are shown in the operating system's local timezone. The app checks reminders every 15 seconds and summarizes overdue reminders on startup. Notifications are best effort; nothing runs when the app is fully exited or the computer is off.
- Markdown edit/preview, search, project field, editable Markdown handoff, version recovery, recycle bin, light/dark theme.
- **備份與資料**: consistent database ZIP, Markdown + metadata export, restore to a new DB. To open a restored DB, fully exit and launch `Threadback.exe --data "D:\path\restored.db"`. Automatic daily backups (when app is running, enabled by default) keep seven daily snapshots in the database directory. Backups are not encrypted.
- Close hides to system tray if available; tray menu has 完全退出. Data defaults to `data/threadback.db` adjacent to the executable, never a cloud service. Move the entire folder only after completely exiting. The portable release may be unsigned and subject to your company's execution policy.

## Development

Python 3.12 + PySide6 Essentials (Qt Widgets), SQLite, PyInstaller. This runnable preview uses Python rather than the original C++ proposal to validate the interaction loop; memory and latency are not yet measured on Windows. No web engine or AI service is embedded.

```sh
python -m pip install -r requirements.txt
python main.py
python -m unittest discover -s tests -v
```

## Scope and known gaps

This is the first working preview, not full v0.2 acceptance. The current version supports text only; managed image/attachment storage, background version compaction, startup shortcut, FTS indexing, richer task anchors/timezone handling, task reminder persistence after edits to task wording, multi-select context packs, detailed navigation history, single-instance wake-up, accessibility and DPI audit, power-cut tests, signed builds and memory benchmarks are planned. The UI is native Qt and follows the initial design direction, but further interaction refinement is needed. No external VS Code state is restored. No internal company data is bundled.

## License

Source is provided for the repository owner's use and review; no open-source license has been granted yet. Qt/PySide distribution retains its applicable third-party license terms. Review dependency redistribution requirements before broader distribution.
