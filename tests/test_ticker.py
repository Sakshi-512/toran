"""Home page banner (ticker): the trades Toran makes websites for, in the page language, between
the hero and the stats band; read once by screen readers, static for reduced motion, every
trade backed by a sample site, and the new strings listed in the translation review sheet."""

import json
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.engine import Engine

from app.services.i18n import SUPPORTED, load_strings, t
from tests.test_home import _usage

ROOT = Path(__file__).resolve().parents[1]
TRADES = {  # banner key -> the sample profile (tests/fixtures/profiles) that backs it
    "home.trade_bakery": ("bakery.json", "bakery", "home bakery"),
    "home.trade_mehendi": ("mehendi.json", "mehendi", "bridal mehendi"),
    "home.trade_tailoring": ("tailoring.json", "tailoring", "alterations"),
    "home.trade_tuition": ("tuition.json", "tuition", "tuition classes"),
    "home.trade_beauty": ("beauty.json", "beauty", "beauty parlour"),
    "home.trade_foods": ("home-foods.json", "other", "goda masala"),
}


def _ticker(page: str) -> str:
    return page.split('<section class="ticker"')[1].split("</section>")[0]


@pytest.mark.parametrize("lang", SUPPORTED)
def test_banner_sits_between_hero_and_stats_in_every_language(
    client: TestClient, engine: Engine, lang: str
) -> None:
    _usage(engine, "ai_checks", 0.04, mock=False)  # so the stats band shows
    page = client.get(f"/?lang={lang}").text
    hero_end = page.index("</section>", page.index('class="home-hero"'))
    assert hero_end < page.index('class="ticker"') < page.index("proof-band")
    ticker = _ticker(page)
    for key in TRADES:
        assert t(key, lang) in ticker
    assert t("home.ticker_pause", lang) in ticker
    assert f'aria-label="{t("home.ticker_label", lang, app_name="Test App")}"' in page


def test_banner_is_not_under_the_header(client: TestClient) -> None:
    page = client.get("/").text
    assert page.index('class="home-hero"') < page.index('class="ticker"')
    assert "ticker" not in (ROOT / "app/templates/app/base.html").read_text("utf-8")


def test_screen_readers_hear_each_trade_once(client: TestClient) -> None:
    ticker = _ticker(client.get("/?lang=en").text)
    lists = re.findall(r"<ul class=\"ticker-list\"([^>]*)>", ticker)
    assert lists == [""] + [' aria-hidden="true"'] * 4


def test_every_trade_is_backed_by_a_sample_site() -> None:
    """Only trades the sample sites show: never a business type we have no site for."""
    for key, (fixture, business_type, evidence) in TRADES.items():
        sample = json.loads((ROOT / "tests/fixtures/profiles" / fixture).read_text("utf-8"))
        assert sample["is_sample"] and sample["profile"]["business_type"] == business_type
        assert evidence in json.dumps(sample, ensure_ascii=False).lower(), key
    banner_keys = {k for k in load_strings("en") if k.startswith("home.trade_")}
    assert banner_keys == set(TRADES)


def test_banner_has_no_figures_or_claims() -> None:
    for lang in SUPPORTED:
        strings = load_strings(lang)
        for key in TRADES:
            assert not re.search(r"[0-9०-९]", strings[key]), (lang, key)
    assert not any(k.startswith("home.ticker_") and k[-1].isdigit() for k in load_strings("en"))


def test_banner_moves_only_without_reduced_motion() -> None:
    css = (ROOT / "app/static/app.css").read_text("utf-8")
    banner = css[css.index("/* ---- Home page banner") :]
    static_part, moving_part = banner.split("@media (prefers-reduced-motion: no-preference)", 1)
    assert "animation" not in static_part
    assert "background:" not in static_part.split(".ticker-list li::after")[0]  # page's own cream
    assert "mask-image" in static_part  # soft faded edges
    assert "animation: ticker-scroll" in moving_part
    assert "animation-play-state: paused" in moving_part
    assert ".ticker:hover" in moving_part and ".ticker:focus-within" in moving_part
    assert "width: 44px; height: 44px" in moving_part  # pause control tap area
    assert 'html[lang="en"] .ticker { letter-spacing' in static_part  # never on Devanagari


def test_new_banner_strings_are_listed_for_native_review() -> None:
    sheet = (ROOT / "docs/translation-review.md").read_text("utf-8")
    for key in [*TRADES, "home.ticker_label", "home.ticker_pause"]:
        assert f"| `{key}` |" in sheet, key


def test_banner_is_full_bleed_without_viewport_units() -> None:
    """Full width of the page, measured without a desktop scrollbar (cqw, never vw)."""
    css = (ROOT / "app/static/app.css").read_text("utf-8")
    start = css.index("/* ---- Home page banner")
    end = css.find("/* ---- ", start + 1)
    banner = css[start : end if end != -1 else None]  # the banner's own block only
    assert "width: 100cqw" in banner and "calc(50% - 50cqw)" in banner
    rules = re.sub(r"/\*.*?\*/", "", banner, flags=re.S)  # comments may name vw
    assert "vw" not in rules.replace("cqw", "")
