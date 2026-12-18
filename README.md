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

Full optimization deletes temporary and update cache files, flushes DNS, disables DiagTrack and SysMain, and attempts to activate High Performance. Undo cannot reverse those steps. The registry export covers HKEY_LOCAL_MACHINE only.

## Tests

Run `python -m unittest -v` on Windows with the dependencies installed. The tests simulate system commands and use a temporary directory for cleanup checks.

## License

See [LICENSE.txt](LICENSE.txt).

