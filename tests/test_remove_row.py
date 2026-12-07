"""A size or price row can be removed with its own "Remove this" tick box, on the confirmation
cards and in the menu editor (they share the card template and the form reader)."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.engine import Engine

from app.services.i18n import SUPPORTED, t
from app.services.intake import CardErrors, draft_from_form
from tests.test_intake_flow import TEXT, _start


def _form(**extra: str) -> dict[str, str]:
    base = {
        "business_name": "Asha's Home Bakery",
        "product_count": "1",
        "p0_name": "Chocolate cake",
        "p0_unit": "kg",
        "p0_option_count": "3",
        "p0_o0_label": "Half kg",
        "p0_o0_price": "450",
        "p0_o1_label": "1 kg",
        "p0_o1_price": "850",
        "p0_o2_label": "2 kg",
        "p0_o2_price": "1600",
    }
    base.update(extra)
    return base


def _options(form: dict[str, str]) -> list[tuple[str, object]]:
    draft = draft_from_form(form, {}, CardErrors())
    return [(o["label"], o["price"]) for o in draft["products"][0]["options"]]


def test_a_ticked_row_is_dropped_and_the_others_are_kept() -> None:
    assert _options(_form(p0_o1_remove="yes")) == [("Half kg", 450), ("2 kg", 1600)]


def test_without_a_tick_every_row_is_kept() -> None:
    assert [label for label, _ in _options(_form())] == ["Half kg", "1 kg", "2 kg"]


def test_a_half_filled_row_that_is_ticked_causes_no_error() -> None:
    errors = CardErrors()
    form = _form(p0_o2_price="", p0_o2_remove="yes")  # a name but no price, being removed
    draft = draft_from_form(form, {}, errors)
    assert not errors.errors
    assert [o["label"] for o in draft["products"][0]["options"]] == ["Half kg", "1 kg"]
    unticked = CardErrors()
    draft_from_form(_form(p0_o2_price=""), {}, unticked)
    assert unticked.errors  # the same row without the tick still asks for a price


@pytest.mark.parametrize("lang", SUPPORTED)
def test_every_row_has_a_remove_box_with_the_existing_words(
    client: TestClient, engine: Engine, lang: str
) -> None:
    token = _start(client, engine, source="text", text=TEXT)
    page = client.get(f"/start/{token}/confirm?lang={lang}").text
    rows = page.count('class="option-row"')
    boxes = page.count('class="row-delete"')
    assert rows >= 1 and boxes == rows
    assert 'name="p0_o0_remove" value="yes"' in page
    assert t("confirm.remove", lang) in page
