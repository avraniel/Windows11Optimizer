<div align="center">

# Windows 11 Optimizer Pro

**A desktop utility for managing Windows settings, startup, privacy and cleanup.**

![Platform](https://img.shields.io/badge/Platform-Windows%2011-2563EB?style=for-the-badge)

[Releases](https://github.com/avraniel/Windows11Optimizer/releases) · [Issues](https://github.com/avraniel/Windows11Optimizer/issues)

</div>

---

## Features

- System settings and performance options
- Power plan and visual settings
- Privacy and telemetry settings
- Disk cleanup

## Run from source

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe win11_optimizer_pro.py
```

## Safety first

Create a restore point and back up important data before modifying system settings. Review each action individually; avoid blindly applying every optimization. Some actions may require administrator privileges. Performance improvements and successful rollback are not guaranteed.

Full optimization previews temporary and update cache cleanup, DNS flushing, DiagTrack and SysMain changes, and High Performance. Most of those steps cannot be undone by this app. The registry export covers HKEY_LOCAL_MACHINE only.

## Tests

Run `python -m unittest -v` on Windows with the dependencies installed. The tests simulate system commands and use a temporary directory for cleanup checks.

## License

See [LICENSE.txt](LICENSE.txt).


## Modern dashboard (review branch)

The black/crimson dashboard has live CPU, RAM and system-drive usage, an
individual-action checklist, a quick-action panel, and session activity with
a persistent log. The system-status tile indicates live monitoring, not a
health score or malware scan. The Startup page opens native Windows Settings.

- Safe Mode starts enabled every launch; only low-risk and reversible actions
  are eligible. Recommended selects DNS flushing only; All selects eligible
  actions for the current page. No unattended optimizations run.
- Preview is read-only. Running a selection requires a separate explicit
  confirmation of the exact action plan and administrator privileges.
- Every non-low-risk plan requires a newly verified Windows restore point.
  If System Protection is disabled or Windows refuses a new point (including
  restore-point frequency limits), the plan stops without applying changes.
  The app does not change System Protection configuration.
- Advanced actions and irreversible cleanup/Appx removal require Safe Mode
  to be turned off first. App removal is allowlisted, current-user only, and
  opt-in per package. A failed operation stops the remaining plan and reports
  completed items; a partially applied failed step may need manual recovery.
- Undo is session-only and limited to exact registry values and the previously
  active power plan. It refuses to overwrite a value changed externally.
  It cannot restore files, apps, service settings, or installed tools.
  Restore points are not file backups, and HKLM exports are not full backups.

### Review before merging

Run `python -m unittest -v` on Windows with Python 3.10+ and Tk installed.
The widget smoke tests require a desktop display. The unit tests mock Windows
commands; no live system mutations are needed for testing. For manual review,
use a disposable Windows 11 VM with a snapshot: check the layout at 100% and
150% scaling, review navigation and previews without admin rights, verify
Safe Mode blocking, test a restore-point failure, then exercise individual
actions and session undo against known baseline settings. Review activity
and confirm that no unexpected change occurred. Do not rely on the app as
a replacement for a separate system/data backup.
