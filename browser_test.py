import os
from playwright.sync_api import sync_playwright
from app import ROOT, lookup

with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=os.getenv("CHROME_PATH"))
    for w in [1380, 390]:
        p = browser.new_page(viewport=dict(width=w, height=1020))
        p.on("pageerror", lambda e: print(e))
        p.goto((ROOT / "static/index.html").as_uri())
        p.wait_for_selector("#hours:not(:empty)", timeout=8000)
        p.screenshot(path="/tmp/screen%d.png" % w, full_page=True)
        assert p.evaluate("document.documentElement.scrollWidth<=innerWidth")
        print(p.locator("#hours").inner_text())
        for n in [32058, 25264, 32060]:
            url = "https://github.com/scikit-learn/scikit-learn/pull/" + str(n)
            p.fill("#url", url)
            p.click("#load")
            assert (
                abs(float(p.inner_text("#hours")[:-1]) - lookup(url)["hours"]) < 0.051
            )
        p.fill("#files", "15")
        p.click("form button")
        assert p.inner_text("#outcome") == "Scenario only"
        p.click("nav button:last-child")
        assert p.locator("#ranking tr").count() == 11
        assert p.evaluate("document.documentElement.scrollWidth<=innerWidth")
        p.screenshot(path="/tmp/report%d.png" % w, full_page=True)
    browser.close()
