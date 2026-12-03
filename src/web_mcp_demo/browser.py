"""Headed Playwright session on the served Agent Cinema origin.

Playwright's sync API is tied to the thread that started it. Strands calls
tools from another greenlet, so the browser lives on its own thread and tool
calls are queued across.
"""

import queue
import threading
from typing import Any

from playwright.sync_api import Browser, Playwright, sync_playwright

from .site_check import SITE_URL

REGISTERED_MODES = ("registerTool", "provideContext")
# Chrome exposes document.modelContext when this blink feature is on.
LAUNCH_ARGS = ["--enable-blink-features=WebMCP"]
_NO_ARG = object()


class WebMCPUnavailable(RuntimeError):
    """The page loaded, but modelContext did not register tools."""


class _PageProxy:
    """evaluate() from any thread, run on the Playwright thread."""

    def __init__(self, session: "BrowserSession") -> None:
        self._session = session

    def evaluate(self, script: str, arg: Any = _NO_ARG) -> Any:
        return self._session.evaluate(script, arg)


class BrowserSession:
    """Open localhost in a visible browser and wait for WebMCP registration."""

    def __init__(self, url: str = SITE_URL) -> None:
        self.url = url
        self.mode: str | None = None
        self.page: _PageProxy | None = None
        self._playwright: Playwright | None = None
        self._browser: Browser | None = None
        self._page: Any = None
        self._commands: queue.Queue[tuple[Any, ...]] | None = None
        self._ready = threading.Event()
        self._error: BaseException | None = None
        self._thread: threading.Thread | None = None

    def open(self) -> "BrowserSession":
        if self.url.startswith("file:"):
            raise WebMCPUnavailable("file:// shows the UI and does not register WebMCP tools.")
        self._commands = queue.Queue()
        self._thread = threading.Thread(target=self._thread_main, name="agent-cinema-browser", daemon=True)
        self._thread.start()
        if not self._ready.wait(timeout=60):
            raise WebMCPUnavailable("Timed out opening the browser.")
        if self._error is not None:
            raise self._error
        self.page = _PageProxy(self)
        return self

    def evaluate(self, script: str, arg: Any = _NO_ARG) -> Any:
        if self._commands is None:
            raise WebMCPUnavailable("The browser is not open.")
        box: queue.Queue[Any] = queue.Queue(maxsize=1)
        self._commands.put(("eval", script, arg, box))
        result = box.get()
        if isinstance(result, BaseException):
            raise result
        return result

    def close(self) -> None:
        if self._commands is not None and self._thread is not None and self._thread.is_alive():
            self._commands.put(("close", None, None, None))
            self._thread.join(timeout=15)
        self._thread = None
        self._commands = None
        self.page = None

    def _thread_main(self) -> None:
        try:
            self._playwright = sync_playwright().start()
            self._browser = self._launch()
            page = self._browser.new_page()
            self._page = page
            page.goto(self.url, wait_until="domcontentloaded")
            page.wait_for_function(
                """() => window.AgentCinema
                  && window.AgentCinema.webmcp
                  && window.AgentCinema.webmcp.mode
                  && window.AgentCinema.webmcp.mode !== 'checking'""",
                timeout=15000,
            )
            mode = page.evaluate("() => window.AgentCinema.webmcp.mode")
            self.mode = mode
            if mode not in REGISTERED_MODES:
                detail = page.evaluate(
                    """() => {
                      const context = navigator.modelContext
                        || (typeof document !== 'undefined' && document.modelContext);
                      if (!context) return 'modelContext is missing on navigator and document';
                      return 'modelContext has no registerTool or provideContext registration';
                    }"""
                )
                raise WebMCPUnavailable(
                    f"WebMCP did not register ({mode}). {detail}. "
                    "Use a Chromium build with the WebMCP flag on http://localhost:8000/."
                )
            print(f"WebMCP ready · {mode}")
        except BaseException as error:
            self._error = error if isinstance(error, WebMCPUnavailable) else WebMCPUnavailable(str(error))
            self._close_playwright()
        finally:
            self._ready.set()
        if self._error is not None or self._commands is None:
            return
        while True:
            kind, script, arg, box = self._commands.get()
            if kind == "close":
                self._close_playwright()
                return
            try:
                if arg is _NO_ARG:
                    result = self._page.evaluate(script)
                else:
                    result = self._page.evaluate(script, arg)
            except BaseException as error:
                result = error
            box.put(result)

    def _launch(self) -> Browser:
        assert self._playwright is not None
        chromium = self._playwright.chromium
        errors: list[str] = []
        for kwargs in (
            {"headless": False, "args": LAUNCH_ARGS},
            {"headless": False, "args": LAUNCH_ARGS, "channel": "chrome"},
        ):
            try:
                browser = chromium.launch(**kwargs)
            except Exception as error:
                errors.append(str(error))
                continue
            if self._exposes_model_context(browser):
                return browser
            browser.close()
            errors.append(f"{kwargs.get('channel', 'chromium')} loaded without modelContext")
        raise WebMCPUnavailable(
            "Could not open a headed browser with WebMCP. " + " ".join(errors)
        )

    def _exposes_model_context(self, browser: Browser) -> bool:
        page = browser.new_page()
        try:
            page.goto(self.url, wait_until="domcontentloaded")
            page.wait_for_function(
                "() => window.AgentCinema && window.AgentCinema.webmcp",
                timeout=15000,
            )
            return bool(
                page.evaluate(
                    "() => !!(navigator.modelContext || (typeof document !== 'undefined' && document.modelContext))"
                )
            )
        except Exception:
            return False
        finally:
            page.close()

    def _close_playwright(self) -> None:
        if self._browser is not None:
            self._browser.close()
            self._browser = None
        if self._playwright is not None:
            self._playwright.stop()
            self._playwright = None
        self._page = None
