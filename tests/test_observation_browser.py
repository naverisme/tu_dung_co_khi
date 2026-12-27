"""Headless UI test, fully intercepted through a temporary ASGI application."""

from pathlib import Path
import threading
from urllib.parse import urlsplit

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.testclient import TestClient
import pytest

from tests.test_vision_runtime_service import runtime_scene


def test_browser_shows_core_while_evidence_is_blocked(runtime_scene, monkeypatch, tmp_path):
    playwright = pytest.importorskip("playwright.sync_api")
    from src.system.app import vision_setup_routes as routes
    service, folder, _, source, _, _ = runtime_scene
    monkeypatch.setattr(routes, "RUNS_DIR", folder.parent)
    monkeypatch.setattr(routes, "get_runtime_service", lambda: service)
    (folder / "step_02.png").write_bytes(source)
    app = FastAPI()
    app.include_router(routes.router)
    static = Path("src/system/app/static").resolve()
    app.mount("/static", StaticFiles(directory=static))
    app.mount("/vision-setup-runs", StaticFiles(directory=folder.parent))

    @app.get("/")
    def index():
        return FileResponse(static / "vision_setup.html")

    entered, release = threading.Event(), threading.Event()
    reserve = service.budget.reserve

    def blocked(*args):
        entered.set()
        assert release.wait(15)
        reserve(*args)

    monkeypatch.setattr(service.budget, "reserve", blocked)
    with TestClient(app) as client, playwright.sync_playwright() as driver:
        browser = None
        for settings in ({"headless": True}, {"headless": True, "channel": "msedge"}):
            try:
                browser = driver.chromium.launch(**settings)
                break
            except playwright.Error as error:
                if "Executable doesn't exist" not in str(error) and "not found" not in str(error):
                    raise
        if browser is None:
            pytest.skip("No installed headless browser; no automatic download")
        try:
            page = browser.new_page(viewport={"width": 1440, "height": 1000})
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))

            def intercept(route):
                request = route.request
                parsed = urlsplit(request.url)
                response = client.request(request.method, parsed.path + ("?" + parsed.query if parsed.query else ""),
                    content=request.post_data_buffer,
                    headers={key: value for key, value in request.headers.items()
                             if key.lower() not in {"host", "content-length"}})
                route.fulfill(status=response.status_code, body=response.content,
                    headers={key: value for key, value in response.headers.items()
                             if key.lower() not in {"content-length", "transfer-encoding", "content-encoding"}})

            page.route("**/*", intercept)
            page.goto("http://127.0.0.1/")
            page.select_option("#saved-setup-select", folder.name)
            page.click("#load-saved-setup")
            page.set_input_files("#inspection-file", {"name": "source.png", "mimeType": "image/png", "buffer": source})
            page.wait_for_function("!document.getElementById('inspect-button').disabled")
            page.click("#inspect-button")
            page.wait_for_selector("#inspection-summary .metric", timeout=15000)
            assert entered.is_set() and not release.is_set()
            assert "PERSISTING" in page.inner_text("#inspection-aux-status")
            assert page.locator("h1").count() == 0
            assert page.locator(".section-heading p").count() == 0
            assert page.locator("#inspection-json-link").is_hidden()
            snapshot = page.inner_text("#inspection-summary")
            assert "Kiểm chứng căn chỉnh" in snapshot
            assert "STABLE_VERIFIED_SOLUTION" in snapshot
            page.screenshot(path=str(tmp_path / "core_ready.png"), full_page=True)
            release.set()
            page.wait_for_function("document.getElementById('inspection-debug-status').textContent.includes('COMPLETED')", timeout=15000)
            page.wait_for_selector("#inspection-core-gallery img", timeout=15000)
            assert page.inner_text("#inspection-summary") == snapshot
            assert page.locator("#inspection-json-link").is_visible()
            assert not errors, errors
            page.screenshot(path=str(tmp_path / "aux_complete.png"), full_page=True)
            page.click("#refresh-runtime-metrics")
            page.wait_for_function("document.getElementById('runtime-metrics').textContent.includes('RSS server')")
            observed = page.inner_text("#runtime-metrics")
            assert "RAM lõi đặt trước (ước lượng)" in observed
            assert "không phải giới hạn RSS" in observed
            assert "RAM cache định vị (mảng)" in observed
            assert not errors, errors
            assert page.locator("#runtime-metrics .memory-panel").evaluate_all(
                "panels => panels.every(panel => panel.scrollWidth <= panel.clientWidth + 1)")
            page.locator("#runtime-metrics").screenshot(path=str(tmp_path / "runtime_metrics.png"))
        finally:
            release.set()
            browser.close()
