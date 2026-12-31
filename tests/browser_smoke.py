"""Optional headless Chromium check. Run from root: python tests/browser_smoke.py
Requires Playwright + installed Chromium. CHROMIUM_PATH can override its executable.
"""
import os
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
with sync_playwright() as p:
    launch = {"headless": True}
    if os.environ.get("CHROMIUM_PATH"):
        launch["executable_path"] = os.environ["CHROMIUM_PATH"]
    with p.chromium.launch(**launch) as browser:
        page = browser.new_page(viewport={"width": 1240, "height": 1020}, device_scale_factor=1)
        errors = []
        page.on("pageerror", lambda err: errors.append(str(err)))
        page.goto((ROOT / "web/index.html").as_uri())
        assert page.locator("#ap").inner_text() == "0.342"
        page.get_by_role("link", name="Explore the holdout").click()
        assert page.locator("#flag").inner_text() == "967"
        if os.environ.get("RETAIL_CAPTURE_PREVIEW") == "1":
            page.screenshot(path=str(ROOT / "assets/studio-preview.png"), full_page=True)
        page.select_option("#period", "Dec")
        assert page.locator("#prec").inner_text() == "25.2%"
        page.select_option("#cutoff", "1")
        assert page.locator("#prec").inner_text() == "Not defined"
        page.select_option("#cutoff", "0")
        assert page.locator("#rec").inner_text() == "100.0%"
        page.set_viewport_size({"width": 390, "height": 844})
        assert page.evaluate("document.body.scrollWidth <= innerWidth")
        page.get_by_role("link", name="Evidence hub").click()
        assert page.locator("#n").inner_text() == "12,330"
        assert page.evaluate("document.body.scrollWidth <= innerWidth")
        assert not errors, errors
print("PASS: navigation, metrics, month, zero/one thresholds, mobile widths, and JS errors.")
