# Teletext site for feature phones

Made by JP Hakoluoto. More by me: [Jiidu Games](https://jiidu.github.io/games/).

Builds a very light teletext-style static site from public sources. It is meant
for small phones such as the Nokia 225 and its Opera Mini browser: no
JavaScript, images (apart from a tiny favicon) or web fonts. The pages are in Finnish.

## Usage

Requires Python 3.11 or later and no other packages.

```sh
python3 -m teletext            # writes the site to site/
python3 -m unittest            # runs the tests
python3 -m http.server -d site # preview at http://localhost:8000
```

If one news feed fails, it is left out. If all feeds of a section fail, or the
forecast does, the previous pages are kept and the exit code is 1.

## Publishing

`.github/workflows/publish.yml` builds the site every 30 minutes and on every
push to `main`, and publishes it to <https://jiidu.github.io/tekstitv/>. If a
whole section fails, nothing is published and the previous version stays online.
GitHub disables the schedule after 60 days without activity in the repository;
it can be enabled again on the Actions tab.

Opera Mini fetches pages through its own servers, so the phone can only open the
site from a public address.

## Pages

| Page | Content       | Sources                          |
| ---- | ------------- | -------------------------------- |
| 100  | Front page    | Yle, HS                          |
| 110  | Top news      | Yle, HS                          |
| 120  | Domestic news | Yle, HS, Ilta-Sanomat, Iltalehti |
| 130  | World news    | Yle, HS, Ilta-Sanomat, Iltalehti |
| 200  | Sports        | Yle, HS, Ilta-Sanomat, Iltalehti |
| 400  | Weather       | Open-Meteo                       |

Pages, cities and feeds are set in `teletext/config.py`.

## Source terms

- [Yle RSS terms](https://yle.fi/aihe/a/20-10008076): show unmodified headlines
  only, link each one directly to the article on Yle's site, and do not use the
  feed in paid services or advertising. This is why there are no summaries,
  only the publishing time and topic keywords.
- [HS](https://www.hs.fi/rss/) and [Iltalehti](https://www.iltalehti.fi/rss):
  headlines may not be used in commercial services, and other use of the
  material needs permission. Only headlines are shown.
- [Ilta-Sanomat](https://www.is.fi/rss/): the feeds may be used on other sites
  if the source is named and links open in a new window. Summaries are shown.
- [Open-Meteo](https://open-meteo.com/en/terms): the free API is for
  non-commercial use and the source must be credited.

## License

The code is available under the
[PolyForm Noncommercial License 1.0.0](LICENSE): it may be used, changed and
shared for noncommercial purposes only.

This license was chosen because the site is built on sources that restrict
commercial use: Yle, HS and Iltalehti do not allow their headlines in commercial
or paid services without permission, and the free Open-Meteo API is for
noncommercial use. The author also wants the project to stay noncommercial.

The license covers only the code. The headlines, summaries and forecasts belong
to their sources, and [their terms](#source-terms) apply to them.
