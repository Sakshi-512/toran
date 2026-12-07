"""Home page sample sites: browser-frame cards on a maroon band, every one marked Sample with a
fictional owner, its own photo labelled from the sample file, and a photo route that serves
demo businesses only."""

import dataclasses
import io
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from markupsafe import escape
from PIL import Image
from sqlalchemy.engine import Engine

from app.services import samples, showcase
from app.services.i18n import SUPPORTED, t
from app.services.showcase import CardPhoto, GalleryItem
from app.templating import templates
from tests.site_helpers import build
from tests.test_home import _set, _usage
from tests.test_publish import _business

ROOT = Path(__file__).resolve().parents[1]
PROFILES = ROOT / "tests/fixtures/profiles"


def _demo(engine: Engine, slug: str, name: str) -> int:
    business_id, _, _ = _business(engine, slug=slug, is_sample=True, source="seed")
    _set(engine, business_id, status="live", display_name=name)
    return business_id


def _cards(page: str) -> str:
    return page.split('class="home-section home-band samples-band"')[1].split("</section>")[0]


@pytest.mark.parametrize("lang", SUPPORTED)
def test_cards_are_marked_sample_with_a_fictional_owner(
    client: TestClient, engine: Engine, lang: str
) -> None:
    _demo(engine, "asha-home-bakery", "Asha's Home Bakery")
    cards = _cards(client.get(f"/?lang={lang}").text)
    assert f'<span class="sample-badge">{t("label.sample", lang)}</span>' in cards
    assert escape(t("home.fictional_owner", lang, name="Asha")) in cards
    assert escape(t("home.demo_intro", lang)) in cards  # "They are not real shops."
    assert t("site.sample_photo_label", lang) in cards
    assert 'href="http://asha-home-bakery.localhost:8000/"' in cards
    assert 'src="/gallery/asha-home-bakery/photo-480.webp"' in cards
    assert 'width="480"' in cards and 'loading="lazy"' in cards and 'alt="' in cards


def _without_card_photo(monkeypatch: pytest.MonkeyPatch, slug: str) -> None:
    """Make one sample look like a text-only sample (no card photo, no hero photo)."""
    real = samples.get_sample(slug)
    assert real is not None
    bare = dataclasses.replace(real, card_photo=None)
    real_get = samples.get_sample
    monkeypatch.setattr(
        showcase, "get_sample", lambda name: bare if name == slug else real_get(name)
    )


def test_a_sample_without_a_photo_gets_a_colour_field_not_a_fake_photo(
    client: TestClient, engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    _without_card_photo(monkeypatch, "savitri-gruh-udyog")
    _demo(engine, "savitri-gruh-udyog", "Savitri Gruh Udyog")
    cards = _cards(client.get("/").text)
    assert 'class="browser-blank"' in cards and "<img" not in cards
    assert "photo-tag" not in cards


def test_every_sample_file_names_a_fictional_owner() -> None:
    for sample in samples.load_samples():
        assert sample.owner_name, sample.slug
        assert sample.hero_label == "sample"  # today: all Unsplash stock photos


def test_photo_label_comes_from_the_sample_file(tmp_path: Path) -> None:
    data = json.loads((PROFILES / "bakery.json").read_text("utf-8"))
    data["photos"][0]["label"] = "illustrative"
    path = tmp_path / "bakery.json"
    path.write_text(json.dumps(data), "utf-8")
    assert samples._load(path).hero_label == "illustrative"
    data["photos"][0]["label"] = "real"
    path.write_text(json.dumps(data), "utf-8")
    with pytest.raises(ValueError, match="photo label"):
        samples._load(path)


@pytest.mark.parametrize("lang", SUPPORTED)
def test_an_illustrative_photo_is_labelled_on_the_card(lang: str) -> None:
    item = GalleryItem(
        slug="x-shop",
        name="X Shop",
        area="Kothrud, Pune",
        score=None,
        has_thumb=False,
        owner="Asha",
        photo=CardPhoto(480, 300, ((480, 480),), "illustrative"),
    )
    html = templates.env.get_template("app/_sample_site_card.html").render(
        b=item, lang=lang, site_url=lambda slug: f"https://{slug}.example.test/"
    )
    assert t("home.illustrative_image", lang) in html
    assert escape(t("home.card_illustrative_alt", lang, name="X Shop")) in html
    assert t("site.sample_photo_label", lang) not in html
    assert "x-shop.example.test" in html  # the browser bar shows the real address


def test_photo_route_serves_gallery_samples_only(client: TestClient, engine: Engine) -> None:
    demo_id = _demo(engine, "asha-home-bakery", "Asha's Home Bakery")
    for width in (480, 960):
        photo = client.get(f"/gallery/asha-home-bakery/photo-{width}.webp")
        assert photo.status_code == 200 and photo.headers["content-type"] == "image/webp"
        assert Image.open(io.BytesIO(photo.content)).width <= width
    assert len(client.get("/gallery/asha-home-bakery/photo-960.webp").content) < 90 * 1024
    assert client.get("/gallery/asha-home-bakery/photo-700.webp").status_code == 404
    _demo(engine, "not-a-sample-shop", "Not A Sample Shop")  # no sample file, so no photo
    assert client.get("/gallery/not-a-sample-shop/photo-480.webp").status_code == 404
    _set(engine, demo_id, status="offline")
    assert client.get("/gallery/asha-home-bakery/photo-480.webp").status_code == 404


def test_a_real_business_never_gets_a_sample_card(client: TestClient, engine: Engine) -> None:
    from app.models import utcnow

    real_id, _, _ = _business(engine, slug="asha-home-bakery")  # same slug as a sample file
    _set(engine, real_id, status="live", display_name="Real Shop", consent_given_at=utcnow())
    _set(engine, real_id, gallery_opt_in=True)
    _usage(engine, "ai_checks", 0.04, mock=False)
    page = client.get("/").text
    assert "Real Shop" in page and "samples-band" not in page
    assert "Fictional owner" not in page
    assert client.get("/gallery/asha-home-bakery/photo-480.webp").status_code == 404


def test_zoom_only_when_motion_is_allowed_and_phones_swipe() -> None:
    css = (ROOT / "app/static/app.css").read_text("utf-8")
    block = css[css.index("/* ---- Home page sample sites") :]
    static_part, motion_part = block.split("@media (prefers-reduced-motion: no-preference)", 1)
    assert "transform:" not in static_part.replace("text-transform:", "")
    assert "transition" not in static_part
    assert "scale(1.06)" in motion_part and ":focus-visible" in motion_part
    assert "overflow-x: auto" in static_part and "scroll-snap-type: x mandatory" in static_part


def test_a_narrow_photo_is_found_at_its_standard_size(client: TestClient, engine: Engine) -> None:
    """A photo narrower than the standard sizes keeps its real width in the srcset but is still
    served at the standard size in the address (it used to point at a size the route refused)."""
    from app.services import showcase
    from app.services.samples import get_sample

    item = showcase._card_photo("rukhsar-mehendi")
    assert item is not None and get_sample("rukhsar-mehendi") is not None
    slots = [slot for slot, _ in item.sources]
    assert slots == sorted(slots) and all(slot in (480, 960) for slot in slots)
    demo_id = _demo(engine, "rukhsar-mehendi", "Rukhsar Mehendi Art")
    assert demo_id
    for slot in slots:
        response = client.get(f"/gallery/rukhsar-mehendi/photo-{slot}.webp")
        assert response.status_code == 200, slot


def _home_foods_with_card(tmp_path: Path, **card: str) -> Path:
    data = json.loads((PROFILES / "home-foods.json").read_text("utf-8"))
    data["card_photo"] = card
    path = tmp_path / "home-foods.json"
    path.write_text(json.dumps(data), "utf-8")
    return path


def test_savitri_has_a_labelled_card_photo_but_a_text_only_site(
    client: TestClient, engine: Engine
) -> None:
    sample = samples.get_sample("savitri-gruh-udyog")
    assert sample is not None and sample.hero_photo is None and sample.photos == ()
    assert sample.card_photo is not None and sample.card_label == "sample"
    _demo(engine, "savitri-gruh-udyog", "Savitri Gruh Udyog")
    cards = _cards(client.get("/").text)
    assert 'src="/gallery/savitri-gruh-udyog/photo-480.webp"' in cards
    assert t("site.sample_photo_label", "en") in cards and "browser-blank" not in cards
    assert client.get("/gallery/savitri-gruh-udyog/photo-480.webp").status_code == 200


def test_a_card_only_photo_never_reaches_the_site(tmp_path: Path) -> None:
    plain_data = json.loads((PROFILES / "home-foods.json").read_text("utf-8"))
    plain_data.pop("card_photo", None)
    plain_path = tmp_path / "plain" / "home-foods.json"
    plain_path.parent.mkdir()
    plain_path.write_text(json.dumps(plain_data), "utf-8")
    plain = samples._load(plain_path)
    carded = samples._load(_home_foods_with_card(tmp_path, sample_photo="beauty.jpg"))
    assert plain.gallery_photo is None and carded.gallery_photo is not None
    assert carded.photos == plain.photos == () and carded.hero_photo is None

    def files(s: samples.Sample) -> dict[str, bytes]:
        return build(s.profile, s.theme, is_sample=True, photos=s.photos).files

    assert files(carded) == files(plain)  # same site, so the same Readiness Score


def test_card_photo_label_and_file_are_checked(tmp_path: Path) -> None:
    ai = samples._load(
        _home_foods_with_card(tmp_path, sample_photo="beauty.jpg", label="illustrative")
    )
    assert ai.gallery_photo is not None and ai.gallery_photo[1] == "illustrative"
    with pytest.raises(ValueError, match="photo label"):
        samples._load(_home_foods_with_card(tmp_path, sample_photo="beauty.jpg", label="real"))
    with pytest.raises(ValueError, match="card_photo"):
        samples._load(_home_foods_with_card(tmp_path, sample_photo="missing.jpg"))
