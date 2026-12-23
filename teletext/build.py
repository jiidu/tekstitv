"""Builds the whole site into a directory."""

import logging
import shutil
from datetime import datetime
from pathlib import Path

from teletext.config import (
    CITIES,
    INDEX_PAGE,
    PAGES_PER_SECTION,
    SECTIONS,
    TOP_NEWS,
    NewsSection,
)
from teletext.render import (
    FAVICON,
    Pages,
    Section,
    page_filename,
    render_index,
    render_news,
    render_unavailable,
    render_weather,
)
from teletext.sources import SourceError, fetch_forecast, fetch_headlines

STATIC_DIRECTORY = Path(__file__).parent / "static"

logger = logging.getLogger(__name__)


def build_site(output: Path, updated: datetime) -> bool:
    """Write all pages. Returns False if a whole section failed."""
    output.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(STATIC_DIRECTORY / FAVICON, output / FAVICON)
    top_headlines = []
    all_succeeded = True

    for section in SECTIONS:
        try:
            if isinstance(section, NewsSection):
                headlines = fetch_headlines(section.feeds)
                if section == TOP_NEWS:
                    top_headlines = headlines
                pages = render_news(section, headlines, updated)
            else:
                pages = render_weather(section, fetch_forecast(CITIES), updated)
        except SourceError as error:
            all_succeeded = False
            logger.error("%s: %s", section.title, error)
            # An older page with its own timestamp beats an error message.
            if (output / page_filename(section.first_page)).exists():
                continue
            pages = render_unavailable(section, updated)
        _write_section(output, section, pages)

    _write_page(output, INDEX_PAGE, render_index(top_headlines, updated))
    return all_succeeded


def _write_section(output: Path, section: Section, pages: Pages) -> None:
    for number in range(section.first_page, section.first_page + PAGES_PER_SECTION):
        if number in pages:
            _write_page(output, number, pages[number])
        else:
            # Left over from an earlier build that had more pages.
            (output / page_filename(number)).unlink(missing_ok=True)


def _write_page(output: Path, number: int, html: str) -> None:
    (output / page_filename(number)).write_text(html, encoding="utf-8")
