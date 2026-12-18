"""Graphite/red desktop dashboard. All mutations pass through a reviewed plan."""
import os
import platform
import queue
import threading
import tkinter as tk
from tkinter import ttk, messagebox
import psutil
from dashboard_theme import DARK as C
from safety_plan import ACTIONS, BY_KEY, DASHBOARD_KEYS, FULL_KEYS, RECOMMENDED, make_plan, execute_plan, Result

NAV = (("Dashboard", "▦"), ("Optimization", "↗"), ("Debloat", "▣"),
       ("Tweaks", "≡"), ("Cleanup", "◇"), ("Services", "≋"),
       ("Startup", "↪"), ("Tools", "⌘"), ("Backup & Restore", "↶"), ("Settings", "⚙"))

class Win11OptimizerPro(tk.Tk):
    def __init__(self, logger_factory, engine_factory):
        super().__init__()
        self.title("Windows 11 Optimizer Pro")
        self.geometry("1380x840")
        self.minsize(1000, 670)
        self.configure(bg=C.background)
        self.logger = logger_factory()
        self.engine = engine_factory(self.logger)
        self.events = queue.Queue()
        self.logger.add_callback(lambda line: self.events.put(("log", line)))
        self.safe = tk.BooleanVar(value=True)
        self.selected = {a.key: tk.BooleanVar(value=a.key in RECOMMENDED) for a in ACTIONS}
        self.busy = False
        self.page = "Dashboard"
        self.logs = []
        self.log_widget = None
        self.metrics = {}
        self.status = tk.StringVar(value="Ready • No changes pending")
        self.progress = tk.DoubleVar(value=0)
        self.count = tk.StringVar()
        self.configure_style()
        self.build_shell()
        self.show_page("Dashboard")
        self.protocol("WM_DELETE_WINDOW", self.close)
        psutil.cpu_percent()
        self.after(500, self.poll)
        self.after(1000, self.refresh_metrics)

    def configure_style(self):
        s = ttk.Style(self)
        s.theme_use("clam")
        s.configure("Red.Horizontal.TProgressbar", troughcolor=C.border, background=C.accent,
                    bordercolor=C.border, lightcolor=C.accent, darkcolor=C.accent, thickness=5)
        s.configure("Dark.Vertical.TScrollbar", background=C.surface_alt, troughcolor=C.background,
                    bordercolor=C.background, arrowcolor=C.muted, lightcolor=C.surface_alt, darkcolor=C.surface_alt)

    def label(self, p, text="", size=10, color=C.text, bold=False, bg=None, **kw):
        return tk.Label(p, text=text, font=("Segoe UI", size, "bold" if bold else "normal"),
                        fg=color, bg=bg or p.cget("bg"), anchor="w", **kw)

    def button(self, p, title, action, primary=False, **kw):
        return tk.Button(p, text=title, command=action, bg=C.accent if primary else C.surface_alt,
                         fg=C.text, activebackground=C.accent_hover if primary else C.border,
                         activeforeground=C.text, disabledforeground=C.muted, relief="flat",
                         font=("Segoe UI", 10, "bold"), cursor="hand2", padx=13, pady=8,
                         highlightthickness=0, **kw)

    def card(self, p):
        return tk.Frame(p, bg=C.surface, highlightbackground=C.border, highlightthickness=1,
                        padx=15, pady=13)

    def build_shell(self):
        sidebar = tk.Frame(self, bg=C.surface, width=216)
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)
        brand = tk.Frame(sidebar, bg=C.surface)
        brand.pack(fill="x", padx=18, pady=(23, 24))
        self.label(brand, "◈", 28, C.accent, True).pack(side="left", padx=(0, 9))
        names = tk.Frame(brand, bg=C.surface)
        names.pack(side="left")
        self.label(names, "WINDOWS 11", 11, bold=True).pack(anchor="w")
        self.label(names, "OPTIMIZER PRO", 9, C.accent, True).pack(anchor="w")
        self.nav_buttons = {}
        for name, icon in NAV:
            b = self.button(sidebar, icon + "   " + name, lambda n=name: self.show_page(n),
                            anchor="w")
            b.pack(fill="x", padx=10, pady=2)
            self.nav_buttons[name] = b
        footer = tk.Frame(sidebar, bg=C.surface, padx=14, pady=15)
        footer.pack(side="bottom", fill="x")
        self.safe_button = tk.Checkbutton(footer, text="Safe Mode", variable=self.safe,
                                         command=self.mode_changed, bg=C.surface, fg=C.green,
                                         activebackground=C.surface, activeforeground=C.text,
                                         selectcolor=C.surface_alt, font=("Segoe UI", 11, "bold"))
        self.safe_button.pack(anchor="w")
        self.label(footer, "Review changes before applying.", 8, C.muted, wraplength=175).pack(anchor="w")
        self.label(footer, "ADMINISTRATOR" if self.engine.is_admin else "READ-ONLY • NOT ELEVATED",
                   8, C.green if self.engine.is_admin else C.amber, True).pack(anchor="w", pady=(14, 0))

        right = tk.Frame(self, bg=C.background)
        right.pack(side="left", fill="both", expand=True)
        bottom = tk.Frame(right, bg=C.surface, padx=20, pady=8)
        bottom.pack(side="bottom", fill="x")
        self.label(bottom, textvariable=self.status, size=9, color=C.muted).pack(side="left")
        ttk.Progressbar(bottom, variable=self.progress, maximum=100, length=130,
                        style="Red.Horizontal.TProgressbar").pack(side="right")
        self.canvas = tk.Canvas(right, bg=C.background, highlightthickness=0)
        scroll = ttk.Scrollbar(right, orient="vertical", command=self.canvas.yview, style="Dark.Vertical.TScrollbar")
        scroll.pack(side="right", fill="y")
        self.canvas.pack(fill="both", expand=True)
        self.canvas.configure(yscrollcommand=scroll.set)
        self.content = tk.Frame(self.canvas, bg=C.background, padx=20, pady=18)
        self.window = self.canvas.create_window((0, 0), window=self.content, anchor="nw")
        self.content.bind("<Configure>", lambda _: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(self.window, width=e.width))
        self.bind("<MouseWheel>", lambda e: self.canvas.yview_scroll(-int(e.delta/120), "units"))

    def heading(self, title, subtitle):
        h = tk.Frame(self.content, bg=C.background)
        h.pack(fill="x", pady=(0, 14))
        self.label(h, title, 23, bold=True).pack(anchor="w")
        self.label(h, subtitle, 10, C.muted).pack(anchor="w", pady=(3, 0))

    def show_page(self, name):
        self.page = name
        self.metrics = {}
        self.log_widget = None
        for child in self.content.winfo_children():
            child.destroy()
        for other, b in self.nav_buttons.items():
            b.configure(bg="#35131A" if other == name else C.surface, fg=C.accent if other == name else C.muted)
        self.canvas.yview_moveto(0)
        if name == "Dashboard":
            self.dashboard()
        elif name == "Backup & Restore":
            self.heading(name, "Create recovery points and restore supported changes.")
            self.backup_page()
        elif name == "Settings":
            self.heading(name, "Safety preferences and activity history.")
            p = self.card(self.content)
            p.pack(fill="x")
            self.label(p, "Safe Mode", 14, bold=True).pack(anchor="w")
            self.label(p, "When on, irreversible and advanced changes are blocked.", 10, C.muted).pack(anchor="w", pady=6)
            self.button(p, "Toggle Safe Mode", self.toggle_mode).pack(anchor="w")
            self.activity(self.content, full=True)
        elif name == "Startup":
            self.heading(name, "Manage startup apps using Windows Settings.")
            p = self.card(self.content)
            p.pack(fill="x")
            self.label(p, "Startup apps", 14, bold=True).pack(anchor="w")
            self.label(p, "Review startup impact and change apps directly in Windows.", 10, C.muted).pack(anchor="w", pady=8)
            self.button(p, "Open Startup Settings", lambda: self.open_path("ms-settings:startupapps")).pack(anchor="w")
        else:
            self.heading(name, "Review individual actions, their effects and risks.")
            keys = tuple(a.key for a in ACTIONS if a.group == name)
            self.action_panel(self.content, keys, name + " actions")

    def dashboard(self):
        self.heading("Dashboard", "Monitor your PC and choose the optimizations you want to apply.")
        grid = tk.Frame(self.content, bg=C.background)
        grid.pack(fill="x", pady=(0, 14))
        for i, (name, subtitle) in enumerate((("CPU Usage", "Processor utilization"), ("Memory", "Physical RAM"),
                                              ("Disk Usage", "System drive"), ("System Health", "Live status • not a diagnosis"))):
            grid.columnconfigure(i, weight=1, uniform="metric")
            p = self.card(grid)
            p.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 6, 0 if i == 3 else 6))
            self.label(p, name, 11, bold=True).pack(anchor="w")
            v = self.label(p, "—", 24, C.green if i == 3 else C.text, True)
            v.pack(anchor="w", pady=(7, 4))
            bar = None
            if i < 3:
                bar = ttk.Progressbar(p, maximum=100, style="Red.Horizontal.TProgressbar")
                bar.pack(fill="x", pady=(2, 8))
            self.label(p, subtitle, 8, C.muted, wraplength=170).pack(anchor="w")
            self.metrics[name] = (v, bar)
        body = tk.Frame(self.content, bg=C.background)
        body.pack(fill="x")
        body.columnconfigure(0, weight=3, uniform="body")
        body.columnconfigure(1, weight=2, uniform="body")
        left = tk.Frame(body, bg=C.background)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 7))
        right = tk.Frame(body, bg=C.background)
        right.grid(row=0, column=1, sticky="nsew", padx=(7, 0))
        self.action_panel(left, DASHBOARD_KEYS, "Optimization")
        p = self.card(right)
        p.pack(fill="x")
        self.label(p, "Quick Actions", 14, bold=True).pack(anchor="w", pady=(0, 10))
        actions = (("Full optimization", lambda: self.preview(FULL_KEYS)),
                   ("Debloat apps", lambda: self.show_page("Debloat")),
                   ("Clean files", lambda: self.show_page("Cleanup")),
                   ("Create restore point", lambda: self.special("Create restore point", self.engine.create_restore_point)))
        for i in range(2):
            row = tk.Frame(p, bg=C.surface)
            row.pack(fill="x", pady=4)
            for title, action in actions[i*2:i*2+2]:
                self.button(row, title, action).pack(side="left", expand=True, fill="x", padx=3)
        self.activity(right)
        p = self.card(self.content)
        p.pack(fill="x", pady=(14, 0))
        self.label(p, "System Information", 12, bold=True).pack(anchor="w")
        try:
            ram = f"{psutil.virtual_memory().total/1024**3:.1f} GB RAM"
            info = f"{platform.system()} {platform.release()}   •   {platform.machine()}   •   {psutil.cpu_count(logical=True)} logical CPUs   •   {ram}"
        except Exception:
            info = platform.platform()
        self.label(p, info, 10, C.muted).pack(anchor="w", pady=(8, 0))
        self.update_metrics()

    def action_panel(self, parent, keys, title):
        p = self.card(parent)
        p.pack(fill="both", expand=True)
        self.label(p, title, 14, bold=True).pack(anchor="w")
        choices = tk.Frame(p, bg=C.surface)
        choices.pack(fill="x", pady=(8, 5))
        for word in ("Recommended", "All", "None"):
            self.button(choices, word, lambda w=word: self.select_keys(keys, w)).pack(side="left", padx=(0, 5))
        for key in keys:
            a = BY_KEY[key]
            row = tk.Frame(p, bg=C.surface)
            row.pack(fill="x", pady=3)
            flag = tk.Checkbutton(row, variable=self.selected[key], command=lambda: self.update_count(keys),
                                  bg=C.surface, activebackground=C.surface, selectcolor=C.surface_alt,
                                  highlightthickness=0)
            flag.pack(side="left")
            details = tk.Frame(row, bg=C.surface)
            details.pack(side="left", fill="x", expand=True)
            self.label(details, a.title, 10, bold=True).pack(anchor="w")
            # Full details are provided in the mandatory preview; compact secondary line here.
            self.label(details, a.detail.split(";")[0], 8, C.muted, wraplength=275, justify="left").pack(anchor="w")
            self.label(row, a.risk, 8, C.green if a.risk == "Low" else C.amber if a.allowed_safe else C.accent,
                       bold=True).pack(side="right", padx=(6, 0))
        footer = tk.Frame(p, bg=C.surface)
        footer.pack(fill="x", pady=(10, 0))
        self.label(footer, textvariable=self.count, size=9, color=C.muted).pack(side="left")
        self.button(footer, "Run Selected", lambda: self.preview(self.chosen(keys)), True).pack(side="right", padx=(5, 0))
        self.button(footer, "Preview", lambda: self.preview(self.chosen(keys), readonly=True)).pack(side="right")
        self.update_count(keys)

    def chosen(self, keys):
        return tuple(k for k in keys if self.selected[k].get())

    def update_count(self, keys):
        self.count.set(f"{len(self.chosen(keys))} selected")

    def select_keys(self, keys, selection):
        for k in keys:
            self.selected[k].set(selection == "Recommended" and k in RECOMMENDED or
                                 selection == "All" and (not self.safe.get() or BY_KEY[k].allowed_safe))
        self.update_count(keys)

    def mode_changed(self):
        if self.busy:
            self.safe.set(not self.safe.get())
            return
        if not self.safe.get():
            if not messagebox.askyesno("Disable Safe Mode?", "Advanced and irreversible actions will become available. Every run still requires review and confirmation. Continue?", parent=self):
                self.safe.set(True)
        self.safe_button.configure(fg=C.green if self.safe.get() else C.amber)

    def toggle_mode(self):
        self.safe.set(not self.safe.get())
        self.mode_changed()

    def preview(self, keys, readonly=False):
        if self.busy:
            messagebox.showinfo("Busy", "Wait for the current operation to finish.", parent=self)
            return
        if not keys:
            messagebox.showinfo("Nothing selected", "Choose at least one action.", parent=self)
            return
        plan = make_plan(keys, self.safe.get())
        win = tk.Toplevel(self, bg=C.surface)
        win.title("Review optimization plan")
        win.geometry("650x520")
        win.transient(self)
        win.grab_set()
        self.label(win, "Review changes", 18, bold=True).pack(anchor="w", padx=18, pady=(15, 8))
        area = tk.Frame(win, bg=C.surface)
        area.pack(fill="both", expand=True, padx=18, pady=5)
        t = tk.Text(area, bg=C.background, fg=C.text, wrap="word", relief="flat", padx=12, pady=12,
                    font=("Segoe UI", 11))
        scroll = ttk.Scrollbar(area, command=t.yview, style="Dark.Vertical.TScrollbar")
        scroll.pack(side="right", fill="y")
        t.configure(yscrollcommand=scroll.set)
        t.pack(side="left", fill="both", expand=True)
        t.insert("1.0", plan.preview())
        t.configure(state="disabled")
        footer = tk.Frame(win, bg=C.surface)
        footer.pack(fill="x", padx=18, pady=12)
        self.button(footer, "Close" if readonly else "Cancel", win.destroy).pack(side="left")
        if not readonly:
            allowed = self.engine.is_admin and not plan.blocked
            def accept():
                if self.safe.get() != plan.safe_mode or self.busy:
                    win.destroy()
                    return
                win.destroy()
                self.start(lambda: execute_plan(self.engine, plan, confirmed=True,
                           progress=lambda *args: self.events.put(("progress", args))))
            self.button(footer, "Confirm and run", accept, True,
                        state="normal" if allowed else "disabled").pack(side="right")
            if not allowed:
                self.label(footer, "Blocked: Safe Mode or no admin rights", 9, C.amber).pack(side="right", padx=8)

    def backup_page(self):
        p = self.card(self.content)
        p.pack(fill="x")
        for title, detail, action in (
            ("Create restore point", "Verify a new Windows restore point. System Protection must already be enabled.",
             lambda: self.special("Create restore point", self.engine.create_restore_point)),
            ("Export registry", "Export HKEY_LOCAL_MACHINE only. This is not a full system backup.",
             lambda: self.special("Export HKEY_LOCAL_MACHINE", lambda: bool(self.engine.backup_registry_key("HKEY_LOCAL_MACHINE", "HKLM")))),
            ("Undo last supported change", "Session-only undo for supported registry values and the active power plan. Not deleted files, apps or services.",
             lambda: self.special("Undo last supported change", self.engine.undo_last)),
            ("Open backup folder", "Inspect saved exports.", lambda: self.open_path(str(self.engine.backup_dir))),
        ):
            self.label(p, title, 12, bold=True).pack(anchor="w", pady=(8, 2))
            self.label(p, detail, 10, C.muted, wraplength=700, justify="left").pack(anchor="w")
            self.button(p, title, action).pack(anchor="w", pady=(5, 10))

    def special(self, title, action):
        if self.busy or not self.engine.is_admin:
            messagebox.showinfo("Unavailable", "Requires administrator rights and an idle optimizer.", parent=self)
            return
        if messagebox.askyesno("Confirm action", title + "?\n\nReview the recovery limitations before continuing.", parent=self):
            self.start(lambda: Result((title,)) if action() else Result(failed=title + " failed or incomplete."))

    def activity(self, parent, full=False):
        p = self.card(parent)
        p.pack(fill="both", expand=True, pady=(12, 0))
        self.label(p, "Activity Log", 14, bold=True).pack(anchor="w")
        self.log_widget = tk.Text(p, bg=C.background, fg=C.muted, relief="flat", height=12 if full else 8,
                                  wrap="word", font=("Consolas", 9), padx=8, pady=8)
        self.log_widget.pack(fill="both", expand=True, pady=8)
        self.render_log()
        buttons = tk.Frame(p, bg=C.surface)
        buttons.pack(fill="x")
        self.button(buttons, "Open full log", lambda: self.open_path(self.logger.log_file)).pack(side="right")
        if full:
            self.button(buttons, "Clear displayed log", self.clear_display_log).pack(side="left")

    def clear_display_log(self):
        if messagebox.askyesno("Clear activity display?", "The saved log file will not be deleted.", parent=self):
            self.logs.clear()
            self.render_log()

    def render_log(self):
        w = self.log_widget
        if w is not None and w.winfo_exists():
            w.configure(state="normal")
            w.delete("1.0", "end")
            w.insert("1.0", "\n".join(self.logs[-100:]) or "No changes made in this session.")
            w.see("end")
            w.configure(state="disabled")

    def open_path(self, path):
        try:
            os.startfile(path)
        except (OSError, AttributeError) as exc:
            messagebox.showerror("Could not open", str(exc), parent=self)

    def start(self, work):
        if self.busy:
            return
        self.busy = True
        self.status.set("Running confirmed action…")
        self.progress.set(0)
        def run():
            try:
                result = work()
            except Exception as exc:
                result = Result(failed=str(exc))
            self.events.put(("done", result))
        threading.Thread(target=run, daemon=True).start()

    def poll(self):
        while True:
            try: kind, payload = self.events.get_nowait()
            except queue.Empty: break
            if kind == "log":
                self.logs.append(payload)
                self.logs = self.logs[-500:]
                self.render_log()
            elif kind == "progress":
                title, count, total = payload
                self.status.set(title)
                self.progress.set(100*count/max(total, 1))
            elif kind == "done":
                self.busy = False
                self.status.set("Completed" if payload.ok else "Incomplete • Review activity log")
                self.progress.set(100 if payload.ok else 0)
                summary = "Completed: " + (", ".join(payload.completed) or "None")
                if payload.failed:
                    summary += "\n" + payload.failed + "\nSome changes may already have occurred."
                self.logger.info(summary)
                (messagebox.showinfo if payload.ok else messagebox.showwarning)("Run summary", summary, parent=self)
        self.after(250, self.poll)

    def refresh_metrics(self):
        self.update_metrics()
        self.after(2000, self.refresh_metrics)

    def update_metrics(self):
        if not self.metrics:
            return
        try:
            drive = os.environ.get("SystemDrive", "C:") + "\\" if os.name == "nt" else "/"
            values = (psutil.cpu_percent(), psutil.virtual_memory().percent, psutil.disk_usage(drive).percent)
            for name, value in zip(("CPU Usage", "Memory", "Disk Usage"), values):
                label, bar = self.metrics[name]
                label.configure(text=f"{value:.0f}%")
                bar.configure(value=value)
            self.metrics["System Health"][0].configure(text="Live")
        except Exception:
            self.metrics["System Health"][0].configure(text="Unavailable")

    def close(self):
        if self.busy:
            messagebox.showinfo("Operation running", "Wait for the current operation to finish before closing.", parent=self)
        else:
            self.destroy()
