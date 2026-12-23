"""Fetches and parses the external data. Raises SourceError on any failure."""

import json
import urllib.request
import xml.etree.ElementTree as ElementTree
from dataclasses import dataclass
from datetime import date, datetime
from email.utils import parsedate_to_datetime
from urllib.parse import urlencode

from teletext.config import City, FORECAST_DAYS, TIMEZONE

USER_AGENT = "teletext-prototype/0.1"
TIMEOUT_SECONDS = 20
# The real responses are tens of kilobytes; anything far larger is a fault.
MAX_RESPONSE_BYTES = 2_000_000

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


@dataclass(frozen=True)
class Headline:
    title: str
    link: str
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


def fetch_headlines(feed_url: str) -> list[Headline]:
    return parse_headlines(_download(feed_url))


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
    return parse_forecast(_download(f"{FORECAST_URL}?{query}"), cities)


def parse_headlines(feed: bytes) -> list[Headline]:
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
            headlines.append(Headline(title, link, _published(item), _topics(item)))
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


def _download(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            body = response.read(MAX_RESPONSE_BYTES + 1)
    except OSError as error:
        raise SourceError(f"{url}: {error}") from error
    if len(body) > MAX_RESPONSE_BYTES:
        raise SourceError(f"{url}: response is too large")
    return body
