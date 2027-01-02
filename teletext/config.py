"""Site content settings: which pages exist and where their data comes from."""

from dataclasses import dataclass

SITE_NAME = "TEKSTI-TV"
AUTHOR = "JP Hakoluoto"
# Shown by search engines under the link to the front page.
DESCRIPTION = (
    "Kevyt teksti-TV-tyylinen uutissivu: pääuutiset, kotimaa, ulkomaat, urheilu ja "
    "sää. Toimii myös peruspuhelimissa."
)
TIMEZONE = "Europe/Helsinki"
INDEX_PAGE = 100

# Keeps a page to a few screenfuls on a 320 pixel high display.
HEADLINES_PER_PAGE = 7
# How many top headlines the front page shows.
INDEX_HEADLINES = 10
# The newest headlines taken from each feed, so that no source fills a section.
HEADLINES_PER_FEED = 7
# How many of an article's topics are shown under its headline.
TOPICS_PER_HEADLINE = 3


@dataclass(frozen=True)
class Source:
    """A publisher and what its feed terms allow or require."""

    name: str
    # Only for feeds whose topics say more than the section name.
    shows_topics: bool = False
    shows_summary: bool = False
    opens_new_window: bool = False


@dataclass(frozen=True)
class Feed:
    source: Source
    url: str


@dataclass(frozen=True)
class NewsSection:
    first_page: int
    title: str
    feeds: tuple[Feed, ...]


@dataclass(frozen=True)
class WeatherSection:
    first_page: int
    title: str


@dataclass(frozen=True)
class City:
    name: str
    latitude: float
    longitude: float


YLE = Source("Yle", shows_topics=True)
HS = Source("HS")
ILTALEHTI = Source("Iltalehti")
# The terms allow using the feed itself and ask for links in a new window.
ILTA_SANOMAT = Source("Ilta-Sanomat", shows_summary=True, opens_new_window=True)

# Only feeds picked by editors, because the front page shows these.
TOP_NEWS = NewsSection(
    110,
    "Pääuutiset",
    (
        Feed(YLE, "https://yle.fi/rss/uutiset/paauutiset"),
        Feed(HS, "https://www.hs.fi/rss/teasers/etusivu.xml"),
    ),
)

# Page numbers must be ascending and at least PAGES_PER_SECTION apart.
SECTIONS = (
    TOP_NEWS,
    NewsSection(
        120,
        "Kotimaa",
        (
            Feed(YLE, "https://yle.fi/rss/t/18-34837/fi"),
            Feed(HS, "https://www.hs.fi/rss/suomi.xml"),
            Feed(ILTA_SANOMAT, "https://www.is.fi/rss/kotimaa.xml"),
            Feed(ILTALEHTI, "https://www.iltalehti.fi/rss/kotimaa.xml"),
        ),
    ),
    NewsSection(
        130,
        "Ulkomaat",
        (
            Feed(YLE, "https://yle.fi/rss/t/18-34953/fi"),
            Feed(HS, "https://www.hs.fi/rss/maailma.xml"),
            Feed(ILTA_SANOMAT, "https://www.is.fi/rss/ulkomaat.xml"),
            Feed(ILTALEHTI, "https://www.iltalehti.fi/rss/ulkomaat.xml"),
        ),
    ),
    NewsSection(
        200,
        "Urheilu",
        (
            Feed(YLE, "https://yle.fi/rss/urheilu"),
            Feed(HS, "https://www.hs.fi/rss/urheilu.xml"),
            Feed(ILTA_SANOMAT, "https://www.is.fi/rss/urheilu.xml"),
            Feed(ILTALEHTI, "https://www.iltalehti.fi/rss/urheilu.xml"),
        ),
    ),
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
