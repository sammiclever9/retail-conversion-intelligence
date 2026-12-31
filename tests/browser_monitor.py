"""Offline browser QA, including all fixed capacities, controls, navigation and mobile layout."""
import os
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
with sync_playwright() as p:
    kwargs = {"headless":True}
    if os.environ.get("CHROMIUM_PATH"): kwargs["executable_path"]=os.environ["CHROMIUM_PATH"]
    with p.chromium.launch(**kwargs) as browser:
        for width in (1280,390,320):
            page=browser.new_page(viewport={"width":width,"height":900},offline=True)
            errors=[]
            page.on("pageerror",lambda e:errors.append(str(e)))
            page.goto((ROOT/"web/index.html").as_uri())
            page.get_by_role("link",name="Capacity monitor",exact=True).click()
            assert page.title().endswith("Capacity monitor")
            assert page.locator("#captured").inner_text()=="47"
            for month,hits in [("Dec",[12,25,61,110]),("Nov",[26,47,106,214])]:
                page.select_option("#month",month)
                for k,hit in zip((50,100,250,500),hits):
                    page.select_option("#budget",str(k))
                    assert page.locator("#captured").inner_text()==str(hit)
                    assert str(k)+" sessions reviewed"==page.locator("#reviewed").inner_text()
                assert page.locator("#bands tr").count()==5
                assert "549" in page.locator("#drift").inner_text()
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            page.get_by_role("link",name="Launch studio",exact=True).click()
            assert page.locator("#flag").inner_text()=="967"
            page.get_by_role("link",name="Capacity monitor",exact=True).click()
            page.get_by_role("link",name="Evidence hub",exact=True).click()
            assert page.locator("#n").inner_text()=="12,330"
            assert not errors,errors
            page.close()
print("PASS: offline navigation, switches for both months and all capacities, tables, metrics, 1280/390/320px viewports.")
