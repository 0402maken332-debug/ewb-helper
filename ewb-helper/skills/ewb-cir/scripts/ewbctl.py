"""Drive Electronics Workbench 5.12 without clicks: open, simulate, DC Operating Point as text, close.

Windows only, standard library only (ctypes/Win32). Everything goes to EWB as window messages,
so the mouse, keyboard and screen are not used and other windows may cover EWB.

  python ewbctl.py run circuit.ewb                 # DC Operating Point as JSON, then close
  python ewbctl.py batch out\\*.ewb                 # one JSON line per file
  python ewbctl.py open circuit.ewb                # keep it open, then:
  python ewbctl.py sim 2 ; python ewbctl.py toggle ; python ewbctl.py dc ; python ewbctl.py close
"""
import argparse
import ctypes
import ctypes.wintypes as W
import glob
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import time

CANDIDATES = [Path.home() / 'Downloads' / 'EWB512', Path.home() / 'Desktop' / 'EWB512', Path('C:/EWB512'),
              Path('C:/Program Files (x86)/EWB512'), Path('C:/Program Files/EWB512')]
# Analysis menu IDs of EWB 5.12. Activate/Pause/Stop as WM_COMMAND are ignored by EWB:
# the on-screen power switch (SimSwitch) and Pause button (PauseSwitch) are pressed instead.
DC_OPERATING_POINT, ANALYSIS_GRAPHS = 1030, 1035
WM_CLOSE, WM_COMMAND, BM_CLICK = 0x0010, 0x0111, 0x00F5
WM_LBUTTONDOWN, WM_LBUTTONUP = 0x0201, 0x0202
LVM_GETITEMCOUNT, LVM_GETITEMTEXTA, SB_GETTEXTA, SB_GETPARTS = 0x1004, 0x102D, 0x0402, 0x0406

if sys.platform == 'win32':
    u, k = ctypes.windll.user32, ctypes.windll.kernel32
    H = W.HANDLE
    u.SendMessageW.argtypes = [W.HWND, W.UINT, W.WPARAM, W.LPARAM]
    u.SendMessageW.restype = ctypes.c_ssize_t
    k.OpenProcess.restype = H
    k.VirtualAllocEx.restype = ctypes.c_void_p
    k.VirtualAllocEx.argtypes = [H, ctypes.c_void_p, ctypes.c_size_t, W.DWORD, W.DWORD]
    k.VirtualFreeEx.argtypes = [H, ctypes.c_void_p, ctypes.c_size_t, W.DWORD]
    k.WriteProcessMemory.argtypes = k.ReadProcessMemory.argtypes = [
        H, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_void_p]
    k.CloseHandle.argtypes = [H]
    ENUM = ctypes.WINFUNCTYPE(W.BOOL, W.HWND, W.LPARAM)


def find_exe():
    """EWB_EXE if set, else WEWB32.EXE in a usual EWB512 folder."""
    if os.environ.get('EWB_EXE'):
        return Path(os.environ['EWB_EXE'])
    found = [folder / 'WEWB32.EXE' for folder in CANDIDATES if (folder / 'WEWB32.EXE').exists()]
    return found[0] if found else Path('WEWB32.EXE')


def text(h):
    b = ctypes.create_unicode_buffer(512)
    u.GetWindowTextW(h, b, 512)
    return b.value


def cls(h):
    b = ctypes.create_unicode_buffer(256)
    u.GetClassNameW(h, b, 256)
    return b.value


def pid_of(h):
    p = W.DWORD()
    u.GetWindowThreadProcessId(h, ctypes.byref(p))
    return p.value


def tops():
    out = []
    u.EnumWindows(ENUM(lambda h, l: out.append(h) or True), 0)
    return [h for h in out if u.IsWindowVisible(h)]


def kids(h):
    out = []
    u.EnumChildWindows(h, ENUM(lambda c, l: out.append(c) or True), 0)
    return out


def child(h, class_name):
    found = [c for c in kids(h) if cls(c) == class_name and u.IsWindowVisible(c)]
    return found[-1] if found else None


def main_window():
    found = [h for h in tops() if cls(h) == 'ewb5']
    return found[0] if found else None


def dialogs(pid):
    """Visible message boxes of the EWB process as (hwnd, text)."""
    return [(h, ' | '.join(t for t in map(text, kids(h)) if t)) for h in tops()
            if pid_of(h) == pid and cls(h) == '#32770' and text(h)]


def click(dialog, *labels):
    for c in kids(dialog):
        if cls(c) == 'Button' and text(c).replace('&', '').strip().lower() in labels:
            u.SendMessageW(c, BM_CLICK, 0, 0)
            return True
    return False


def press(control):
    r = W.RECT()
    u.GetClientRect(control, ctypes.byref(r))
    point = (r.bottom // 2 << 16) | (r.right * 3 // 4)
    u.PostMessageW(control, WM_LBUTTONDOWN, 1, point)
    time.sleep(0.05)
    u.PostMessageW(control, WM_LBUTTONUP, 0, point)


def wait(predicate, timeout, step=0.2):
    end = time.time() + timeout
    while time.time() < end:
        value = predicate()
        if value:
            return value
        time.sleep(step)
    return None


class Remote:
    """A scratch buffer inside EWB (a 32-bit process) for list view / status bar text."""

    def __init__(self, h, size=4096):
        self.process = k.OpenProcess(0x0438, False, pid_of(h))  # VM_OPERATION|READ|WRITE|QUERY_INFORMATION
        self.address = k.VirtualAllocEx(self.process, None, size, 0x3000, 0x04)
        if not self.address:
            raise OSError('cannot allocate memory in the EWB process')

    def write(self, data, offset=0):
        k.WriteProcessMemory(self.process, self.address + offset, data, len(data), None)

    def read(self, offset, size):
        b = ctypes.create_string_buffer(size)
        k.ReadProcessMemory(self.process, self.address + offset, b, size, None)
        return b.value.decode('mbcs')

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        k.VirtualFreeEx(self.process, self.address, 0, 0x8000)
        k.CloseHandle(self.process)


def status(h):
    """Status bar parts: [message, simulated time, temperature, ...]."""
    bar = child(h, 'msctls_statusbar32')
    with Remote(h) as r:
        return [(u.SendMessageW(bar, SB_GETTEXTA, i, r.address + 64), r.read(64, 512))[1]
                for i in range(u.SendMessageW(bar, SB_GETPARTS, 0, 0))]


def list_rows(h, view, columns=2):
    with Remote(h) as r:
        rows = []
        for i in range(u.SendMessageW(view, LVM_GETITEMCOUNT, 0, 0)):
            row = []
            for column in range(columns):
                # 32-bit LVITEMA: mask=LVIF_TEXT, iItem, iSubItem, state, stateMask, pszText, cchTextMax...
                r.write(struct.pack('<10I', 1, i, column, 0, 0, r.address + 64, 1024, 0, 0, 0))
                u.SendMessageW(view, LVM_GETITEMTEXTA, i, r.address)
                row.append(r.read(64, 1024))
            rows.append(row)
        return rows


def short_path(path):
    b = ctypes.create_unicode_buffer(260)
    if not k.GetShortPathNameW(str(Path(path).resolve()), b, 260):
        raise FileNotFoundError(path)
    return b.value


def circuit_window(h, name=None):
    for c in kids(h):
        t = text(c).upper()
        if cls(c) == 'WindowMain' and u.IsWindowVisible(c) and t.endswith('.EWB') and (not name or t == name):
            return c
    return None


def launch(path=None, timeout=20):
    """Start EWB (optionally opening a file); returns the main window handle."""
    if main_window():
        raise RuntimeError('EWB is already running: close it first (ewbctl.py close)')
    exe = find_exe()
    if not exe.exists():
        raise FileNotFoundError('WEWB32.EXE not found: set EWB_EXE to its full path')
    # Started from a sandboxed/console parent EWB stops in init ("internal error ewbinit.2769");
    # started through Explorer it works. Its command line takes an 8.3 path.
    arg = ' ' + short_path(path) if path else ''
    launcher = Path(tempfile.gettempdir()) / 'ewbctl_launch.cmd'
    launcher.write_text(f'@start "" /D "{exe.parent}" "{exe}"{arg}\r\n', encoding='mbcs')
    subprocess.run(['explorer.exe', str(launcher)])
    h = wait(main_window, timeout)
    if not h:
        raise RuntimeError('EWB main window did not appear')
    if path:
        name = Path(short_path(path)).name.upper()
        if not wait(lambda: circuit_window(h, name), timeout):
            raise RuntimeError(f'{name} did not open; EWB says: {dialogs(pid_of(h))}')
    time.sleep(0.5)
    return h


def simulate(h, seconds):
    """Switch the simulation on, run `seconds` of real time, pause. Returns (simulated time, EWB messages)."""
    press(child(h, 'SimSwitch'))
    time.sleep(seconds)
    press(child(h, 'PauseSwitch'))
    time.sleep(0.4)
    parts = status(h)
    return (parts[1] if len(parts) > 1 else ''), [m for _, m in dialogs(pid_of(h))]


def menu(h, item, top=3):
    """Choose a menu item. EWB enables Analysis items only on WM_INITMENU/WM_INITMENUPOPUP."""
    bar = u.GetMenu(h)
    u.SendMessageW(h, 0x0116, bar, 0)
    u.SendMessageW(h, 0x0117, u.GetSubMenu(bar, top), top)
    u.PostMessageW(h, WM_COMMAND, item, 0)


def dc_operating_point(h, timeout=15):
    """Run Analysis > DC Operating Point (simulation switched off) and return {node/branch: value}.
    Nodes are EWB's own numbers. Hides the graph window afterwards."""
    menu(h, DC_OPERATING_POINT)
    view = wait(lambda: (lambda v: v if v and u.SendMessageW(v, LVM_GETITEMCOUNT, 0, 0) else None)(
        child(h, 'SysListView32')), timeout)
    if not view:
        raise RuntimeError(f'DC Operating Point gave no table; EWB says: {dialogs(pid_of(h))}')
    rows = dict(list_rows(h, view))
    grapher = child(h, 'EwbGrapherWindow')
    if grapher:
        u.ShowWindow(grapher, 0)
    return rows


def close(h, timeout=10):
    """Close EWB without saving."""
    pid = pid_of(h)
    u.PostMessageW(h, WM_CLOSE, 0, 0)
    end = time.time() + timeout
    while time.time() < end:
        if not main_window():
            return True
        for d, _ in dialogs(pid):
            click(d, 'no', 'нет', 'ok')
        time.sleep(0.2)
    raise RuntimeError('EWB did not close')


def run(path):
    """One circuit: open, DC Operating Point, close. Returns a result dict."""
    h = launch(path)
    try:
        return {'file': str(path), 'dc': dc_operating_point(h)}
    finally:
        close(h)


def running():
    h = main_window()
    if not h:
        raise RuntimeError('EWB is not running (ewbctl.py open file.ewb)')
    return h


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest='cmd', required=True)
    sub.add_parser('run', help='open, DC Operating Point, close').add_argument('file')
    sub.add_parser('batch', help='run for many files').add_argument('files', nargs='+')
    sub.add_parser('open').add_argument('file', nargs='?')
    sub.add_parser('sim', help='power on, wait, pause; prints simulated time and EWB messages').add_argument(
        'seconds', type=float)
    for name in ('dc', 'toggle', 'pause', 'graphs', 'status', 'close'):
        sub.add_parser(name)
    a = parser.parse_args()
    try:
        if a.cmd == 'run':
            print(json.dumps(run(a.file), ensure_ascii=False))
        elif a.cmd == 'batch':
            for f in [f for pattern in a.files for f in (sorted(glob.glob(pattern)) or [pattern])]:
                print(json.dumps(run(f), ensure_ascii=False), flush=True)
        elif a.cmd == 'open':
            launch(a.file)
        elif a.cmd == 'sim':
            sim_time, messages = simulate(running(), a.seconds)
            print(json.dumps({'sim_time': sim_time, 'messages': messages}, ensure_ascii=False))
        elif a.cmd == 'dc':
            print(json.dumps(dc_operating_point(running()), ensure_ascii=False, indent=1))
        elif a.cmd == 'toggle':
            press(child(running(), 'SimSwitch'))
        elif a.cmd == 'pause':
            press(child(running(), 'PauseSwitch'))
        elif a.cmd == 'graphs':
            menu(running(), ANALYSIS_GRAPHS)
        elif a.cmd == 'status':
            h = running()
            c = circuit_window(h)
            print(json.dumps({'circuit': text(c) if c else None, 'status': status(h),
                              'dialogs': [m for _, m in dialogs(pid_of(h))]}, ensure_ascii=False))
        else:
            close(running())
    except (RuntimeError, OSError) as e:
        parser.exit(1, f'Error: {e}\n')


if __name__ == '__main__':
    main()
