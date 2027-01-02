import io
import json
import logging
import re
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError, URLError

from teletext.build import build_site
from teletext.config import (
    CITIES,
    HEADLINES_PER_FEED,
    HEADLINES_PER_PAGE,
    INDEX_HEADLINES,
    TOP_NEWS,
    Feed,
    Source,
)
from teletext.render import render_index, render_news
from teletext.sources import (
    RETRY_DELAYS_SECONDS,
    Headline,
    SourceError,
    describe_weather,
    fetch_forecast,
    fetch_headlines,
    parse_forecast,
    parse_headlines,
)

SOURCE = Source("Paper", shows_topics=True)
LOCAL_TIME = timezone(timedelta(hours=2))
UPDATED = datetime(2026, 1, 2, 3, 4, tzinfo=LOCAL_TIME)


def make_headlines(count):
    return [Headline(SOURCE, f"Title {i}", f"https://example.com/{i}") for i in range(count)]


def make_forecast_response(city_count):
    daily = {
        "time": ["2026-01-02"],
        "weather_code": [71],
        "temperature_2m_max": [-0.4],
        "temperature_2m_min": [-9.6],
    }
    return json.dumps([{"daily": daily}] * city_count).encode()


class SourcesTest(unittest.TestCase):
    def test_skips_items_without_a_web_link(self):
        feed = (
            b"<rss><channel>"
            b"<item><title>Good</title><link>https://example.com/a</link></item>"
            b"<item><title>Bad</title><link>javascript:alert(1)</link></item>"
            b"</channel></rss>"
        )
        self.assertEqual(
            parse_headlines(feed, SOURCE), [Headline(SOURCE, "Good", "https://example.com/a")]
        )

    def test_reads_time_and_topics(self):
        feed = (
            b"<rss><item><title>A</title><link>https://example.com/a</link>"
            b"<category>Oulu</category><category/>"
            b"<pubDate>Fri, 02 Jan 2026 01:30:00 +0200</pubDate></item></rss>"
        )
        headline = parse_headlines(feed, SOURCE)[0]
        self.assertEqual(
            headline.published, datetime(2026, 1, 2, 1, 30, tzinfo=LOCAL_TIME)
        )
        self.assertEqual(headline.topics, ("Oulu",))

    def test_accepts_an_invalid_time(self):
        for time in (b"", b"yesterday", b"Fri, 02 Jan 2026 01:30:00"):
            feed = (
                b"<rss><item><title>A</title><link>https://example.com/a</link>"
                b"<pubDate>" + time + b"</pubDate></item></rss>"
            )
            with self.subTest(time=time):
                self.assertIsNone(parse_headlines(feed, SOURCE)[0].published)

    def test_rejects_broken_and_empty_feeds(self):
        for feed in (b"<rss>", b"<rss/>"):
            with self.subTest(feed=feed), self.assertRaises(SourceError):
                parse_headlines(feed, SOURCE)

    def test_parses_forecast(self):
        forecast = parse_forecast(make_forecast_response(len(CITIES)), CITIES)
        first = forecast[0].cities[0]
        self.assertEqual(
            (first.city, first.low, first.high, first.description),
            ("Helsinki", -10, 0, "lumisadetta"),
        )

    def test_rejects_unexpected_forecasts(self):
        for response in (b"oops", b"{}", b"[]", make_forecast_response(1)):
            with self.subTest(response=response), self.assertRaises(SourceError):
                parse_forecast(response, CITIES)

    def test_weather_code_ranges(self):
        for code, text in ((0, "selkeää"), (65, "sadetta"), (99, "ukkosta")):
            with self.subTest(code=code):
                self.assertEqual(describe_weather(code), text)


def make_feed(name, hours):
    items = "".join(
        f"<item><title>{name} {hour}</title>"
        f"<link>https://example.com/{name}/{hour}</link>"
        f"<pubDate>Fri, 02 Jan 2026 {hour:02}:00:00 +0200</pubDate></item>"
        for hour in hours
    )
    return f"<rss>{items}</rss>".encode()


class FetchHeadlinesTest(unittest.TestCase):
    FEEDS = (Feed(SOURCE, "a"), Feed(SOURCE, "b"))

    def fetch(self, *responses):
        with patch("teletext.sources._download", side_effect=responses):
            return [headline.title for headline in fetch_headlines(self.FEEDS)]

    def test_combines_feeds_newest_first(self):
        titles = self.fetch(make_feed("a", (1, 3)), make_feed("b", (2,)))
        self.assertEqual(titles, ["a 3", "b 2", "a 1"])

    def test_limits_each_feed_and_drops_duplicates(self):
        feed = make_feed("a", range(HEADLINES_PER_FEED + 3))
        titles = self.fetch(feed, feed)
        self.assertEqual(len(titles), HEADLINES_PER_FEED)
        self.assertEqual(titles[0], f"a {HEADLINES_PER_FEED + 2}")

    def test_one_failed_feed_is_left_out(self):
        with self.assertLogs("teletext.sources", "WARNING"):
            titles = self.fetch(SourceError("down"), make_feed("b", (2,)))
        self.assertEqual(titles, ["b 2"])

    def test_fails_when_every_feed_fails(self):
        with (
            self.assertLogs("teletext.sources", "WARNING"),
            self.assertRaises(SourceError),
        ):
            self.fetch(SourceError("down"), SourceError("down"))


class FetchForecastTest(unittest.TestCase):
    def setUp(self):
        self.sleep = self.start_patch("teletext.sources.time.sleep")
        self.urlopen = self.start_patch("teletext.sources.urllib.request.urlopen")

    def start_patch(self, target):
        patcher = patch(target)
        self.addCleanup(patcher.stop)
        return patcher.start()

    def http_error(self, status):
        error = HTTPError("https://example.com/", status, "error", {}, None)
        self.addCleanup(error.close)
        return error

    def waits(self):
        return tuple(call.args[0] for call in self.sleep.call_args_list)

    def test_tries_again_after_a_temporary_error(self):
        response = io.BytesIO(make_forecast_response(len(CITIES)))
        self.urlopen.side_effect = [self.http_error(429), URLError("down"), response]
        with self.assertLogs("teletext.sources", "WARNING"):
            forecast = fetch_forecast(CITIES)
        self.assertEqual(len(forecast), 1)
        self.assertEqual(self.waits(), RETRY_DELAYS_SECONDS)

    def test_gives_up_after_the_last_try(self):
        self.urlopen.side_effect = self.http_error(503)
        with (
            self.assertLogs("teletext.sources", "WARNING"),
            self.assertRaises(SourceError),
        ):
            fetch_forecast(CITIES)
        self.assertEqual(self.urlopen.call_count, len(RETRY_DELAYS_SECONDS) + 1)

    def test_does_not_repeat_a_rejected_request(self):
        self.urlopen.side_effect = self.http_error(400)
        with self.assertRaises(SourceError):
            fetch_forecast(CITIES)
        self.assertEqual(self.urlopen.call_count, 1)
        self.assertEqual(self.waits(), ())


class RenderTest(unittest.TestCase):
    def test_splits_headlines_into_pages(self):
        pages = render_news(TOP_NEWS, make_headlines(HEADLINES_PER_PAGE + 1), UPDATED)
        self.assertEqual(list(pages), [110, 111])

    def test_escapes_headlines(self):
        headline = Headline(SOURCE, "<b>A & B</b>", 'https://example.com/"x')
        page = render_news(TOP_NEWS, [headline], UPDATED)[110]
        self.assertIn("&lt;b&gt;A &amp; B&lt;/b&gt;", page)
        self.assertIn('href="https://example.com/&quot;x"', page)


    def test_summary_and_new_window_depend_on_the_source(self):
        for allowed in (True, False):
            source = Source("Paper", shows_summary=allowed, opens_new_window=allowed)
            headline = Headline(source, "Title", "https://example.com/", "Summary")
            with self.subTest(allowed=allowed):
                page = render_news(TOP_NEWS, [headline], UPDATED)[110]
                self.assertEqual("Summary" in page, allowed)
                self.assertEqual('target="_blank"' in page, allowed)
                self.assertIn("Paper", page)

    def test_names_the_author_only_in_the_metadata(self):
        page = render_news(TOP_NEWS, make_headlines(1), UPDATED)[110]
        self.assertIn('<meta name="author" content="JP Hakoluoto">', page)
        self.assertEqual(page.count("JP Hakoluoto"), 1)

    def test_only_the_front_page_has_a_description(self):
        index = render_index(make_headlines(1), UPDATED)
        page = render_news(TOP_NEWS, make_headlines(1), UPDATED)[110]
        self.assertIn('<meta name="description"', index)
        self.assertNotIn('<meta name="description"', page)

    def test_front_page_shows_the_top_headlines(self):
        page = render_index(make_headlines(INDEX_HEADLINES + 1), UPDATED)
        self.assertEqual(page.count('<span class="g">'), INDEX_HEADLINES)

    def test_alternates_headline_colours(self):
        page = render_news(TOP_NEWS, make_headlines(3), UPDATED)[110]
        self.assertEqual(page.count('<p class="r c"><a'), 2)
        self.assertEqual(page.count('<p class="r y"><a'), 1)

    def test_front_page_colours_alternate_from_contents_to_news(self):
        page = render_index(make_headlines(3), UPDATED)
        colours = re.findall(r'<p class="r (.)">', page)
        self.assertEqual("".join(colours), "cycycycy")

    def test_shows_local_time_and_first_topics(self):
        # 23:30 UTC on 1 January is already 2 January in local time.
        today = datetime(2026, 1, 1, 23, 30, tzinfo=timezone.utc)
        topics = ("A", "B", "C", "D")
        for published, expected in (
            (today, "</span> 01.30, A, B, C<"),
            (today - timedelta(days=1), "</span> 1.1. 01.30, A, B, C<"),
        ):
            headline = Headline(SOURCE, "Title", "https://example.com/", "", published, topics)
            with self.subTest(published=published):
                page = render_news(TOP_NEWS, [headline], UPDATED)[110]
                self.assertIn(expected, page)


class BuildTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.output = Path(directory.name)
        logging.disable(logging.CRITICAL)
        self.addCleanup(logging.disable, logging.NOTSET)

    def build(self, **headlines):
        with (
            patch("teletext.build.fetch_headlines", **headlines),
            patch("teletext.build.fetch_forecast", side_effect=SourceError("down")),
        ):
            return build_site(self.output, UPDATED)

    def test_failed_source_gets_a_notice_page(self):
        self.assertFalse(self.build(return_value=make_headlines(1)))
        self.assertIn("ei saatu", (self.output / "p400.html").read_text("utf-8"))

    def test_site_has_title_and_favicon(self):
        self.build(return_value=make_headlines(1))
        index = (self.output / "index.html").read_text("utf-8")
        page = (self.output / "p110.html").read_text("utf-8")
        self.assertIn("<title>TEKSTI-TV</title>", index)
        self.assertIn("<title>TEKSTI-TV 110 Pääuutiset</title>", page)
        self.assertIn('href="favicon.png"', index)
        self.assertTrue((self.output / "favicon.png").exists())

    def test_failure_keeps_the_previous_pages(self):
        self.build(return_value=make_headlines(HEADLINES_PER_PAGE + 1))
        self.build(side_effect=SourceError("down"))
        self.assertIn("Title 0", (self.output / "p110.html").read_text("utf-8"))
        self.assertTrue((self.output / "p111.html").exists())

    def test_removes_leftover_pages(self):
        self.build(return_value=make_headlines(HEADLINES_PER_PAGE + 1))
        self.build(return_value=make_headlines(1))
        self.assertFalse((self.output / "p111.html").exists())


if __name__ == "__main__":
    unittest.main()
