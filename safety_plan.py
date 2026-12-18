"""Pure, immutable action catalogue and guarded plan executor."""
from dataclasses import dataclass

@dataclass(frozen=True)
class Action:
    key: str
    title: str
    detail: str
    method: str
    risk: str
    group: str
    argument: str | None = None

    @property
    def allowed_safe(self):
        return self.risk in ("Low", "Reversible")

APPS = {
    "Microsoft.549981C3F5F10": "Cortana",
    "Microsoft.WindowsMaps": "Maps",
    "Microsoft.ZuneMusic": "Groove Music / Media Player",
    "Microsoft.ZuneVideo": "Movies & TV",
    "Microsoft.BingWeather": "Weather",
    "Microsoft.GetHelp": "Get Help",
    "Microsoft.MixedReality.Portal": "Mixed Reality Portal",
    "Microsoft.OneDrive": "OneDrive (Appx only)",
}
ACTIONS = (
    Action("dns", "Flush DNS cache", "Clear cached name lookups; Windows rebuilds the cache.", "_flush_dns", "Low", "Optimization"),
    Action("power", "High performance power plan", "May increase heat and power use; original plan must be captured.", "apply_power_plan", "Reversible", "Optimization"),
    Action("animation", "Adjust visual effects", "Set VisualFXSetting to best performance; sign out to apply.", "disable_animations", "Reversible", "Tweaks"),
    Action("transparency", "Disable transparency", "Turn off transparency for the current Windows user.", "disable_transparency", "Reversible", "Tweaks"),
    Action("context", "Classic context menu", "Set Explorer's classic menu override; Windows builds may ignore it.", "fix_context_menu", "Reversible", "Tweaks"),
    Action("temp", "Clean temporary files", "Permanently remove eligible items in validated temp directories.", "_clean_temp", "Irreversible", "Cleanup"),
    Action("updates", "Clean Windows Update cache", "Stop update service, delete downloaded cache, then restart service.", "_clean_update_cache", "Advanced", "Cleanup"),
    Action("telemetry", "Disable DiagTrack", "Change diagnostic service startup to disabled. May affect diagnostics.", "_disable_telemetry", "Advanced", "Services"),
    Action("sysmain", "Disable SysMain", "Disable caching service; may worsen performance on some PCs.", "_disable_sysmain", "Advanced", "Services"),
    *(Action("app:"+key, name, "Remove this Appx package for the current user; manual reinstall may be needed.", "remove_app", "Irreversible", "Debloat", key) for key,name in APPS.items()),
    Action("tools", "Install productivity tools", "Install PowerToys, Everything, Flow Launcher and 7-Zip via winget; accepts package/source agreements.", "install_tools", "Advanced", "Tools"),
)
BY_KEY = {action.key: action for action in ACTIONS}
RECOMMENDED = ("dns",)
DASHBOARD_KEYS = ("power", "animation", "transparency", "temp", "dns", "telemetry")
FULL_KEYS = ("temp", "dns", "updates", "telemetry", "sysmain", "power")

@dataclass(frozen=True)
class Plan:
    actions: tuple[Action, ...]
    safe_mode: bool
    @property
    def blocked(self):
        return tuple(a for a in self.actions if self.safe_mode and not a.allowed_safe)
    @property
    def needs_restore(self):
        return any(a.risk != "Low" for a in self.actions)
    def preview(self):
        lines = ["Preview only — no changes have been made.",
                 "Safe Mode: " + ("ON" if self.safe_mode else "OFF"),
                 "Restore point required: " + ("Yes" if self.needs_restore else "No")]
        for a in self.actions:
            lines.append(f"[{a.risk}] {a.title}\n  {a.detail}")
        if self.blocked:
            lines.append("Blocked by Safe Mode: " + ", ".join(a.title for a in self.blocked))
        lines.append("Restore points do not recover deleted files or guarantee rollback.")
        return "\n\n".join(lines)

def make_plan(keys, safe_mode=True):
    return Plan(tuple(BY_KEY[key] for key in dict.fromkeys(keys)), bool(safe_mode))

@dataclass(frozen=True)
class Result:
    completed: tuple[str, ...] = ()
    failed: str | None = None
    @property
    def ok(self):
        return self.failed is None

def execute_plan(engine, plan, *, confirmed=False, progress=lambda *_: None):
    """Fail closed: confirmation, privilege, policy and verified restore first."""
    if not confirmed or not plan.actions:
        return Result(failed="No confirmed actions.")
    if not engine.is_admin:
        return Result(failed="Administrator privileges required.")
    if plan.blocked:
        return Result(failed="Selection blocked by Safe Mode.")
    done = []
    try:
        if plan.needs_restore:
            progress("Creating and verifying restore point", 0, len(plan.actions))
            if not engine.create_restore_point():
                return Result(failed="Restore point not verified. Nothing applied.")
        for a in plan.actions:
            progress(a.title, len(done), len(plan.actions))
            fn = getattr(engine, a.method)
            result = fn(a.argument) if a.argument is not None else fn()
            if a.key == "tools":
                result = len(result) == 4
            if result is not True:
                return Result(tuple(done), f"{a.title} incomplete; remaining actions skipped.")
            done.append(a.title)
            progress(a.title, len(done), len(plan.actions))
    except Exception as exc:
        return Result(tuple(done), f"Operation failed: {exc}")
    return Result(tuple(done))
