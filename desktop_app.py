# -*- coding: utf-8 -*-
"""
Piyasa Takip — Windows Masaüstü Uygulaması (pywebview / WebView2 + Sistem Tepsisi)
Pencereyi kapattığında (X) uygulama saatin yanındaki sistem tepsisine küçülür;
6 sn canlı coin akışı ve alarmlar arka planda çalışmaya devam eder.
"""
import os
import socket
import sys
import threading
import time
from http.server import ThreadingHTTPServer

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if getattr(sys, "frozen", False):
    BASE_DIR = os.path.dirname(sys.executable)
    RESOURCE_DIR = getattr(sys, "_MEIPASS", BASE_DIR)
else:
    RESOURCE_DIR = BASE_DIR

if RESOURCE_DIR not in sys.path:
    sys.path.insert(0, RESOURCE_DIR)

if sys.stdout is None:
    sys.stdout = open(os.devnull, "w", encoding="utf-8")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w", encoding="utf-8")

import webview

try:
    import pystray
    from PIL import Image
    HAS_TRAY = True
except Exception:
    HAS_TRAY = False

from assets import FILTER_TABS, build_catalog
from db import DATA_DIR, get_meta, init_db, sync_catalog
from fetcher import run_fetch
from server import AppHandler, STOP_EVENT, auto_refresh_loop

BIND_HOST = "0.0.0.0"
LOCAL_HOST = "127.0.0.1"
PREFERRED_PORT = 8080
ICON_PATH = os.path.join(RESOURCE_DIR, "piyasa_takip.ico")
STORAGE_DIR = os.path.join(DATA_DIR, "webview_storage")

_QUITTING = False
_TRAY_ICON = None
_MUTEX_HANDLE = None


def _acquire_single_instance_lock() -> bool:
    """Windows Named Mutex ile aynı anda birden fazla desktop_app.py çalışmasını engeller."""
    global _MUTEX_HANDLE
    if os.name != "nt":
        return True
    try:
        import ctypes
        kernel32 = ctypes.windll.kernel32
        handle = kernel32.CreateMutexW(None, False, "Local\\PiyasaAnalizTakip_SingleInstance_v1")
        if not handle:
            return True
        if kernel32.GetLastError() == 183:  # ERROR_ALREADY_EXISTS
            kernel32.CloseHandle(handle)
            return False
        _MUTEX_HANDLE = handle
        return True
    except Exception:
        return True


def _find_free_port(preferred: int = PREFERRED_PORT) -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        try:
            s.bind((BIND_HOST, preferred))
            return preferred
        except OSError:
            pass
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind((BIND_HOST, 0))
        return s.getsockname()[1]


def _is_port_live(port: int = PREFERRED_PORT, timeout: float = 0.5) -> bool:
    try:
        with socket.create_connection((LOCAL_HOST, port), timeout=timeout):
            return True
    except OSError:
        return False


def _start_local_server() -> tuple[ThreadingHTTPServer | None, int]:
    # Sunucu zaten port 8080'de çalışıyorsa (ör. web/mobil sunucusu), ikinci bir
    # çakışan sunucu açmak yerine doğrudan aynı canlı sunucuya bağlan.
    if _is_port_live(PREFERRED_PORT):
        return None, PREFERRED_PORT

    init_db()
    sync_catalog(build_catalog())
    meta = get_meta(FILTER_TABS)
    if meta["priced_count"] == 0:
        run_fetch(verbose=False)

    port = _find_free_port(PREFERRED_PORT)
    httpd = ThreadingHTTPServer((BIND_HOST, port), AppHandler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    threading.Thread(target=auto_refresh_loop, daemon=True).start()
    return httpd, port


def _wait_ready(port: int, timeout: float = 5.0) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with socket.create_connection((LOCAL_HOST, port), timeout=0.4):
                return
        except OSError:
            time.sleep(0.1)


def main() -> None:
    global _QUITTING, _TRAY_ICON
    if not _acquire_single_instance_lock():
        try:
            import ctypes
            ctypes.windll.user32.MessageBoxW(
                0,
                "Piyasa Analiz Takip zaten çalışıyor.\nSistem tepsisindeki (saatin yanı) simgeden açabilirsin.",
                "Piyasa Analiz Takip",
                0x40,
            )
        except Exception:
            pass
        return
    os.makedirs(STORAGE_DIR, exist_ok=True)
    STOP_EVENT.clear()

    httpd, port = _start_local_server()
    _wait_ready(port)

    url = f"http://{LOCAL_HOST}:{port}/"
    window = webview.create_window(
        title="Piyasa Analiz Takip",
        url=url,
        width=1420,
        height=880,
        min_size=(380, 600),
        background_color="#0c0f16",
        resizable=True,
        maximized=True,
        text_select=True,
    )

    def _on_closing():
        if HAS_TRAY and not _QUITTING:
            try:
                window.hide()
                return False  # Kapatmak yerine sistem tepsisine gizle
            except Exception:
                return True
        return True

    window.events.closing += _on_closing

    if HAS_TRAY and os.path.isfile(ICON_PATH):
        def _show(_icon=None, _item=None):
            try:
                window.show()
                window.restore()
            except Exception:
                pass

        def _quit(icon=None, _item=None):
            global _QUITTING
            _QUITTING = True
            STOP_EVENT.set()
            try:
                if icon:
                    icon.stop()
            except Exception:
                pass
            try:
                window.destroy()
            except Exception:
                pass

        try:
            img = Image.open(ICON_PATH)
            menu = pystray.Menu(
                pystray.MenuItem("Pencereyi Aç", _show, default=True),
                pystray.MenuItem("Çıkış", _quit),
            )
            _TRAY_ICON = pystray.Icon("PiyasaTakip", img, "Piyasa Takip (Canlı)", menu)
            threading.Thread(target=_TRAY_ICON.run, daemon=True).start()
        except Exception:
            pass

    def _on_shown():
        try:
            window.maximize()
        except Exception:
            pass

    try:
        window.events.shown += _on_shown
    except Exception:
        pass

    try:
        start_kwargs = {
            "private_mode": False,
            "storage_path": STORAGE_DIR,
            "debug": False,
        }
        if os.path.isfile(ICON_PATH):
            start_kwargs["icon"] = ICON_PATH
        try:
            webview.start(gui="edgechromium", **start_kwargs)
        except Exception:
            webview.start(**start_kwargs)
    finally:
        if httpd is not None:
            STOP_EVENT.set()
        if _TRAY_ICON:
            try:
                _TRAY_ICON.stop()
            except Exception:
                pass
        if httpd is not None:
            try:
                httpd.shutdown()
                httpd.server_close()
            except Exception:
                pass


if __name__ == "__main__":
    main()
