"""Real Chromium, exact static files; all traffic served from local fixtures or blocked."""
from pathlib import Path
import os
import unittest

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
ORIGIN = "https://ziontechgroup.com"
BASE = ORIGIN + "/proposal-builder-ai/"
LOCALES = {"en": "en", "pt": "pt-BR", "es": "es", "fr": "fr", "de": "de"}
APP = {code: BASE + ("" if code == "en" else code + "/") for code in LOCALES}
BACK = {code: f"{ORIGIN}/zion-app-network/directory-{code}.html" for code in LOCALES}
COST = {code: ORIGIN + "/quote-builder-ai/" + ("" if code == "en" else code + "/") for code in LOCALES}
COST_LIMITS = {
    "en": ("No data is transferred", "no approved quote, purchase or dispatch authorization"),
    "pt": ("Nenhum dado é transferido", "não constitui cotação aprovada nem autorização de compra ou despacho"),
    "es": ("No se transfieren datos", "no constituye una cotización aprobada ni una autorización de compra o movilización"),
    "fr": ("Aucune donnée n’est transférée", "ni devis approuvé, ni autorisation d’achat ou d’intervention"),
    "de": ("werden keine Daten übertragen", "kein genehmigtes Angebot und keine Kauf- oder Einsatzfreigabe"),
}
TITLES = {
    "en": "Fictional proposal review",
    "pt": "Revisão de uma proposta fictícia",
    "es": "Revisión de una propuesta ficticia",
    "fr": "Relecture d’une proposition fictive",
    "de": "Prüfung eines fiktiven Angebots",
}


class ProposalReview(unittest.TestCase):
    def test_localized_browser_entry_points(self):
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(executable_path=os.getenv("CHROMIUM_EXECUTABLE"))
            try:
                pages = {APP[code]: ROOT / ("" if code == "en" else code) / "index.html" for code in LOCALES}
                for width, height in ((390, 640), (1366, 768)):
                    context = browser.new_context(viewport={"width": width, "height": height})
                    try:
                        def serve(route):
                            url = route.request.url
                            if url in pages:
                                route.fulfill(path=pages[url], content_type="text/html; charset=utf-8")
                            elif url == BASE + "assets/review.css":
                                route.fulfill(path=ROOT / "assets/review.css", content_type="text/css; charset=utf-8")
                            elif url in BACK.values():
                                code = next(k for k, candidate in BACK.items() if url == candidate)
                                route.fulfill(body=f'<html lang="{LOCALES[code]}"><main>Directory</main></html>',
                                              content_type="text/html; charset=utf-8")
                            elif route.request.method == "GET" and url in COST.values():
                                code = next(k for k, candidate in COST.items() if url == candidate)
                                route.fulfill(body=f'<html lang="{LOCALES[code]}"><main id="cost-planner">Cost planner fixture</main></html>',
                                              content_type="text/html; charset=utf-8")
                            else:
                                route.abort()
                        context.route("**/*", serve)
                        page = context.new_page()
                        for code, lang in LOCALES.items():
                            with self.subTest(code=code, viewport=width):
                                self.assertEqual(page.goto(APP[code]).status, 200)
                                expect(page.locator("html")).to_have_attribute("lang", lang)
                                expect(page.get_by_role("heading", level=2)).to_have_text(TITLES[code])
                                expect(page.locator('link[rel="canonical"]')).to_have_attribute("href", APP[code])
                                expect(page.locator('link[rel="alternate"]')).to_have_count(6)
                                for dest, tag in LOCALES.items():
                                    expect(page.locator(f'link[rel="alternate"][hreflang="{tag}"]')).to_have_attribute(
                                        "href", APP[dest])
                                expect(page.locator('link[rel="alternate"][hreflang="x-default"]')).to_have_attribute(
                                    "href", APP["en"])
                                expect(page.locator('nav a[aria-current="page"]')).to_have_attribute("hreflang", lang)
                                expect(page.locator("script,form,input,textarea,select")).to_have_count(0)
                                self.assertEqual(page.evaluate("document.documentElement.scrollWidth"), width)
                                details = page.locator("details")
                                control = details.locator("summary")
                                sample = page.locator("#sample")
                                expect(details).to_have_attribute("open", "")
                                expect(sample.locator("li")).to_have_count(5)
                                expect(sample).to_be_visible()
                                page.locator("nav a").last.press("Tab")
                                expect(control).to_be_focused()
                                page.keyboard.press("Enter")
                                expect(sample).not_to_be_visible()
                                page.keyboard.press("Enter")
                                expect(sample).to_be_visible()
                                page.reload()
                                expect(sample.locator("li")).to_have_count(5)
                                other = "pt" if code == "en" else "en"
                                page.locator(f'nav a[hreflang="{LOCALES[other]}"]').press("Enter")
                                expect(page).to_have_url(APP[other])
                                expect(page.locator("html")).to_have_attribute("lang", LOCALES[other])
                                page.go_back()
                                expect(page).to_have_url(APP[code])
                                back = page.locator("a.directory-return")
                                expect(back).to_have_attribute("href", BACK[code])
                                expect(back).to_have_attribute("hreflang", lang)
                                planner = page.locator("#cost-planner-link")
                                expect(planner).to_have_attribute("href", COST[code])
                                expect(planner).to_have_attribute("lang", lang)
                                expect(planner).to_have_attribute("hreflang", lang)
                                for limit in COST_LIMITS[code]:
                                    expect(page.locator("#cost-planning-note")).to_contain_text(limit)
                                before = sample.inner_text()
                                page.locator("summary").press("Tab")
                                expect(planner).to_be_focused()
                                page.keyboard.press("Enter")
                                expect(page).to_have_url(COST[code])
                                expect(page.locator("html")).to_have_attribute("lang", lang)
                                expect(page.locator("#cost-planner")).to_be_visible()
                                page.go_back()
                                expect(page).to_have_url(APP[code])
                                expect(sample).to_be_visible()
                                expect(sample.locator("li")).to_have_count(5)
                                self.assertEqual(sample.inner_text(), before)
                                page.locator("summary").press("Tab")
                                expect(planner).to_be_focused()
                                page.keyboard.press("Tab")
                                expect(back).to_be_focused()
                                page.keyboard.press("Enter")
                                expect(page).to_have_url(BACK[code])
                                expect(page.locator("html")).to_have_attribute("lang", lang)
                    finally:
                        context.close()
            finally:
                browser.close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
