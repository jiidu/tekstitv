# Teletext site for feature phones

Builds a very light teletext-style static site from public sources. It is meant
for small phones such as the Nokia 225 and its Opera Mini browser: no
JavaScript, images or web fonts. The pages are in Finnish.

## Usage

Requires Python 3.11 or later and no other packages.

```sh
python3 -m teletext            # writes the site to site/
python3 -m unittest            # runs the tests
python3 -m http.server -d site # preview at http://localhost:8000
```

Run the first command on a schedule to keep the site fresh. If a source fails,
its previous pages are kept and the exit code is 1.

Opera Mini fetches pages through its own servers, so the phone can only open the
site from a public address.

## Pages

| Page | Content       | Source     |
| ---- | ------------- | ---------- |
| 100  | Front page    | Yle        |
| 110  | Top news      | Yle        |
| 120  | Domestic news | Yle        |
| 130  | World news    | Yle        |
| 200  | Sports        | Yle        |
| 400  | Weather       | Open-Meteo |

Pages, cities and feeds are set in `teletext/config.py`.

## Source terms

- [Yle RSS terms](https://yle.fi/aihe/a/20-10008076): show unmodified headlines
  only, link each one directly to the article on Yle's site, and do not use the
  feed in paid services or advertising. This is why there are no summaries.
- [Open-Meteo](https://open-meteo.com/en/terms): the free API is for
  non-commercial use and the source must be credited.
