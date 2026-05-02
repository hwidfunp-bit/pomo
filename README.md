# pomo

Minimalist pomodoro timer for the terminal. Logs every session to a local SQLite database, then lets you slice the data by day or by task with a tiny ASCII bar chart.

No accounts, no cloud, no telemetry — just `~/.local/share/pomo/pomo.db`.

## Install

```bash
git clone https://github.com/hwidfunp-bit/pomo.git
cd pomo
pip install -e .

# or, with dev tooling:
pip install -e '.[dev]'
```

Requires Python 3.10+.

## Usage

```bash
# Start a 25-minute pomodoro tagged "write tests".
pomo start write tests

# Custom duration.
pomo start "deep work" -d 50

# Just record the start and exit (e.g. when you trust your own clock).
pomo start "reading" --no-wait

# Mark the running session as done / cancel it.
pomo done
pomo cancel

# Show what's currently running.
pomo current

# Recent sessions.
pomo log -n 10

# Daily counts + top tasks for the last 14 days.
pomo stats --days 14

# All-time top tasks by focused time.
pomo tasks

# Where's the database?
pomo path
```

### Example output

```
$ pomo stats --days 7
last 7 days: 18 pomodoros · 7:30:00 focused
2026-04-26  ████████████                    3
2026-04-27  ████████                        2
2026-04-28  ████████████████                4
2026-04-29  ████                            1
2026-04-30  ████████████████████            5
2026-05-01  ████████                        2
2026-05-02  ████                            1

         top tasks
┏━━━━━━━━━━━━━━┳━━━━━━━┳━━━━━━━━━┓
┃ task         ┃ count ┃ focused ┃
┡━━━━━━━━━━━━━━╇━━━━━━━╇━━━━━━━━━┩
│ write tests  │ 6     │ 2:30:00 │
│ deep work    │ 4     │ 3:20:00 │
│ reading      │ 5     │ 1:15:00 │
│ (untagged)   │ 3     │ 0:25:00 │
└──────────────┴───────┴─────────┘
```

## Storage

`pomo` stores everything in a single SQLite file:

| Env var          | Default                                   |
|------------------|--------------------------------------------|
| `POMO_HOME`      | _(unset)_                                  |
| `XDG_DATA_HOME`  | `~/.local/share/pomo` on POSIX, `%APPDATA%/pomo` on Windows |

Setting `POMO_HOME` overrides everything, which is handy for syncing the DB into Dropbox / Syncthing / a dotfiles repo. The schema is tiny and stable — `sqlite3 $(pomo path)` is fully supported.

## Development

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e '.[dev]'

ruff check .
pytest -q
```
