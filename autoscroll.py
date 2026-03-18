"""
╔══════════════════════════════════════════════════╗
║          AutoScroll  v2.1                        ║
║   Windows + Linux  |  Any browser / website      ║
║   Made by Harsh Vardhan Chopra — @HVCREALM       ║
╚══════════════════════════════════════════════════╝

Install:  pip install pynput
Run:      python autoscroll.py   (no admin / sudo needed)

Default Hotkeys (customisable in-app):
  Ctrl + F9    -> Start
  Ctrl + F10   -> Stop
  Ctrl+Alt+S   -> Toggle (always available as backup)
"""

import tkinter as tk
from tkinter import ttk
import threading
import time
import json
import os
import sys
import platform

# ═══════════════════════════════════════════════════
#  AUTO ADMIN / SUDO ELEVATION
#  Must run BEFORE any GUI or pynput import.
#  On Windows: re-launches itself via ShellExecute runas
#  On Linux:   re-launches via pkexec (GUI sudo, no terminal)
#              falls back to gksudo / sudo in terminal
# ═══════════════════════════════════════════════════
def _is_admin():
    """Return True if this process already has admin/root privileges."""
    try:
        if platform.system() == "Windows":
            import ctypes
            return bool(ctypes.windll.shell32.IsUserAnAdmin())
        else:
            return os.geteuid() == 0
    except Exception:
        return False

def _elevate():
    """
    Re-launch this script with elevated privileges and exit current process.
    Called only when NOT already admin and user approves.
    """
    script  = os.path.abspath(__file__)
    py_exec = sys.executable          # full path to python / python3

    if platform.system() == "Windows":
        import ctypes
        # ShellExecute with "runas" → Windows UAC popup
        ret = ctypes.windll.shell32.ShellExecuteW(
            None, "runas", py_exec, f'"{script}"', None, 1
        )
        # ret <= 32 means failure / user cancelled
        if ret <= 32:
            return False   # user said No — continue without admin
        sys.exit(0)        # new elevated process is running

    else:
        # Linux: try pkexec first (graphical sudo, works in GUI sessions)
        # then gksudo / kdesudo, then xterm+sudo as last resort
        elevators = [
            ["pkexec", py_exec, script],
            ["gksudo", "--", py_exec, script],
            ["kdesudo", "--", py_exec, script],
            ["xterm", "-e", f"sudo {py_exec} {script}"],
        ]
        import shutil, subprocess
        for cmd in elevators:
            if shutil.which(cmd[0]):
                try:
                    subprocess.Popen(cmd)
                    sys.exit(0)
                except Exception:
                    continue
        return False   # none worked — continue without root

def _check_and_elevate():
    """
    Show a tkinter dialog asking permission before elevating.
    Returns True if we should continue (already admin, or user declined).
    """
    if _is_admin():
        return True   # already elevated — nothing to do

    # Minimal root window just for the dialog
    _tmp = tk.Tk()
    _tmp.withdraw()

    want = tk.messagebox.askyesno(
        title="AutoScroll — Admin Permission",
        message=(
            "AutoScroll works WITHOUT admin rights.\n\n"
            "However, global hotkeys (Ctrl+F9 / Ctrl+F10) work\n"
            "MORE RELIABLY with administrator privileges.\n\n"
            "Do you want to restart with admin rights?\n"
            "(You can say No and it will still work fine)"
        ),
        icon="question",
        parent=_tmp,
    )
    _tmp.destroy()

    if want:
        succeeded = _elevate()
        if succeeded is False:
            # user cancelled UAC or no elevator found — continue as normal
            pass
    return True   # continue with current process

# Run elevation check before importing pynput or building GUI
from tkinter import messagebox as _mb   # needed for the dialog above
_check_and_elevate()

# ── pynput ────────────────────────────────────────
try:
    from pynput import mouse as pmouse, keyboard as pkeyboard
    PYNPUT_OK = True
except ImportError:
    PYNPUT_OK = False

# ── OS detection ──────────────────────────────────
IS_WINDOWS = platform.system() == "Windows"
IS_LINUX   = platform.system() == "Linux"

# ── Cross-platform font stack ─────────────────────
# Segoe UI  = Windows
# DejaVu Sans / Ubuntu = Linux (shipped with most distros)
# TkDefaultFont fallback always works
def _font(size, weight="normal"):
    if IS_WINDOWS:
        return ("Segoe UI", size, weight)
    else:
        for fam in ("Ubuntu", "DejaVu Sans", "Liberation Sans"):
            return (fam, size, weight)   # pick first; tk validates at draw time

MONO = "Consolas" if IS_WINDOWS else "DejaVu Sans Mono"

# ── Safe Unicode with ASCII fallback ─────────────
# Some Linux terminals / window managers can't render
# certain Unicode glyphs; we test at runtime.
def _glyph(uni, asc):
    # sys.stdout is None in a --windowed PyInstaller exe (no console).
    # Guard against that and fall back to utf-8 check so glyphs still render.
    try:
        enc = (sys.stdout.encoding if sys.stdout is not None else None) or "utf-8"
        uni.encode(enc)
        return uni
    except (UnicodeEncodeError, LookupError):
        return asc

G_START  = _glyph("▶", ">")
G_STOP   = _glyph("■", "X")
G_UP     = _glyph("▲", "^")
G_DOWN   = _glyph("▼", "v")
G_TICK   = _glyph("✔", "*")
G_WARN   = _glyph("⚠", "!")
G_OK     = _glyph("✅", "OK")
G_KEY    = _glyph("⌨", "[K]")
G_INFO   = _glyph("ℹ", "[i]")

# ═══════════════════════════════════════════════════
#  SAFE KEY LIST — only keys that exist in pynput
#  on BOTH Windows and Linux
# ═══════════════════════════════════════════════════
# scroll_lock / pause exist on Windows pynput but
# are NOT guaranteed on Linux — excluded for safety.
SAFE_KEYS = [f"f{i}" for i in range(1, 13)] + ["home", "end", "insert", "delete"]

MODIFIER_LABELS = ["ctrl", "ctrl+alt", "ctrl+shift", "alt+shift"]

# ═══════════════════════════════════════════════════
#  LAPTOP PRESETS
# ═══════════════════════════════════════════════════
PRESETS = {
    "HP Victus 15-fb0": {
        "info": "F7=Vol-  F8=Vol+  F9=Rewind  F10=Play",
        "start_mod": "ctrl", "start_key": "f9",
        "stop_mod":  "ctrl", "stop_key":  "f10",
    },
    "HP Pavilion / Envy": {
        "info": "F6=Mute  F7=Vol-  F8=Vol+  F11=Bright",
        "start_mod": "ctrl", "start_key": "f9",
        "stop_mod":  "ctrl", "stop_key":  "f10",
    },
    "Dell XPS / Inspiron": {
        "info": "F1=Mute  F2=Vol-  F3=Vol+  F10=Mic",
        "start_mod": "ctrl", "start_key": "f8",
        "stop_mod":  "ctrl", "stop_key":  "f9",
    },
    "Lenovo IdeaPad / Legion": {
        "info": "F1=Mute  F2/F3=Vol  F5=Refresh  F6=Cam",
        "start_mod": "ctrl", "start_key": "f9",
        "stop_mod":  "ctrl", "stop_key":  "f10",
    },
    "ASUS ROG / TUF": {
        "info": "F10=Mic  F11=Vol-  F12=Vol+",
        "start_mod": "ctrl", "start_key": "f8",
        "stop_mod":  "ctrl", "stop_key":  "f9",
    },
    "Acer Nitro / Aspire": {
        "info": "F6=Touchpad  F7=Bright-  F8=Bright+",
        "start_mod": "ctrl", "start_key": "f9",
        "stop_mod":  "ctrl", "stop_key":  "f10",
    },
    "Custom / Other": {
        "info": "Pick any safe combination below",
        "start_mod": "ctrl", "start_key": "f9",
        "stop_mod":  "ctrl", "stop_key":  "f10",
    },
}

# ═══════════════════════════════════════════════════
#  CONFIG  (saved next to script, or home dir)
# ═══════════════════════════════════════════════════
def _config_path():
    try:
        base = os.path.dirname(os.path.abspath(__file__))
    except NameError:
        base = os.path.expanduser("~")
    return os.path.join(base, "autoscroll_config.json")

CONFIG_FILE = _config_path()

DEFAULT_CFG = {
    "speed":     3,
    "ticks_sec": 15,
    "threshold": 6,
    "delay":     3,
    "direction": "up",
    "preset":    "HP Victus 15-fb0",
    "start_mod": "ctrl",
    "start_key": "f9",
    "stop_mod":  "ctrl",
    "stop_key":  "f10",
    "topmost":   True,
}

def load_config():
    try:
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            return {**DEFAULT_CFG, **json.load(f)}
    except Exception:
        return dict(DEFAULT_CFG)

def save_config():
    d = {
        "speed":     int(speed_var.get()),
        "ticks_sec": int(tps_var.get()),
        "threshold": int(thresh_var.get()),
        "delay":     int(delay_var.get()),
        "direction": dir_var.get(),
        "preset":    preset_var.get(),
        "start_mod": start_mod_var.get(),
        "start_key": start_key_var.get(),
        "stop_mod":  stop_mod_var.get(),
        "stop_key":  stop_key_var.get(),
        "topmost":   topmost_var.get(),
    }
    try:
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(d, f, indent=2)
    except Exception:
        pass

UCFG = load_config()

# ═══════════════════════════════════════════════════
#  RUNTIME STATE
# ═══════════════════════════════════════════════════
running        = False
_scroll_thread = None
_mon_thread    = None
_last_x        = 0
_last_y        = 0
_mouse_ctrl    = None
_run_cfg       = {}   # snapshot of settings at start-time

# ═══════════════════════════════════════════════════
#  SCROLL + MONITOR WORKERS
# ═══════════════════════════════════════════════════
def _scroll_worker():
    global running, _last_x, _last_y
    interval  = 1.0 / max(1, _run_cfg["ticks_sec"])
    direction = 1 if _run_cfg["direction"] == "up" else -1
    while running:
        try:
            _mouse_ctrl.scroll(0, direction * _run_cfg["speed"])
            pos = _mouse_ctrl.position
            _last_x, _last_y = pos
        except Exception:
            pass
        time.sleep(interval)

def _monitor_worker():
    global running
    thr = _run_cfg["threshold"]
    while running:
        time.sleep(0.08)
        try:
            pos = _mouse_ctrl.position
            if abs(pos[0] - _last_x) > thr or abs(pos[1] - _last_y) > thr:
                running = False
                root.after(0, lambda: do_stop("Mouse moved — auto stopped"))
                break
        except Exception:
            continue

# ═══════════════════════════════════════════════════
#  CONTROL LOGIC
# ═══════════════════════════════════════════════════
def do_start():
    global running, _scroll_thread, _mon_thread, _last_x, _last_y, _mouse_ctrl, _run_cfg

    if running:
        return

    _run_cfg = {
        "speed":     max(1, int(speed_var.get())),
        "ticks_sec": max(1, int(tps_var.get())),
        "threshold": max(1, int(thresh_var.get())),
        "direction": dir_var.get(),
    }

    if PYNPUT_OK:
        _mouse_ctrl      = pmouse.Controller()
        pos              = _mouse_ctrl.position
        _last_x, _last_y = pos
        running          = True
        _ui_set(True)
        _pulse()
        _scroll_thread = threading.Thread(target=_scroll_worker, daemon=True)
        _mon_thread    = threading.Thread(target=_monitor_worker, daemon=True)
        _scroll_thread.start()
        _mon_thread.start()
    else:
        # pyautogui fallback (no mouse-stop detection in fallback mode)
        running = True
        _ui_set(True)
        _pulse()
        _set_status("Scrolling (fallback mode — mouse-stop disabled)", ok=None)
        _fallback_tick()

def _fallback_tick():
    if not running:
        return
    try:
        import pyautogui
        d = 1 if _run_cfg.get("direction", "up") == "up" else -1
        pyautogui.scroll(d * _run_cfg.get("speed", 3))
    except Exception:
        pass
    interval_ms = int(1000 / max(1, _run_cfg.get("ticks_sec", 15)))
    root.after(interval_ms, _fallback_tick)

def do_stop(reason="Stopped"):
    global running
    running = False
    _ui_set(False)
    _set_status(reason, ok=False)

def delayed_start():
    if running:
        return
    delay = int(delay_var.get())
    btn_start.config(state=tk.DISABLED)
    btn_stop.config(state=tk.DISABLED)

    def tick(n):
        if n <= 0:
            do_start()
            return
        _set_status(f"Starting in {n}s...  switch to your browser now!", ok=None)
        root.after(1000, tick, n - 1)

    tick(delay)

def do_toggle():
    root.after(0, do_stop if running else delayed_start)

# ═══════════════════════════════════════════════════
#  HOTKEY LISTENER
# ═══════════════════════════════════════════════════
_held     = set()
_listener = None

# These are the ACTIVE combos — updated by apply_hotkeys()
_combo_start = {"mod": UCFG["start_mod"], "key": UCFG["start_key"]}
_combo_stop  = {"mod": UCFG["stop_mod"],  "key": UCFG["stop_key"]}

def _mod_keys(mod_str):
    """Return set of pynput Key objects for a modifier string."""
    keys = set()
    for part in mod_str.lower().split("+"):
        if part == "ctrl":
            keys.update({pkeyboard.Key.ctrl_l, pkeyboard.Key.ctrl_r})
        elif part == "alt":
            keys.update({pkeyboard.Key.alt_l, pkeyboard.Key.alt_r})
        elif part == "shift":
            keys.update({pkeyboard.Key.shift_l, pkeyboard.Key.shift_r})
    return keys

def _get_pynput_key(key_str):
    """Safely return pynput Key for an Fx / special key string."""
    ks = key_str.lower()
    special = {
        "home":   pkeyboard.Key.home,
        "end":    pkeyboard.Key.end,
        "insert": pkeyboard.Key.insert,
        "delete": pkeyboard.Key.delete,
    }
    if ks in special:
        return special[ks]
    if ks.startswith("f") and ks[1:].isdigit():
        return getattr(pkeyboard.Key, ks, None)
    return None

def _on_press(key):
    _held.add(key)

    ctrl_held  = bool(_held & {pkeyboard.Key.ctrl_l,  pkeyboard.Key.ctrl_r})
    alt_held   = bool(_held & {pkeyboard.Key.alt_l,   pkeyboard.Key.alt_r})
    shift_held = bool(_held & {pkeyboard.Key.shift_l, pkeyboard.Key.shift_r})

    # --- start combo ---
    sm_keys = _mod_keys(_combo_start["mod"])
    sk      = _get_pynput_key(_combo_start["key"])
    if sk and key == sk and bool(_held & sm_keys):
        root.after(0, delayed_start)
        return

    # --- stop combo ---
    em_keys = _mod_keys(_combo_stop["mod"])
    ek      = _get_pynput_key(_combo_stop["key"])
    if ek and key == ek and bool(_held & em_keys):
        root.after(0, do_stop)
        return

    # --- Ctrl+Alt+S = always-on toggle backup ---
    if ctrl_held and alt_held:
        try:
            if key.char in ("s", "S"):
                root.after(0, do_toggle)
        except AttributeError:
            pass

def _on_release(key):
    _held.discard(key)

def _launch_listener():
    global _listener
    try:
        if _listener is not None:
            _listener.stop()
    except Exception:
        pass
    _listener = pkeyboard.Listener(
        on_press=_on_press,
        on_release=_on_release,
        daemon=True,
    )
    _listener.start()

def apply_hotkeys():
    global _combo_start, _combo_stop
    _combo_start = {"mod": start_mod_var.get(), "key": start_key_var.get()}
    _combo_stop  = {"mod": stop_mod_var.get(),  "key": stop_key_var.get()}
    save_config()
    if PYNPUT_OK:
        threading.Thread(target=_launch_listener, daemon=True).start()
    _update_hk_display()
    _set_status("Hotkeys updated & saved!", ok=True)

def apply_preset(name):
    p = PRESETS.get(name, PRESETS["Custom / Other"])
    start_mod_var.set(p["start_mod"])
    start_key_var.set(p["start_key"])
    stop_mod_var.set(p["stop_mod"])
    stop_key_var.set(p["stop_key"])
    preset_info_lbl.config(text=p["info"])

# ═══════════════════════════════════════════════════
#  COLOURS
# ═══════════════════════════════════════════════════
C = dict(
    bg       = "#0b0b13",
    panel    = "#13131e",
    card     = "#1a1a28",
    border   = "#25253a",
    accent   = "#6d28d9",
    accent_h = "#7c3aed",
    accent2  = "#a855f7",
    green    = "#22c55e",
    green_d  = "#15803d",
    red      = "#ef4444",
    amber    = "#f59e0b",
    blue     = "#3b82f6",
    cyan     = "#06b6d4",
    txt      = "#f1f5f9",
    txt2     = "#94a3b8",
    txt3     = "#475569",
    brand    = "#a855f7",
)

# ═══════════════════════════════════════════════════
#  ROOT WINDOW
# ═══════════════════════════════════════════════════
root = tk.Tk()
root.title("AutoScroll v2.1  |  @HVCREALM")
root.resizable(False, False)
root.configure(bg=C["bg"])

W, H = 470, 630
sw = root.winfo_screenwidth()
sh = root.winfo_screenheight()
root.geometry(f"{W}x{H}+{(sw - W)//2}+{(sh - H)//2}")

# topmost — Windows: works perfectly. Linux: best-effort.
def _apply_topmost():
    root.attributes("-topmost", topmost_var.get())

# ── vars (declared before any widget that references them) ────────────────────
dir_var       = tk.StringVar(value=UCFG["direction"])
speed_var     = tk.DoubleVar(value=UCFG["speed"])
tps_var       = tk.DoubleVar(value=UCFG["ticks_sec"])
thresh_var    = tk.DoubleVar(value=UCFG["threshold"])
delay_var     = tk.DoubleVar(value=UCFG["delay"])
preset_var    = tk.StringVar(value=UCFG["preset"])
start_mod_var = tk.StringVar(value=UCFG["start_mod"])
start_key_var = tk.StringVar(value=UCFG["start_key"])
stop_mod_var  = tk.StringVar(value=UCFG["stop_mod"])
stop_key_var  = tk.StringVar(value=UCFG["stop_key"])
topmost_var   = tk.BooleanVar(value=UCFG["topmost"])

_apply_topmost()

# ── ttk style ─────────────────────────────────────
sty = ttk.Style()
sty.theme_use("clam")
sty.configure("S.Horizontal.TScale",
               troughcolor=C["border"], background=C["accent"],
               sliderlength=22, sliderthickness=13, borderwidth=0)
sty.map("S.Horizontal.TScale", background=[("active", C["accent_h"])])
sty.configure("TNotebook",     background=C["bg"],   borderwidth=0)
sty.configure("TNotebook.Tab", background=C["card"], foreground=C["txt2"],
               padding=[14, 6], font=_font(9))
sty.map("TNotebook.Tab",
        background=[("selected", C["accent"])],
        foreground=[("selected", "white")])
sty.configure("TMenubutton",   background=C["border"], foreground=C["txt"],
               relief=tk.FLAT, font=_font(9))

# ═══════════════════════════════════════════════════
#  HEADER
# ═══════════════════════════════════════════════════
hdr = tk.Frame(root, bg=C["panel"])
hdr.pack(fill=tk.X)
tk.Frame(hdr, bg=C["accent"], height=3).pack(fill=tk.X)

inner = tk.Frame(hdr, bg=C["panel"], pady=12, padx=20)
inner.pack(fill=tk.X)

left = tk.Frame(inner, bg=C["panel"])
left.pack(side=tk.LEFT)

tk.Label(left, text="AutoScroll", bg=C["panel"], fg=C["txt"],
         font=_font(22, "bold")).pack(anchor="w")

brand_row = tk.Frame(left, bg=C["panel"])
brand_row.pack(anchor="w")
tk.Label(brand_row, text="Made by ",
         bg=C["panel"], fg=C["txt3"], font=_font(8)).pack(side=tk.LEFT)
tk.Label(brand_row, text="Harsh Vardhan Chopra",
         bg=C["panel"], fg=C["txt2"], font=_font(8, "bold")).pack(side=tk.LEFT)
tk.Label(brand_row, text="  |  ",
         bg=C["panel"], fg=C["txt3"], font=_font(8)).pack(side=tk.LEFT)
tk.Label(brand_row, text="@HVCREALM",
         bg=C["panel"], fg=C["brand"], font=_font(8, "bold")).pack(side=tk.LEFT)

right = tk.Frame(inner, bg=C["panel"])
right.pack(side=tk.RIGHT, anchor="n", pady=(4, 0))

tk.Label(right, text="v2.1", bg=C["accent"], fg="white",
         font=_font(8, "bold"), padx=7, pady=3).pack()

# status dot
dot_cv = tk.Canvas(right, width=12, height=12, bg=C["panel"], highlightthickness=0)
dot_cv.pack(pady=(6, 0))
_dot = dot_cv.create_oval(1, 1, 11, 11, fill=C["red"], outline="")

def set_dot(color):
    dot_cv.itemconfig(_dot, fill=color)

# ═══════════════════════════════════════════════════
#  STATUS BAR
# ═══════════════════════════════════════════════════
sb = tk.Frame(root, bg=C["card"], pady=10, padx=20,
              highlightbackground=C["border"], highlightthickness=1)
sb.pack(fill=tk.X, padx=14, pady=(12, 0))

status_lbl = tk.Label(sb, text="Ready  —  configure below and click Start",
                        bg=C["card"], fg=C["txt2"],
                        font=_font(9), anchor="w", wraplength=310)
status_lbl.pack(side=tk.LEFT, fill=tk.X, expand=True)

dir_ind = tk.Label(sb, text="Idle", bg=C["card"], fg=C["txt3"],
                    font=_font(9, "bold"))
dir_ind.pack(side=tk.RIGHT)

def _set_status(msg, ok=True):
    color = C["green"] if ok is True else C["amber"] if ok is None else C["txt2"]
    status_lbl.config(text=msg, fg=color)

# ═══════════════════════════════════════════════════
#  NOTEBOOK
# ═══════════════════════════════════════════════════
nb = ttk.Notebook(root)
nb.pack(fill=tk.BOTH, expand=True, padx=14, pady=(10, 0))

tab_main    = tk.Frame(nb, bg=C["card"])
tab_hotkeys = tk.Frame(nb, bg=C["card"])
tab_about   = tk.Frame(nb, bg=C["card"])

nb.add(tab_main,    text=f"  {G_START} Control  ")
nb.add(tab_hotkeys, text=f"  {G_KEY} Hotkeys  ")
nb.add(tab_about,   text=f"  {G_INFO} About    ")

# ═══════════════════════════════════════════════════
#  TAB 1 — CONTROL
# ═══════════════════════════════════════════════════
def _section(parent, text):
    tk.Label(parent, text=text, bg=C["card"], fg=C["txt3"],
             font=_font(7, "bold"), anchor="w").pack(fill=tk.X, padx=16, pady=(14, 2))

def _divider(parent):
    tk.Frame(parent, bg=C["border"], height=1).pack(fill=tk.X, padx=16, pady=(10, 8))

def make_slider(parent, label, var, lo, hi, row):
    tk.Label(parent, text=label, bg=C["card"], fg=C["txt2"],
             font=_font(9), anchor="w", width=20
             ).grid(row=row, column=0, sticky="w", pady=5, padx=(16, 0))
    ttk.Scale(parent, variable=var, from_=lo, to=hi,
              orient=tk.HORIZONTAL, length=185,
              style="S.Horizontal.TScale").grid(row=row, column=1, padx=6)
    vl = tk.Label(parent, bg=C["card"], fg=C["accent2"],
                  font=_font(10, "bold"), width=4, anchor="e")
    vl.grid(row=row, column=2, sticky="e", padx=(0, 16))
    def upd(*_): vl.config(text=str(int(var.get())))
    var.trace_add("write", upd)
    upd()

_section(tab_main, "SCROLL SETTINGS")
sl_grid = tk.Frame(tab_main, bg=C["card"])
sl_grid.pack(fill=tk.X)
sl_grid.columnconfigure(1, weight=1)
make_slider(sl_grid, "Scroll speed",      speed_var,  1, 20, 0)
make_slider(sl_grid, "Ticks / second",    tps_var,    3, 40, 1)
make_slider(sl_grid, "Mouse stop (px)",   thresh_var, 2, 30, 2)
make_slider(sl_grid, "Start delay (sec)", delay_var,  0, 10, 3)

_divider(tab_main)
_section(tab_main, "DIRECTION")

dir_row = tk.Frame(tab_main, bg=C["card"])
dir_row.pack(fill=tk.X, padx=16)

_btn_kw = dict(font=_font(9, "bold"), relief=tk.FLAT, padx=16, pady=5,
               cursor="hand2", bd=0,
               activebackground=C["accent_h"], activeforeground="white")

dir_btn_up = dir_btn_down = None   # forward-declared

def set_dir(val):
    dir_var.set(val)
    dir_btn_up.config(
        bg=C["accent"] if val == "up"   else C["border"],
        fg="white"      if val == "up"   else C["txt2"])
    dir_btn_down.config(
        bg=C["accent"] if val == "down" else C["border"],
        fg="white"      if val == "down" else C["txt2"])

dir_btn_up = tk.Button(
    dir_row, text=f"{G_UP}  Up",
    command=lambda: set_dir("up"),
    bg=C["accent"] if UCFG["direction"] == "up"   else C["border"],
    fg="white"      if UCFG["direction"] == "up"   else C["txt2"],
    **_btn_kw)
dir_btn_up.pack(side=tk.LEFT, padx=(0, 5))

dir_btn_down = tk.Button(
    dir_row, text=f"{G_DOWN}  Down",
    command=lambda: set_dir("down"),
    bg=C["accent"] if UCFG["direction"] == "down" else C["border"],
    fg="white"      if UCFG["direction"] == "down" else C["txt2"],
    **_btn_kw)
dir_btn_down.pack(side=tk.LEFT)

_divider(tab_main)
_section(tab_main, "OPTIONS")

opt_row = tk.Frame(tab_main, bg=C["card"])
opt_row.pack(fill=tk.X, padx=16)

tk.Label(opt_row, text="Window on top:", bg=C["card"], fg=C["txt2"],
         font=_font(9), width=15, anchor="w").pack(side=tk.LEFT)
tk.Checkbutton(
    opt_row, variable=topmost_var,
    command=_apply_topmost,
    bg=C["card"], fg=C["txt2"],
    selectcolor=C["border"],
    activebackground=C["card"],
    font=_font(9),
    text="Keep above other windows"
).pack(side=tk.LEFT)

os_row = tk.Frame(tab_main, bg=C["card"])
os_row.pack(fill=tk.X, padx=16, pady=(8, 0))
os_name = f"Windows {platform.release()}" if IS_WINDOWS else f"Linux ({platform.release()})"
tk.Label(os_row, text=f"Detected OS:  {os_name}", bg=C["card"], fg=C["txt3"],
         font=_font(8)).pack(side=tk.LEFT)

# ═══════════════════════════════════════════════════
#  TAB 2 — HOTKEYS
# ═══════════════════════════════════════════════════
_section(tab_hotkeys, "LAPTOP PRESET")

pr_row = tk.Frame(tab_hotkeys, bg=C["card"])
pr_row.pack(fill=tk.X, padx=16)

preset_om = ttk.OptionMenu(pr_row, preset_var, preset_var.get(),
                            *PRESETS.keys(), command=apply_preset)
preset_om.config(width=26)
preset_om.pack(side=tk.LEFT)

preset_info_lbl = tk.Label(pr_row, text=PRESETS[UCFG["preset"]]["info"],
                             bg=C["card"], fg=C["txt3"],
                             font=(MONO, 7), padx=10)
preset_info_lbl.pack(side=tk.LEFT)

_divider(tab_hotkeys)
_section(tab_hotkeys, "CUSTOM HOTKEYS")

hk_grid = tk.Frame(tab_hotkeys, bg=C["card"])
hk_grid.pack(fill=tk.X, padx=16)

def _hk_row(parent, label, mod_var, key_var, row):
    tk.Label(parent, text=label, bg=C["card"], fg=C["txt2"],
             font=_font(9), width=12, anchor="w"
             ).grid(row=row, column=0, sticky="w", pady=6)
    tk.Label(parent, text="Mod:", bg=C["card"], fg=C["txt3"],
             font=_font(8)).grid(row=row, column=1, padx=(8, 2))
    ttk.OptionMenu(parent, mod_var, mod_var.get(),
                   *MODIFIER_LABELS).grid(row=row, column=2)
    tk.Label(parent, text="Key:", bg=C["card"], fg=C["txt3"],
             font=_font(8)).grid(row=row, column=3, padx=(10, 2))
    ttk.OptionMenu(parent, key_var, key_var.get(),
                   *SAFE_KEYS).grid(row=row, column=4)

_hk_row(hk_grid, "Start scroll:", start_mod_var, start_key_var, 0)
_hk_row(hk_grid, "Stop scroll:",  stop_mod_var,  stop_key_var,  1)

tk.Label(tab_hotkeys,
         text="Ctrl+Alt+S is always available as a toggle backup.",
         bg=C["card"], fg=C["txt3"], font=_font(8), anchor="w"
         ).pack(fill=tk.X, padx=16, pady=(10, 0))

tk.Button(tab_hotkeys, text=f"{G_TICK}  Apply & Save Hotkeys",
          command=apply_hotkeys,
          bg=C["accent"], fg="white", font=_font(10, "bold"),
          relief=tk.FLAT, padx=16, pady=8, cursor="hand2", bd=0,
          activebackground=C["accent_h"], activeforeground="white"
          ).pack(pady=(14, 0))

hk_display_lbl = tk.Label(tab_hotkeys, bg=C["card"], fg=C["cyan"],
                            font=(MONO, 8), anchor="w")
hk_display_lbl.pack(fill=tk.X, padx=16, pady=(8, 2))

def _update_hk_display(*_):
    sm = start_mod_var.get().upper()
    sk = start_key_var.get().upper()
    em = stop_mod_var.get().upper()
    ek = stop_key_var.get().upper()
    hk_display_lbl.config(
        text=f"Start: {sm}+{sk}    Stop: {em}+{ek}    Toggle: CTRL+ALT+S")

_update_hk_display()
for v in (start_mod_var, start_key_var, stop_mod_var, stop_key_var):
    v.trace_add("write", _update_hk_display)

pynput_status = (
    f"{G_OK}  pynput installed — global hotkeys active (no admin needed)"
    if PYNPUT_OK else
    f"{G_WARN}  Run:  pip install pynput   then restart"
)
tk.Label(tab_hotkeys, text=pynput_status, bg=C["card"],
         fg=C["green"] if PYNPUT_OK else C["amber"],
         font=_font(8, "bold"), anchor="w"
         ).pack(fill=tk.X, padx=16, pady=(4, 12))

# Linux-specific note
if IS_LINUX:
    tk.Label(tab_hotkeys,
             text="Linux: hotkeys work on X11. Wayland may need xdotool.",
             bg=C["card"], fg=C["amber"], font=_font(7), anchor="w"
             ).pack(fill=tk.X, padx=16, pady=(0, 6))

# ═══════════════════════════════════════════════════
#  TAB 3 — ABOUT
# ═══════════════════════════════════════════════════
ab = tk.Frame(tab_about, bg=C["card"])
ab.pack(expand=True, fill=tk.BOTH, padx=20, pady=20)

tk.Label(ab, text="AutoScroll",
         bg=C["card"], fg=C["txt"], font=_font(24, "bold")).pack()
tk.Label(ab, text="Version 2.1  —  Windows + Linux Universal Edition",
         bg=C["card"], fg=C["txt3"], font=_font(9)).pack()

tk.Frame(ab, bg=C["border"], height=1).pack(fill=tk.X, pady=14)

tk.Label(ab, text="Made with love by",
         bg=C["card"], fg=C["txt3"], font=_font(10)).pack()
tk.Label(ab, text="Harsh Vardhan Chopra",
         bg=C["card"], fg=C["txt"], font=_font(15, "bold")).pack(pady=(2, 0))
tk.Label(ab, text="@HVCREALM",
         bg=C["card"], fg=C["brand"], font=_font(13, "bold")).pack()

tk.Frame(ab, bg=C["border"], height=1).pack(fill=tk.X, pady=14)

about_lines = (
    "Works on any laptop, any OS, any browser.\n"
    "Simulates middle-click wheel scroll — works even\n"
    "where arrow keys and scrollbars are blocked.\n\n"
    "Stops automatically when you move your mouse.\n"
    "Fully customisable: speed, direction, delay,\n"
    "hotkeys, and laptop-specific presets.\n\n"
    "Settings saved automatically across launches."
)
tk.Label(ab, text=about_lines, bg=C["card"], fg=C["txt2"],
         font=_font(9), justify="center").pack()

tk.Frame(ab, bg=C["border"], height=1).pack(fill=tk.X, pady=14)

compat_text = "Windows 10/11  |  Ubuntu / Debian / Fedora / Arch"
tk.Label(ab, text=compat_text, bg=C["card"], fg=C["cyan"],
         font=_font(8)).pack()
tk.Label(ab, text="pip install pynput   (no admin / sudo required)",
         bg=C["border"], fg=C["txt2"],
         font=(MONO, 9), padx=10, pady=5).pack(pady=(8, 0))

# ═══════════════════════════════════════════════════
#  UI HELPERS  (defined after all widgets)
# ═══════════════════════════════════════════════════
_pulse_on = False

def _pulse():
    global _pulse_on
    if not running:
        return
    _pulse_on = not _pulse_on
    set_dot(C["green"] if _pulse_on else C["green_d"])
    root.after(500, _pulse)

def _ui_set(is_running):
    if is_running:
        set_dot(C["green"])
        btn_start.config(state=tk.DISABLED, bg=C["border"], fg=C["txt3"])
        btn_stop.config(state=tk.NORMAL,   bg=C["red"],    fg="white")
        arrow = G_UP if dir_var.get() == "up" else G_DOWN
        dir_ind.config(text=f"{arrow} Scrolling", fg=C["green"])
        _set_status("Scrolling  •  move mouse to stop", ok=True)
    else:
        set_dot(C["red"])
        btn_start.config(state=tk.NORMAL,  bg=C["accent"], fg="white")
        btn_stop.config(state=tk.DISABLED, bg=C["border"], fg=C["txt3"])
        dir_ind.config(text="Idle", fg=C["txt3"])

# ═══════════════════════════════════════════════════
#  ACTION BUTTONS  (always visible)
# ═══════════════════════════════════════════════════
bf = tk.Frame(root, bg=C["bg"], pady=14)
bf.pack()

btn_start = tk.Button(bf, text=f"{G_START}   Start",
                       command=delayed_start,
                       bg=C["accent"], fg="white",
                       font=_font(12, "bold"),
                       relief=tk.FLAT, padx=28, pady=12,
                       cursor="hand2", bd=0,
                       activebackground=C["accent_h"], activeforeground="white")
btn_start.grid(row=0, column=0, padx=10)

btn_stop = tk.Button(bf, text=f"{G_STOP}   Stop",
                      command=do_stop,
                      bg=C["border"], fg=C["txt3"],
                      font=_font(12, "bold"),
                      relief=tk.FLAT, padx=28, pady=12,
                      cursor="hand2", bd=0, state=tk.DISABLED,
                      activebackground="#1f2937", activeforeground="white")
btn_stop.grid(row=0, column=1, padx=10)

tk.Label(root,
         text="@HVCREALM  |  move mouse to auto-stop  |  settings auto-saved",
         bg=C["bg"], fg=C["txt3"], font=_font(7)).pack(pady=(0, 8))

# ═══════════════════════════════════════════════════
#  INIT — apply saved combos & launch listener
# ═══════════════════════════════════════════════════
# These MUST be set here (not in the listener block above)
# so hotkeys loaded from config are active immediately.
_combo_start = {"mod": UCFG["start_mod"], "key": UCFG["start_key"]}
_combo_stop  = {"mod": UCFG["stop_mod"],  "key": UCFG["stop_key"]}

if PYNPUT_OK:
    threading.Thread(target=_launch_listener, daemon=True).start()

root.protocol("WM_DELETE_WINDOW", lambda: (save_config(), root.destroy()))

root.mainloop()
