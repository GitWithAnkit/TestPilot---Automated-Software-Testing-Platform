import os
import shutil
import threading

import pytest
from werkzeug.serving import make_server

from backend.app import create_app
from demo import archive


@pytest.mark.skipif(
    not os.environ.get("PILOT_BROWSER"), reason="build frontend and set PILOT_BROWSER"
)
def test_browser_flow(tmp_path):
    from playwright.sync_api import expect, sync_playwright

    server = make_server("127.0.0.1", 0, create_app(tmp_path), threaded=True)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
            page = browser.new_page()
            errors = []
            page.on("pageerror", lambda e: errors.append(e))
            page.goto("http://127.0.0.1:" + str(server.server_port))

            def click(text):
                page.get_by_role("button", name=text, exact=True).click(timeout=7000)

            click("Upload project")
            page.locator("input[type=file]").set_input_files(
                {
                    "name": "sample.zip",
                    "mimeType": "application/zip",
                    "buffer": archive("checkout-service").read(),
                }
            )
            click("Upload")
            click("Analyze project")
            click("API routes")
            expect(
                page.get_by_text("POST /checkout → app.checkout", exact=True)
            ).to_be_visible()
            click("Generate tests")
            click("Generate suite")
            expect(page.get_by_text("Needs spec", exact=True)).to_be_visible()
            if os.getenv("PILOT_DOCKER"):
                click("Run selected (5)")
                expect(
                    page.get_by_text("5 of 5 tests completed", exact=False)
                ).to_be_visible(timeout=95000)
                expect(
                    page.get_by_text("Assertion failure", exact=False).first
                ).to_be_visible()
                page.locator("main").get_by_role("button", name="Coverage").click()
                expect(page.get_by_text("93.8%")).to_be_visible()
                click("Create report")
                with page.expect_download() as dl:
                    page.get_by_text("Export PDF").click()
                assert dl.value.path().read_bytes()[:4] == b"%PDF"
            click("Dashboard")
            page.set_viewport_size({"width": 390, "height": 830})
            expect(page.get_by_role("button", name="sample Flask")).to_be_visible()
            assert page.evaluate("document.documentElement.scrollWidth") <= 390
            click("Toggle theme")
            assert page.evaluate("document.documentElement.dataset.theme") == "dark"
            assert errors == []
            browser.close()
    finally:
        server.shutdown()
