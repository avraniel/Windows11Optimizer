"""
Windows 11 Optimizer & Productivity Suite Pro
A comprehensive system optimization and maintenance tool with modern GUI

Author: avraniel
Version: 3.0 (Dashboard preview)
Date: 2026-03-03
"""

import os
import subprocess
import shutil
import stat
import ctypes
import sys
import logging
import re
import uuid
from datetime import datetime
from pathlib import Path
from typing import Optional, Tuple, Callable, List, Dict, Any

# --- Library Check ---
try:
    import psutil
except ImportError:
    print("ERROR: 'psutil' library not found.")
    print("Please run: pip install psutil")
    sys.exit()

# --- Settings for the Modern GUI ---



class Logger:
    """Centralized logging system"""
    
    def __init__(self, log_file: Optional[str] = None):
        self.log_file = log_file or str(Path.home() / "Win11Optimizer_Logs" / "optimizer.log")
        Path(self.log_file).parent.mkdir(parents=True, exist_ok=True)
        self.callbacks = []
        
        # Setup file logging
        logging.basicConfig(
            filename=self.log_file,
            encoding="utf-8",
            level=logging.INFO,
            format='%(asctime)s - %(levelname)s - %(message)s'
        )
    
    def add_callback(self, callback: Callable[[str], None]):
        """Add callback for log messages (e.g., GUI update)"""
        self.callbacks.append(callback)
    
    def info(self, message: str):
        """Log info message"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        log_entry = f"[{timestamp}] {message}"
        print(log_entry)
        logging.info(message)
        for callback in self.callbacks:
            try:
                callback(log_entry)
            except Exception:
                pass


class OptimizationEngine:
    """Separate logic from UI for better maintainability"""
    
    def __init__(self, logger: Logger):
        self.logger = logger
        self.undo_stack: List[Dict[str, Any]] = []
        self.backup_dir = Path.home() / "Win11Optimizer_Backups"
        self.backup_dir.mkdir(exist_ok=True)
        self.is_admin = self.check_admin()
        
    def check_admin(self) -> bool:
        """Check if running with admin privileges"""
        try:
            return ctypes.windll.shell32.IsUserAnAdmin()
        except Exception as e:
            self.logger.info(f"❌ Admin check failed: {e}")
            return False
    
    def log(self, message: str):
        """Log message through logger"""
        self.logger.info(message)
    
    def run_elevated_command(
        self,
        cmd,
        use_shell: bool = False,
        timeout: int = 30
    ) -> Tuple[bool, Optional[subprocess.CompletedProcess]]:
        """Run command with proper error handling and timeout"""
        
        if not self.is_admin:
            self.log("❌ Admin privileges required for this operation")
            return False, None
        
        try:
            if use_shell and isinstance(cmd, list):
                cmd = " ".join(cmd)
            
            result = subprocess.run(
                cmd,
                shell=use_shell,
                capture_output=True,
                text=True,
                timeout=timeout,
                encoding='utf-8',
                errors='ignore'
            )
            
            if result.returncode != 0 and result.stderr:
                self.log(f"   ⚠️ Warning: {result.stderr[:150]}")
            return result.returncode == 0, result
            
        except subprocess.TimeoutExpired:
            self.log(f"   ❌ Command timed out after {timeout}s")
            return False, None
        except Exception as e:
            self.log(f"   ❌ Error: {str(e)}")
            return False, None
    
    def backup_registry_key(self, key_path: str, description: str) -> Optional[str]:
        """Export registry key before modification"""
        try:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
            safe_desc = "".join(
                c for c in description if c.isalnum() or c in (' ', '-', '_')
            ).rstrip()
            backup_file = self.backup_dir / f"{safe_desc}_{timestamp}.reg"
            
            success, _ = self.run_elevated_command(
                ["reg", "export", key_path, str(backup_file), "/y"],
                use_shell=False
            )
            
            if success and backup_file.is_file() and backup_file.stat().st_size > 0:
                self.log(f"   💾 Backup created: {backup_file.name}")
                return str(backup_file)
            else:
                self.log(f"   ⚠️ Backup failed for {key_path}")
                return None
                
        except Exception as e:
            self.log(f"   ❌ Backup error: {e}")
            return None
    
    def safe_reg_add(
        self,
        key: str,
        value_name: Optional[str] = None,
        value_data: Optional[str] = None,
        value_type: str = "REG_SZ",
        backup_desc: Optional[str] = None
    ) -> bool:
        """Safe registry modification with backup"""
        try:
            if backup_desc and not self.backup_registry_key(key, backup_desc):
                self.log("Registry backup failed; change blocked.")
                return False
            
            cmd = ["reg", "add", key, "/f"]
            
            if value_name:
                cmd.extend(["/v", value_name])
            if value_data is not None:
                cmd.extend(["/d", str(value_data)])
            if value_type:
                cmd.extend(["/t", value_type])
            
            success, _ = self.run_elevated_command(cmd, use_shell=False)
            return success
            
        except Exception as e:
            self.log(f"   ❌ Registry modification error: {e}")
            return False
    
    def safe_reg_delete(self, key: str, value_name: Optional[str] = None) -> bool:
        """Safely delete registry key or value"""
        try:
            cmd = ["reg", "delete", key, "/f"]
            
            if value_name:
                cmd.extend(["/v", value_name])
            
            success, _ = self.run_elevated_command(cmd, use_shell=False)
            return success
            
        except Exception as e:
            self.log(f"   ❌ Registry deletion error: {e}")
            return False
    
    def check_winget(self) -> bool:
        """Verify winget is available"""
        success, _ = self.run_elevated_command(["winget", "--version"], timeout=10)
        return success
    
    def clean_directory(self, path: str) -> Tuple[int, int]:
        """Safely clean temporary directories - returns (cleaned, errors)"""
        if not path:
            return 0, 1
        if not os.path.exists(path):
            return 0, 1
        
        count = 0
        errors = 0
        
        try:
            root = Path(path)
            if not self._validated_cleanup_root(root):
                self.log(f"   Skipping unsafe cleanup path: {path}")
                return 0, 1
            for item in os.listdir(path):
                item_path = os.path.join(path, item)
                try:
                    if os.path.islink(item_path) or getattr(os.lstat(item_path), "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
                        errors += 1
                    elif os.path.isfile(item_path):
                        os.unlink(item_path)
                        count += 1
                    elif os.path.isdir(item_path):
                        shutil.rmtree(item_path)
                        count += 1
                except PermissionError:
                    errors += 1
                except Exception as e:
                    self.log(f"   ⚠️ Could not clean {item}: {e}")
                    errors += 1
        except Exception as e:
            errors += 1
            self.log(f"   ⚠️ Error accessing {path}: {e}")
        
        if errors > 0:
            self.log(f"   ⚠️ Could not remove {errors} items")
        
        return count, errors
    
    def create_restore_point(self) -> bool:
        """Create a unique checkpoint and verify it exists; fail closed."""
        description = "Win11Optimizer_" + uuid.uuid4().hex[:12]
        script = (
            "$ErrorActionPreference='Stop'; "
            f"Checkpoint-Computer -Description '{description}' "
            "-RestorePointType MODIFY_SETTINGS; "
            f"if (-not (Get-ComputerRestorePoint | Where-Object Description -eq '{description}')) "
            "{ throw 'Restore point not verified' }"
        )
        success, _ = self.run_elevated_command(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", script], timeout=120
        )
        self.log("Restore point verified." if success else "Restore point not verified; changes blocked.")
        return success

    def _set_user_value(self, subkey, name, value, kind, description):
        """Snapshot exact prior value (including absence); restore only that value."""
        if not self.is_admin:
            return False
        try:
            import winreg
            old = None
            try:
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, subkey) as key:
                    try:
                        old = winreg.QueryValueEx(key, name)
                    except FileNotFoundError:
                        pass
            except FileNotFoundError:
                pass
            # Snapshot before modification. Do not silently continue after a write failure.
            with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, subkey, 0,
                                    winreg.KEY_SET_VALUE | winreg.KEY_QUERY_VALUE) as key:
                winreg.SetValueEx(key, name, 0, kind, value)
            self.undo_stack.append({"action": "value", "subkey": subkey, "name": name,
                                    "old": old, "applied": (value, kind), "description": description})
            self.log(description + " applied; sign out if needed.")
            return True
        except Exception as exc:
            self.log(f"Registry change failed: {exc}")
            return False

    def fix_context_menu(self):
        import winreg
        return self._set_user_value(
            r"Software\Classes\CLSID\{86ca1aa0-34aa-4e8b-a509-50c905bae2a2}\InprocServer32",
            "", "", winreg.REG_SZ, "Classic context menu")

    def disable_animations(self):
        import winreg
        return self._set_user_value(
            r"Software\Microsoft\Windows\CurrentVersion\Explorer\VisualEffects",
            "VisualFXSetting", 2, winreg.REG_DWORD, "Visual effects")

    def disable_transparency(self):
        import winreg
        return self._set_user_value(
            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize",
            "EnableTransparency", 0, winreg.REG_DWORD, "Transparency")

    def undo_last(self):
        if not self.is_admin or not self.undo_stack:
            return False
        action = self.undo_stack[-1]
        try:
            if action["action"] == "value":
                import winreg
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, action["subkey"], 0,
                                    winreg.KEY_SET_VALUE | winreg.KEY_QUERY_VALUE) as key:
                    if winreg.QueryValueEx(key, action["name"]) != action["applied"]:
                        self.log("Value changed outside this app; undo blocked.")
                        return False
                    if action["old"] is None:
                        winreg.DeleteValue(key, action["name"])
                    else:
                        value, kind = action["old"]
                        winreg.SetValueEx(key, action["name"], 0, kind, value)
            elif action["action"] == "power":
                if self.active_power_plan() != action["applied"]:
                    self.log("Power plan changed outside this app; undo blocked.")
                    return False
                success, _ = self.run_elevated_command(["powercfg", "/setactive", action["old"]])
                if not success:
                    return False
            else:
                return False
            self.undo_stack.pop()
            self.log("Restored " + action["description"])
            return True
        except Exception as exc:
            self.log(f"Undo failed: {exc}")
            return False

    def active_power_plan(self):
        ok, result = self.run_elevated_command(["powercfg", "/getactivescheme"])
        if ok and result:
            match = re.search(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}", result.stdout, re.I)
            if match:
                return match.group().lower()
        return None

    def apply_power_plan(self):
        old = self.active_power_plan()
        if not old:
            self.log("Could not capture current power plan; change blocked.")
            return False
        if not self.set_high_performance_power():
            return False
        applied = self.active_power_plan()
        if not applied:
            self.run_elevated_command(["powercfg", "/setactive", old])
            self.log("Power change could not be verified; attempted to restore original plan.")
            return False
        if old != applied:
            self.undo_stack.append({"action": "power", "old": old, "applied": applied,
                                    "description": "Power plan"})
        return True

    def remove_app(self, app_id):
        """Only explicit allowlisted current-user Appx packages; no wildcard."""
        from safety_plan import APPS
        if not self.is_admin or app_id not in APPS:
            return False
        script = (
            "$ErrorActionPreference='Stop'; "
            f"$p=@(Get-AppxPackage -Name '{app_id}'); "
            "if ($p.Count -eq 0) { Write-Output 'Not installed'; exit 0 }; "
            "$p | Remove-AppxPackage -ErrorAction Stop; "
            f"if (Get-AppxPackage -Name '{app_id}') {{ throw 'Package remains installed' }}"
        )
        ok, result = self.run_elevated_command(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", script], timeout=120)
        if ok:
            self.log(APPS[app_id] + ": absent after operation (may not have been installed).")
        return ok

    def remove_bloatware(self, *, confirmed=False, safe_mode=True):
        """Compatibility entry point; UI always requires selection and preview."""
        from safety_plan import APPS, make_plan, execute_plan
        result = execute_plan(self, make_plan(("app:" + app for app in APPS), safe_mode), confirmed=confirmed)
        return len(result.completed)

    def install_tools(self) -> List[str]:
        """Install productivity tools via winget"""
        self.log("📦 Installing Productivity Tools...")
        
        if not self.check_winget():
            self.log("   ❌ Winget not available. Install App Installer from Microsoft Store.")
            return []
        
        tools = [
            ("Microsoft.PowerToys", "PowerToys"),
            ("voidtools.Everything", "Everything Search"),
            ("Flow-Launcher.Flow.Launcher", "Flow Launcher"),
            ("7zip.7zip", "7-Zip"),
        ]
        
        installed = []
        
        try:
            for tool_id, name in tools:
                self.log(f"   Installing {name}...")
                success, _ = self.run_elevated_command([
                    "winget", "install", "--id", tool_id, "-e", "--silent",
                    "--accept-package-agreements", "--accept-source-agreements"
                ], timeout=300)
                
                if success:
                    self.log(f"   ✔️ {name} installed")
                    installed.append(name)
                else:
                    self.log(f"   ⚠️ {name} may already be installed or failed; remaining installs skipped")
                    break

            return installed
            
        except Exception as e:
            self.log(f"   ❌ Tool installation error: {e}")
            return installed
    
    def set_high_performance_power(self) -> bool:
        """Set high performance power plan safely"""
        self.log("⚡ Configuring Power Settings...")
        
        try:
            high_perf_guid = "8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c"
            
            # Get available schemes
            success, result = self.run_elevated_command(["powercfg", "/list"])
            if not success or not result:
                self.log("   ⚠️ Could not retrieve power schemes")
                return False
            
            if high_perf_guid not in result.stdout.lower():
                # Supply the destination GUID explicitly to avoid parsing localized output.
                destination = "64bc3c38-0eb7-4af6-8663-769c025b13f1"
                if destination not in result.stdout.lower():
                    success, _ = self.run_elevated_command(
                        ["powercfg", "/duplicatescheme", high_perf_guid, destination]
                    )
                    if not success:
                        return False
                high_perf_guid = destination

            success, _ = self.run_elevated_command(["powercfg", "/setactive", high_perf_guid])
            if success:
                self.log("   ✔️ High Performance mode activated")
            return success
            
        except Exception as e:
            self.log(f"   ❌ Power settings error: {e}")
            return False
    
    def run_full_optimization(self, progress_callback=None, *, confirmed=False, safe_mode=True):
        """Compatibility entry point; subject to the same guarded plan as the UI."""
        from safety_plan import FULL_KEYS, make_plan, execute_plan
        result = execute_plan(self, make_plan(FULL_KEYS, safe_mode), confirmed=confirmed,
                              progress=(lambda title, current, total: progress_callback(current, total, title))
                              if progress_callback else lambda *_: None)
        if result.failed:
            self.log(result.failed)
        return result.ok

    @staticmethod
    def _windows_directory():
        if os.name != "nt":
            return None
        buf = ctypes.create_unicode_buffer(32768)
        size = ctypes.windll.kernel32.GetWindowsDirectoryW(buf, len(buf))
        return Path(buf.value) if 0 < size < len(buf) else None

    def _clean_temp(self) -> bool:
        if not self.is_admin:
            return False
        windows = self._windows_directory()
        if windows is None:
            return False
        # Do not honor arbitrary TEMP or WINDIR overrides. The standard per-user
        # directory is deliberately used; relocated profiles are not guessed.
        paths = [Path.home() / "AppData" / "Local" / "Temp", windows / "Temp"]
        complete = True
        for path in dict.fromkeys(paths):
            if not self._validated_cleanup_root(path):
                self.log(f"Unsafe cleanup root: {path}")
                complete = False
                continue
            count, errors = self.clean_directory(str(path))
            complete = complete and errors == 0
            self.log(f"Cleaned {count} items in {path}")
        return complete

    @staticmethod
    def _validated_cleanup_root(path):
        if not path.is_absolute() or path.parent == path or ".." in path.parts:
            return False
        # Reject redirected ancestors and junctions before deleting.
        try:
            for part in (path, *path.parents):
                if part.is_symlink() or getattr(part.lstat(), "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
                    return False
        except OSError:
            return False
        return True

    def _flush_dns(self) -> bool:
        success, _ = self.run_elevated_command(["ipconfig", "/flushdns"])
        if success:
            self.log("   ✔️ DNS cache flushed")
        return success

    def _clean_update_cache(self) -> bool:
        stopped, _ = self.run_elevated_command(["net", "stop", "wuauserv"])
        if not stopped:
            self.log("Windows Update stop unconfirmed. Skipping cache cleanup.")
            return False
        try:
            windows = self._windows_directory()
            if windows is None:
                self.log("Windows directory unavailable; skipping update cache cleanup.")
                return False
            path = windows / "SoftwareDistribution" / "Download"
            count, errors = self.clean_directory(str(path))
            self.log(f"   Cleaned {count} update cache items")
        finally:
            restarted, _ = self.run_elevated_command(["net", "start", "wuauserv"])
            if not restarted:
                self.log("Windows Update restart failed. Check wuauserv in Services.")
        return restarted and errors == 0

    def _disable_service(self, name: str) -> bool:
        configured, _ = self.run_elevated_command(["sc.exe", "config", name, "start=", "disabled"])
        if not configured:
            self.log(f"Could not disable {name}")
            return False
        stopped, result = self.run_elevated_command(["sc.exe", "stop", name])
        # ERROR_SERVICE_NOT_ACTIVE means the service was already stopped.
        if not stopped and (result is None or result.returncode != 1062):
            self.log(f"{name} startup disabled, but stop failed")
            return False
        self.log(f"   ✔️ {name} disabled")
        return True

    def _disable_telemetry(self) -> bool:
        return self._disable_service("DiagTrack")

    def _disable_sysmain(self) -> bool:
        return self._disable_service("SysMain")



# Importing the engine never launches the desktop.
def main():
    from optimizer_dashboard import Win11OptimizerPro
    app = Win11OptimizerPro(Logger, OptimizationEngine)
    app.mainloop()

if __name__ == "__main__":
    main()
