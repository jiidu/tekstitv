"""Fetches and parses the external data. Raises SourceError on any failure."""

import json
import logging
import time
import urllib.request
import xml.etree.ElementTree as ElementTree
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime, timezone
from email.utils import parsedate_to_datetime
from http import HTTPStatus
from urllib.error import HTTPError
from urllib.parse import urlencode

from teletext.config import (
    FORECAST_DAYS,
    HEADLINES_PER_FEED,
    TIMEZONE,
    City,
    Feed,
    Source,
)

logger = logging.getLogger(__name__)

USER_AGENT = "teletext-prototype/0.1"
TIMEOUT_SECONDS = 20
# The real responses are tens of kilobytes; anything far larger is a fault.
MAX_RESPONSE_BYTES = 2_000_000
# Waits before each new try. Open-Meteo counts requests per minute, so the last
# wait is a full minute. The total must stay well under the publish job's timeout.
RETRY_DELAYS_SECONDS = (15, 60)

FORECAST_URL = "https://api.open-meteo.com/v1/forecast"

# WMO weather codes used by Open-Meteo, grouped by the first code of each range.
WEATHER_DESCRIPTIONS = (
    (0, "selkeää"),
    (1, "melko selkeää"),
    (2, "puolipilvistä"),
    (3, "pilvistä"),
    (45, "sumua"),
    (51, "tihkua"),
    (56, "jäätävää tihkua"),
    (61, "sadetta"),
    (66, "jäätävää sadetta"),
    (71, "lumisadetta"),
    (80, "sadekuuroja"),
    (85, "lumikuuroja"),
    (95, "ukkosta"),
)


class SourceError(Exception):
    """The source could not be reached or its data was not understood."""


class TemporarySourceError(SourceError):
    """The same request may work later."""


@dataclass(frozen=True)
class Headline:
    source: Source
    title: str
    link: str
    summary: str = ""
    published: datetime | None = None
    topics: tuple[str, ...] = ()


@dataclass(frozen=True)
class CityForecast:
    city: str
    low: int
    high: int
    description: str


@dataclass(frozen=True)
class DayForecast:
    day: date
    cities: tuple[CityForecast, ...]


def fetch_headlines(feeds: tuple[Feed, ...]) -> list[Headline]:
    """Combine the feeds, newest first. Fails only if every feed fails."""
    # Keyed by link, because the same article can be in several feeds.
    headlines = {}
    for feed in feeds:
        try:
            newest = _newest_first(parse_headlines(_download(feed.url), feed.source))
        except SourceError as error:
            logger.warning("%s left out: %s", feed.source.name, error)
            continue
        for headline in newest[:HEADLINES_PER_FEED]:
            headlines.setdefault(headline.link, headline)
    if not headlines:
        raise SourceError("none of the feeds worked")
    return _newest_first(headlines.values())


def fetch_forecast(cities: tuple[City, ...]) -> list[DayForecast]:
    query = urlencode(
        {
            "latitude": ",".join(str(city.latitude) for city in cities),
            "longitude": ",".join(str(city.longitude) for city in cities),
            "daily": "weather_code,temperature_2m_max,temperature_2m_min",
            "timezone": TIMEZONE,
            "forecast_days": FORECAST_DAYS,
        },
        safe=",/",
    )
    return parse_forecast(_download_with_retries(f"{FORECAST_URL}?{query}"), cities)


def parse_headlines(feed: bytes, source: Source) -> list[Headline]:
    try:
        root = ElementTree.fromstring(feed)
    except ElementTree.ParseError as error:
        raise SourceError(f"invalid feed: {error}") from error

    headlines = []
    for item in root.iter("item"):
        title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        # Only web links are safe to put on the page.
        if title and link.startswith("https://"):
            headlines.append(
                Headline(
                    source=source,
                    title=title,
                    link=link,
                    summary=(item.findtext("description") or "").strip(),
                    published=_published(item),
                    topics=_topics(item),
                )
            )
    if not headlines:
        raise SourceError("the feed has no headlines")
    return headlines


def parse_forecast(response: bytes, cities: tuple[City, ...]) -> list[DayForecast]:
    try:
        daily_by_city = [location["daily"] for location in json.loads(response)]
        days = daily_by_city[0]["time"]
        return [
            DayForecast(
                date.fromisoformat(day),
                tuple(
                    _city_forecast(city, daily, index)
                    for city, daily in zip(cities, daily_by_city, strict=True)
                ),
            )
            for index, day in enumerate(days)
        ]
    except (ValueError, KeyError, IndexError, TypeError) as error:
        raise SourceError(f"invalid forecast: {error!r}") from error


def describe_weather(code: int) -> str:
    description = WEATHER_DESCRIPTIONS[0][1]
    for first_code, text in WEATHER_DESCRIPTIONS:
        if code >= first_code:
            description = text
    return description


def _newest_first(headlines: Iterable[Headline]) -> list[Headline]:
    # Headlines without a time go last.
    oldest = datetime.min.replace(tzinfo=timezone.utc)
    return sorted(
        headlines,
        key=lambda headline: headline.published or oldest,
        reverse=True,
    )


def _published(item: ElementTree.Element) -> datetime | None:
    try:
        published = parsedate_to_datetime(item.findtext("pubDate") or "")
    except ValueError:
        # The time is only extra information, so the headline is still usable.
        return None
    # A time without an offset cannot be converted to local time reliably.
    return published if published.tzinfo else None


def _topics(item: ElementTree.Element) -> tuple[str, ...]:
    topics = ((category.text or "").strip() for category in item.iter("category"))
    return tuple(topic for topic in topics if topic)


def _city_forecast(city: City, daily: dict, index: int) -> CityForecast:
    return CityForecast(
        city=city.name,
        low=round(daily["temperature_2m_min"][index]),
        high=round(daily["temperature_2m_max"][index]),
        description=describe_weather(daily["weather_code"][index]),
    )


def _download_with_retries(url: str) -> bytes:
    for delay in RETRY_DELAYS_SECONDS:
        try:
            return _download(url)
        except TemporarySourceError as error:
            logger.warning("trying again in %d s: %s", delay, error)
            time.sleep(delay)
    return _download(url)


def _download(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            body = response.read(MAX_RESPONSE_BYTES + 1)
    except HTTPError as error:
        error_type = TemporarySourceError if _is_temporary(error.code) else SourceError
        raise error_type(f"{url}: {error}") from error
    except OSError as error:
        raise TemporarySourceError(f"{url}: {error}") from error
    if len(body) > MAX_RESPONSE_BYTES:
        raise SourceError(f"{url}: response is too large")
    return body


def _is_temporary(status: int) -> bool:
    return (
        status == HTTPStatus.TOO_MANY_REQUESTS
        or status >= HTTPStatus.INTERNAL_SERVER_ERROR
    )
