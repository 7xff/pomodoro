# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## How to run

```bash
# Directly with Python (zero dependencies, tkinter is built-in)
python3 pomodoro.py

# Or double-click pomodoro.command in Finder
```

## Architecture

Single-file tkinter desktop Pomodoro timer for macOS. No external dependencies — uses only Python standard library (`tkinter`, `json`, `subprocess`, `threading`).

### State machine

The app has two orthogonal state axes:

- **Phase** (`self.phase`): `WORK` → `SHORT_BREAK` | `LONG_BREAK` → `WORK` → …
  - After every `sessions_before_long` work sessions, a long break triggers instead of a short break.
- **Run state** (`self.state`): `IDLE` → `RUNNING` → `PAUSED` → `RUNNING` → … → `IDLE`

Transitions happen via `switch_phase()` (called on timer finish or skip) and `toggle_start_pause()` (user-initiated).

### Timer mechanism

Uses tkinter's `after(1000, callback)` for the 1-second tick loop (`tick()`). Not a background thread — relies on tkinter's main event loop. This means timer precision degrades slightly if the main thread is blocked.

### Config persistence

Config stored as JSON at `~/.pomodoro/config.json`. Managed by `load_config()` (reads on startup, merges with `DEFAULT_CONFIG`) and `save_config()` (writes on setting change and window close). Settings include session durations, UI preferences, and auto-start behavior.

### macOS integration

- Notifications: `osascript display notification` via `subprocess` in a daemon thread (non-blocking)
- Sound: `afplay /System/Library/Sounds/Glass.aiff` with `osascript beep` fallback
- The `pomodoro.command` shell script is a Finder-clickable launcher

### UI structure (top to bottom)

Title → Phase label → Canvas-based circular progress ring with central time display → Tomato counter (🍅 emoji per completed session) → Start/Pause, Reset, Skip buttons → Always-on-top and Sound toggles → Keyboard shortcuts hint

Keyboard shortcuts: `Space` = start/pause, `R` = reset, `S` = skip
