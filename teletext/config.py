"""Site content settings: which pages exist and where their data comes from."""

from dataclasses import dataclass

SITE_NAME = "TEKSTI-TV"
AUTHOR = "JP Hakoluoto"
TIMEZONE = "Europe/Helsinki"
INDEX_PAGE = 100

# Keeps a page to a few screenfuls on a 320 pixel high display.
HEADLINES_PER_PAGE = 7
# How many top headlines the front page shows.
INDEX_HEADLINES = 3
# How many of an article's topics are shown under its headline.
TOPICS_PER_HEADLINE = 3


@dataclass(frozen=True)
class NewsSection:
    first_page: int
    title: str
    feed_url: str


@dataclass(frozen=True)
class WeatherSection:
    first_page: int
    title: str


@dataclass(frozen=True)
class City:
    name: str
    latitude: float
    longitude: float


TOP_NEWS = NewsSection(110, "Pääuutiset", "https://yle.fi/rss/uutiset/paauutiset")

# Page numbers must be ascending and at least PAGES_PER_SECTION apart.
SECTIONS = (
    TOP_NEWS,
    NewsSection(120, "Kotimaa", "https://yle.fi/rss/t/18-34837/fi"),
    NewsSection(130, "Ulkomaat", "https://yle.fi/rss/t/18-34953/fi"),
    NewsSection(200, "Urheilu", "https://yle.fi/rss/urheilu"),
    WeatherSection(400, "Sää"),
)
PAGES_PER_SECTION = 10

CITIES = (
    City("Helsinki", 60.17, 24.94),
    City("Turku", 60.45, 22.27),
    City("Tampere", 61.50, 23.79),
    City("Jyväskylä", 62.24, 25.75),
    City("Kuopio", 62.89, 27.68),
    City("Oulu", 65.01, 25.47),
    City("Rovaniemi", 66.50, 25.73),
)
FORECAST_DAYS = 3
