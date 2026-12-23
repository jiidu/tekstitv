import json
import logging
import re
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

from teletext.build import build_site
from teletext.config import CITIES, HEADLINES_PER_PAGE, TOP_NEWS
from teletext.render import render_index, render_news
from teletext.sources import (
    Headline,
    SourceError,
    describe_weather,
    parse_forecast,
    parse_headlines,
)

LOCAL_TIME = timezone(timedelta(hours=2))
UPDATED = datetime(2026, 1, 2, 3, 4, tzinfo=LOCAL_TIME)


def make_headlines(count):
    return [Headline(f"Title {i}", f"https://example.com/{i}") for i in range(count)]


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
            parse_headlines(feed), [Headline("Good", "https://example.com/a")]
        )

    def test_reads_time_and_topics(self):
        feed = (
            b"<rss><item><title>A</title><link>https://example.com/a</link>"
            b"<category>Oulu</category><category/>"
            b"<pubDate>Fri, 02 Jan 2026 01:30:00 +0200</pubDate></item></rss>"
        )
        headline = parse_headlines(feed)[0]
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
                self.assertIsNone(parse_headlines(feed)[0].published)

    def test_rejects_broken_and_empty_feeds(self):
        for feed in (b"<rss>", b"<rss/>"):
            with self.subTest(feed=feed), self.assertRaises(SourceError):
                parse_headlines(feed)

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


class RenderTest(unittest.TestCase):
    def test_splits_headlines_into_pages(self):
        pages = render_news(TOP_NEWS, make_headlines(HEADLINES_PER_PAGE + 1), UPDATED)
        self.assertEqual(list(pages), [110, 111])

    def test_escapes_headlines(self):
        headline = Headline("<b>A & B</b>", 'https://example.com/"x')
        page = render_news(TOP_NEWS, [headline], UPDATED)[110]
        self.assertIn("&lt;b&gt;A &amp; B&lt;/b&gt;", page)
        self.assertIn('href="https://example.com/&quot;x"', page)


    def test_shows_the_author(self):
        page = render_news(TOP_NEWS, make_headlines(1), UPDATED)[110]
        self.assertIn("Tekijä: JP Hakoluoto", page)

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
            (today, ">01.30, A, B, C<"),
            (today - timedelta(days=1), ">1.1. 01.30, A, B, C<"),
        ):
            headline = Headline("Title", "https://example.com/", published, topics)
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
