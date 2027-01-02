"""Turns data into HTML pages. Plain markup only, so that Opera Mini copes."""

from datetime import datetime
from html import escape

from teletext.config import (
    AUTHOR,
    DESCRIPTION,
    HEADLINES_PER_PAGE,
    INDEX_HEADLINES,
    INDEX_PAGE,
    SECTIONS,
    SITE_NAME,
    TOPICS_PER_HEADLINE,
    NewsSection,
    WeatherSection,
)
from teletext.sources import DayForecast, Headline

Section = NewsSection | WeatherSection
# A PNG, because feature phone browsers may not support SVG icons.
FAVICON = "favicon.png"

# Page number -> HTML document.
Pages = dict[int, str]

WEEKDAYS = ("ma", "ti", "ke", "to", "pe", "la", "su")

STYLE = (
    "body{background:#000;color:#fff;margin:4px;font-family:monospace}"
    "a{color:#0ff}"
    "p{margin:6px 0}"
    "h1{background:#00f;color:#ff0;font-size:1.2em;margin:4px 0;padding:2px}"
    ".g{color:#0f0}"
    ".r{border-top:1px solid #666;padding-top:4px}"
    ".c{color:#0ff}"
    ".y,.y a{color:#ff0}"
    ".d{color:#fff}"
)


def page_filename(number: int) -> str:
    # The front page has to be index.html for web servers to find it.
    if number == INDEX_PAGE:
        return "index.html"
    # The prefix is needed because GitHub Pages serves its own error page
    # instead of files named after some HTTP status codes, such as 400.html.
    return f"p{number}.html"


def render_index(top_headlines: list[Headline], updated: datetime) -> str:
    contents = [
        _page_link(section.first_page, f"{section.first_page} {section.title}")
        for section in SECTIONS
    ]
    news = [_headline(item, updated) for item in top_headlines[:INDEX_HEADLINES]]
    body = _rows(contents + news)
    navigation = _page_link(SECTIONS[0].first_page, "Seuraava")
    return _document(INDEX_PAGE, "Etusivu", body, navigation, updated)


def render_news(
    section: NewsSection, headlines: list[Headline], updated: datetime
) -> Pages:
    bodies = [
        _rows(
            [
                _headline(headline, updated)
                for headline in headlines[start : start + HEADLINES_PER_PAGE]
            ]
        )
        for start in range(0, len(headlines), HEADLINES_PER_PAGE)
    ]
    return _section_pages(section, bodies, updated)


def render_weather(
    section: WeatherSection, forecast: list[DayForecast], updated: datetime
) -> Pages:
    return _section_pages(section, [_weather_body(day) for day in forecast], updated)


def render_unavailable(section: Section, updated: datetime) -> Pages:
    return _section_pages(section, [["<p>Tietoja ei saatu haettua.</p>"]], updated)


def _section_pages(
    section: Section, bodies: list[list[str]], updated: datetime
) -> Pages:
    pages = {}
    for index, body in enumerate(bodies):
        number = section.first_page + index
        title = section.title
        if len(bodies) > 1:
            title += f" {index + 1}/{len(bodies)}"
        navigation = _navigation(section, number, is_last=index == len(bodies) - 1)
        pages[number] = _document(number, title, body, navigation, updated)
    return pages


def _navigation(section: Section, number: int, is_last: bool) -> str:
    """Link to the neighbouring pages.

    Other sections are linked by their first page only, because it always
    exists even if that section's page count changes.
    """
    position = SECTIONS.index(section)
    if number > section.first_page:
        previous_page = number - 1
    elif position > 0:
        previous_page = SECTIONS[position - 1].first_page
    else:
        previous_page = INDEX_PAGE

    if not is_last:
        next_page = number + 1
    elif position + 1 < len(SECTIONS):
        next_page = SECTIONS[position + 1].first_page
    else:
        next_page = INDEX_PAGE

    return " | ".join(
        (
            _page_link(previous_page, "Edellinen"),
            _page_link(INDEX_PAGE, "Etusivu"),
            _page_link(next_page, "Seuraava"),
        )
    )


def _weather_body(forecast: DayForecast) -> list[str]:
    day = forecast.day
    cities = [
        f'{escape(city.city)} <span class="d">{city.low}...{city.high}° '
        f"{escape(city.description)}</span>"
        for city in forecast.cities
    ]
    return [
        f"<p>{WEEKDAYS[day.weekday()]} {day.day}.{day.month}.</p>",
        *_rows(cities),
        _source("Open-Meteo.com", "https://open-meteo.com/"),
    ]


def _rows(contents: list[str]) -> list[str]:
    """Wrap each item in a row whose colour differs from its neighbours."""
    colours = ("c", "y")
    return [
        f'<p class="r {colours[index % len(colours)]}">{content}</p>'
        for index, content in enumerate(contents)
    ]


def _headline(headline: Headline, updated: datetime) -> str:
    source = headline.source
    target = ' target="_blank"' if source.opens_new_window else ""
    link = f'<a href="{escape(headline.link)}"{target}>{escape(headline.title)}</a>'
    details = f'<span class="g">{escape(source.name)}</span>'
    if extra := _headline_details(headline, updated):
        details += f" {escape(extra)}"
    lines = [link, f'<span class="d">{details}</span>']
    if source.shows_summary and headline.summary:
        lines.append(f'<span class="d">{escape(headline.summary)}</span>')
    return "<br>".join(lines)


def _headline_details(headline: Headline, updated: datetime) -> str:
    details = []
    if headline.published:
        published = headline.published.astimezone(updated.tzinfo)
        time = f"{published:%H.%M}"
        if published.date() != updated.date():
            time = f"{published.day}.{published.month}. {time}"
        details.append(time)
    if headline.source.shows_topics:
        details.extend(headline.topics[:TOPICS_PER_HEADLINE])
    return ", ".join(details)


def _source(name: str, link: str | None = None) -> str:
    label = f'<a href="{escape(link)}">{escape(name)}</a>' if link else escape(name)
    return f'<p class="g">Lähde: {label}</p>'


def _page_link(number: int, label: str) -> str:
    return f'<a href="{page_filename(number)}">{escape(label)}</a>'


def _document(
    number: int, title: str, body: list[str], navigation: str, updated: datetime
) -> str:
    timestamp = f"{updated.day}.{updated.month}. klo {updated:%H.%M}"
    window_title = SITE_NAME
    description = []
    if number == INDEX_PAGE:
        description = [f'<meta name="description" content="{escape(DESCRIPTION)}">']
    else:
        window_title += f" {number} {title}"
    lines = [
        "<!DOCTYPE html>",
        '<html lang="fi">',
        "<head>",
        '<meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width">',
        f'<meta name="author" content="{escape(AUTHOR)}">',
        *description,
        f"<title>{escape(window_title)}</title>",
        f'<link rel="icon" type="image/png" href="{FAVICON}">',
        f"<style>{STYLE}</style>",
        "</head>",
        "<body>",
        f'<div class="g">{number} {SITE_NAME}</div>',
        f"<h1>{escape(title)}</h1>",
        *body,
        f"<p>{navigation}</p>",
        f'<div class="g">Päivitetty {timestamp}</div>',
        "</body>",
        "</html>",
    ]
    return "\n".join(lines) + "\n"
