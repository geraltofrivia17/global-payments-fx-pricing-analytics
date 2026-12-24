"""Drives the built page in a real browser. Skipped when no browser or built page is available."""

import shutil
from pathlib import Path

import pytest

from payments_pricing.scenarios import Scenario

PAGE = Path(__file__).resolve().parents[1] / "dashboard" / "index.html"
PLACES = ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", "google-chrome", "chrome", "chromium", r"C:\Program Files\Google\Chrome\Application\chrome.exe", r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"]  # fmt: skip
CHROME = next((found for found in map(shutil.which, PLACES) if found), None)
playwright = pytest.importorskip("playwright.sync_api")
pytestmark = pytest.mark.skipif(
    not (CHROME and PAGE.exists()), reason="needs Chrome and a built page"
)


@pytest.fixture(scope="module")
def page():
    with playwright.sync_playwright() as p:
        browser = p.chromium.launch(executable_path=CHROME)
        tab = browser.new_page(viewport={"width": 1280, "height": 900})
        tab.errors = []
        tab.on("pageerror", lambda e: tab.errors.append(str(e)))
        tab.goto(PAGE.as_uri())
        yield tab
        browser.close()


def test_headline_and_no_script_errors(page):
    assert "6.36%" in page.inner_text("#facts")
    assert "4.13%" in page.inner_text("#facts")
    assert page.errors == []


def test_corridor_selection_updates_every_panel(page):
    page.select_option("#from", "Germany")
    page.select_option("#to", "China")
    assert page.inner_text("#cTitle") == "Germany to China, US$200"
    assert "Germany to China" in page.inner_text("#simTitle")
    page.select_option("#amt", "500")
    assert "US$500" in page.inner_text("#cTitle")
    page.select_option("#amt", "200")


def test_simulator_matches_the_python_model(page):
    js = "([f,x,p,v,c,n]) => scenario({amount:200, fee:f, fx:x, proc:p, vari:v, fixed:c, volume:n})"
    for inputs in (
        [2, 1.5, 1.5, 0.5, 60000, 30000],
        [0, 0.5, 1.5, 0.5, 60000, 30000],
        [5, 0, 1, 0, 0, 10],
    ):
        fee, fx, proc, var, fixed, volume = inputs
        expected = Scenario(200, volume, fee, fx, proc, var, fixed)
        result = page.evaluate(js, inputs)
        assert result["price"] == pytest.approx(expected.customer_cost)
        assert result["operating"] == pytest.approx(expected.operating_contribution)
        if expected.break_even_transfers is None:
            assert result["breakEven"] is None
        else:
            assert 0 <= result["breakEven"] - expected.break_even_transfers < 1


def test_invalid_input_is_explained(page):
    page.fill("#in_fee", "-4")
    assert "enter a number" in page.inner_text("#err")
    page.fill("#in_fee", "2")
    assert page.inner_text("#err") == ""


def test_no_sideways_scroll_on_a_phone(page):
    page.set_viewport_size({"width": 390, "height": 844})
    page.wait_for_timeout(300)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.set_viewport_size({"width": 1280, "height": 900})


def test_simulator_says_which_price_it_compares_with(page):
    page.select_option("#from", "Germany")
    page.select_option("#to", "China")
    basis = page.inner_text("#simBasis")
    latest = page.evaluate("pct(pickCorridor()[7])")
    ranked = page.evaluate("pct(D.opportunities.find(o => o[0] === 'Germany to China')[6])")
    assert "one survey" in basis and latest in basis  # 8.51%: one survey
    assert "four surveys" in basis and ranked in basis  # 8.23%: the Power BI figure
    assert latest != ranked


@pytest.mark.parametrize("value", ["", "999", "-4"])
def test_missing_or_impossible_input_hides_the_results(page, value):
    page.fill("#in_proc", value)
    assert "Processing cost" in page.inner_text("#err")
    assert page.inner_text("#out") == ""
    page.fill("#in_proc", "1.5")
    assert page.inner_text("#err") == "" and page.inner_text("#out") != ""
