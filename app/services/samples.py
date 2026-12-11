"""Sample businesses (is_sample) used for demos, the theme gallery and tests."""

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal

from app.schemas import BusinessProfile
from app.services.site_images import SitePhoto, sample_photo_bytes

# How a sample's own photo is labelled where it is shown: a free stock photo ("Sample photo") or
# an AI-made picture ("Illustrative image"). Set per photo in the sample file with "label".
PhotoLabel = Literal["sample", "illustrative"]
PHOTO_LABELS: tuple[PhotoLabel, ...] = ("sample", "illustrative")

SAMPLES_DIR = Path(__file__).resolve().parents[2] / "tests" / "fixtures" / "profiles"


@dataclass(frozen=True)
class Sample:
    """One sample business: its record fields, profile and sample photos.

    owner_name is a made-up first name, always shown as fictional. hero_label says how the
    business's own photo (subject None) is labelled. card_photo is an optional picture for the
    home page gallery card only: it is never part of photos, so the generated site, its files
    and its Readiness Score do not change when it is added or swapped.
    """

    slug: str
    display_name: str
    theme: str
    profile: BusinessProfile
    photos: tuple[SitePhoto, ...]
    owner_name: str = ""
    hero_label: PhotoLabel = "sample"
    card_photo: SitePhoto | None = None
    card_label: PhotoLabel = "sample"

    @property
    def hero_photo(self) -> SitePhoto | None:
        """The photo of the business itself, if the sample has one."""
        return next((p for p in self.photos if p.subject is None), None)

    @property
    def gallery_photo(self) -> tuple[SitePhoto, PhotoLabel] | None:
        """The gallery card's picture and label: the card-only photo first, else the hero."""
        if self.card_photo is not None:
            return self.card_photo, self.card_label
        hero = self.hero_photo
        return (hero, self.hero_label) if hero is not None else None


def _label(path: Path, photo: dict[str, Any]) -> PhotoLabel:
    label = photo.get("label", "sample")
    if label not in PHOTO_LABELS:
        raise ValueError(f"{path.name}: photo label must be one of {PHOTO_LABELS}")
    return label  # type: ignore[no-any-return]


def _load(path: Path) -> Sample:
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("is_sample") is not True:
        raise ValueError(f"{path.name} must set is_sample: true")
    photos = tuple(
        SitePhoto(subject=p.get("subject"), sample_photo=p["sample_photo"]) for p in data["photos"]
    )
    hero: dict[str, Any] = next((p for p in data["photos"] if p.get("subject") is None), {})
    card: dict[str, Any] | None = data.get("card_photo")
    if card is not None:
        try:
            sample_photo_bytes(card["sample_photo"])
        except (KeyError, ValueError) as exc:
            raise ValueError(f"{path.name}: card_photo needs a sample_photo file") from exc
    return Sample(
        slug=data["slug"],
        display_name=data["display_name"],
        theme=data["theme"],
        profile=BusinessProfile.model_validate(data["profile"]),
        photos=photos,
        owner_name=str(data.get("owner_name", "")),
        hero_label=_label(path, hero),
        card_photo=SitePhoto(sample_photo=card["sample_photo"]) if card else None,
        card_label=_label(path, card) if card else "sample",
    )


@lru_cache
def load_samples() -> tuple[Sample, ...]:
    """All sample businesses, sorted by slug."""
    return tuple(_load(p) for p in sorted(SAMPLES_DIR.glob("*.json")))


def get_sample(slug: str) -> Sample | None:
    """One sample by slug."""
    return next((s for s in load_samples() if s.slug == slug), None)
