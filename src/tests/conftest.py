"""Shared fixtures: a local test server with cacheable files and a Chromium with the extension loaded.

Browser selection:
  - by default Playwright's bundled Chromium is used (python -m playwright install chromium);
  - set CHROME_PATH to use another Chromium-based browser. Note that branded Google Chrome
    137+ ignores --load-extension; use Chromium or Chrome for Testing.

Extensions need a headed browser. On a Linux machine without a display run: xvfb-run -a pytest
"""
import glob
import os
import threading
import time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest
from playwright.sync_api import sync_playwright

EXTENSION_DIR = str(Path(__file__).resolve().parent.parent / "extension")
BIG = 500_000  # size of each test asset, bytes


# ---------- Local web server ----------

class Server:
    """Serves index.html + big.js + big.css with 'Cache-Control: max-age=86400'
    and records the headers of every request it receives."""

    def __init__(self, root: Path):
        root.mkdir(parents=True, exist_ok=True)
        (root / "big.js").write_text('var x="' + "A" * BIG + '";')
        (root / "big.css").write_text("body{color:red}/*" + "B" * BIG + "*/")
        (root / "index.html").write_text(
            '<html><head><link rel="stylesheet" href="big.css"><script src="big.js"></script>'
            "</head><body>test</body></html>")
        self.requests = []
        server = self

        class Handler(SimpleHTTPRequestHandler):
            def __init__(self, *a, **kw):
                super().__init__(*a, directory=str(root), **kw)

            def do_GET(self):
                server.requests.append((self.path, dict(self.headers.items())))
                super().do_GET()

            def end_headers(self):
                self.send_header("Cache-Control", "public, max-age=86400")
                super().end_headers()

            def log_message(self, *a):
                pass

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.origin = f"127.0.0.1:{self.httpd.server_address[1]}"
        self.url = f"http://{self.origin}/index.html"
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def stop(self):
        self.httpd.shutdown()


@pytest.fixture
def server(tmp_path):
    s = Server(tmp_path / "site")
    yield s
    s.stop()


# ---------- Browser with the extension ----------

class Browser:
    def __init__(self, playwright, profile: Path, server: Server):
        self.pw, self.profile, self.server = playwright, profile, server
        self.ctx = None

    def launch(self, with_extension=True):
        args = [f"--disable-extensions-except={EXTENSION_DIR}", f"--load-extension={EXTENSION_DIR}"]
        kwargs = dict(headless=False, args=args if with_extension else [])
        if os.environ.get("CHROME_PATH"):
            kwargs["executable_path"] = os.environ["CHROME_PATH"]
        self.ctx = self.pw.chromium.launch_persistent_context(str(self.profile), **kwargs)
        self.page = self.ctx.new_page()
        if with_extension:
            if not self.ctx.service_workers:
                self.ctx.wait_for_event("serviceworker")
            self.sw.evaluate("queue")  # wait until the saved state is loaded and applied
        return self

    def close(self):
        if self.ctx:
            self.ctx.close()
            self.ctx = None

    def restart(self):
        self.close()
        return self.launch()

    @property
    def sw(self):
        """The current service worker of the extension (it changes after a restart)."""
        return self.ctx.service_workers[-1]

    @property
    def extension_id(self):
        return self.sw.url.split("/")[2]

    # --- actions ---

    def click_icon(self):
        """Same code path as a click on the toolbar icon (onClicked -> toggle)."""
        self.sw.evaluate("toggle(); queue")

    def set_enabled(self, value):
        if self.enabled() != value:
            self.click_icon()
        assert self.enabled() == value

    def enabled(self):
        return self.sw.evaluate("enabled")

    def title(self):
        return self.sw.evaluate("chrome.action.getTitle({})")

    def load_page(self, tag):
        """Load the test page twice: the second load makes V8 write its code cache."""
        self.page.goto(f"{self.server.url}?{tag}")
        self.page.wait_for_load_state("load")
        self.page.wait_for_timeout(500)
        self.page.reload()
        self.page.wait_for_load_state("load")

    def stop_service_worker(self):
        """Stop the extension's service worker, as Chrome does after ~30 s of inactivity."""
        self.sw.evaluate("globalThis.__beforeStop = true")
        p = self.ctx.new_page()
        p.goto(f"chrome-extension://{self.extension_id}/manifest.json")
        cdp = self.ctx.new_cdp_session(p)
        cdp.send("ServiceWorker.enable")
        cdp.send("ServiceWorker.stopAllWorkers")
        p.close()

    def service_worker_was_restarted(self):
        return self.sw.evaluate("globalThis.__beforeStop === undefined")

    # --- inspecting the profile on disk ---

    def cached_files(self):
        """Test files (big.js / big.css) present in the HTTP disk cache."""
        found = set()
        for f in glob.glob(str(self.profile / "Default" / "Cache" / "Cache_Data" / "*")):
            if not os.path.isfile(f):
                continue
            data = Path(f).read_bytes()
            if self.server.origin.encode() in data:
                for name in ("big.js", "big.css"):
                    if name.encode() in data:
                        found.add(name)
        return found

    def code_cache_bytes(self):
        return sum(os.path.getsize(f)
                   for f in glob.glob(str(self.profile / "Default" / "Code Cache" / "js" / "*"))
                   if os.path.isfile(f))

    def cache_is_empty(self):
        # The code cache directory keeps a small index even when empty.
        return not self.cached_files() and self.code_cache_bytes() < 10_000

    def cache_is_full(self):
        return self.cached_files() == {"big.js", "big.css"} and self.code_cache_bytes() > BIG / 2


@pytest.fixture
def playwright():
    with sync_playwright() as pw:
        yield pw


@pytest.fixture
def browser(tmp_path, server, playwright):
    b = Browser(playwright, tmp_path / "profile", server).launch()
    yield b
    b.close()


def wait_until(condition, timeout=10.0, interval=0.25):
    end = time.time() + timeout
    while time.time() < end:
        if condition():
            return True
        time.sleep(interval)
    return condition()


def stays(condition, duration=3.0, interval=0.25):
    """True if the condition holds for the whole duration."""
    end = time.time() + duration
    while time.time() < end:
        if not condition():
            return False
        time.sleep(interval)
    return condition()
