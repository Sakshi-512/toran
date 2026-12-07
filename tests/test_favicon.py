"""The Toran icon: one SVG source, a 32 px .ico and a 180 px Apple icon made from it, linked from
every app page and served at the site root (so /favicon.ico is never a 404)."""

import io
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.templating import STATIC_DIR

ICONS = STATIC_DIR / "icons"


def test_the_svg_source_is_plain_shapes() -> None:
    svg = (ICONS / "favicon.svg").read_text().lower()
    assert "<svg" in svg and "<script" not in svg and "href" not in svg and "onload" not in svg


def test_the_ico_is_32px_and_the_apple_icon_is_180px() -> None:
    ico = Image.open(ICONS / "favicon.ico")
    assert ico.format == "ICO" and ico.size == (32, 32)
    apple = Image.open(ICONS / "apple-touch-icon.png")
    assert apple.format == "PNG" and apple.size == (180, 180)
    corner = apple.convert("RGBA").getpixel((0, 0))
    assert isinstance(corner, tuple) and corner[3] == 255  # square and opaque: iOS rounds it


def test_the_generated_icons_really_show_the_toran() -> None:
    """Both files are the maroon toran icon, not a blank or broken-image picture."""
    maroon = (0x4A, 0x0E, 0x20, 255)
    ico = Image.open(ICONS / "favicon.ico").convert("RGBA")
    apple = Image.open(ICONS / "apple-touch-icon.png").convert("RGBA")
    assert ico.getpixel((3, 16)) == maroon and apple.getpixel((2, 90)) == maroon
    for icon in (ico, apple):
        colours = {icon.getpixel((x, y)) for x in range(icon.width) for y in range(icon.height)}
        assert len(colours) > 6  # maroon plus ivory, gold, saffron and green


@pytest.mark.parametrize("path", ["/", "/privacy", "/start"])
def test_pages_link_the_icons(client: TestClient, path: str) -> None:
    head = client.get(path).text.split("</head>", 1)[0]
    assert (
        'rel="icon" href="/static/icons/favicon.svg?v=' in head and 'type="image/svg+xml"' in head
    )
    assert 'rel="icon" href="/static/icons/favicon.ico?v=' in head and 'sizes="32x32"' in head
    assert 'rel="apple-touch-icon" href="/static/icons/apple-touch-icon.png?v=' in head
    assert '<meta name="theme-color" content="#4A0E20">' in head


@pytest.mark.parametrize(
    ("path", "media", "file"),
    [
        ("/favicon.ico", "image/x-icon", "favicon.ico"),
        ("/apple-touch-icon.png", "image/png", "apple-touch-icon.png"),
    ],
)
def test_root_icons_are_served_not_404(
    client: TestClient, path: str, media: str, file: str
) -> None:
    response = client.get(path)
    assert response.status_code == 200 and response.headers["content-type"].startswith(media)
    assert response.content == Path(ICONS / file).read_bytes()
    assert Image.open(io.BytesIO(response.content)).size in ((32, 32), (180, 180))


def test_the_linked_static_icons_are_served(client: TestClient) -> None:
    for name in ("favicon.svg", "favicon.ico", "apple-touch-icon.png"):
        assert client.get(f"/static/icons/{name}").status_code == 200
