# Contributing

Thanks for your interest! I make my projects in the hope that others will enjoy them and find them useful too, so contributions of all kinds are welcome and encouraged:

- **Ideas and feedback:** open an issue to suggest a feature, report a bug or tell me how you use the project.
- **Development:** fixes, new features, tests, translations and documentation. For larger changes, open an issue first so we can agree on the direction.
- **Media:** screenshots, photos and videos of the site on real phones. The pages themselves stay free of images. Only share work you made yourself or have the right to share, and mention its source and license.

Small contributions matter too, and you don't need to be an expert. If you're unsure about something, just ask.

## Getting started

You need Python 3.11 or later and no other packages.

```sh
python3 -m teletext            # writes the site to site/
python3 -m unittest            # runs the tests
python3 -m http.server -d site # preview at http://localhost:8000
```

Keep the pages light enough for feature phones: no JavaScript, images or web fonts. New sources must allow this kind of use; see the [source terms](README.md#source-terms).

Fork the repo, make your change in a branch created from `dev`, and open a pull request to `dev`. Describe what you changed and how you tested it.

## License of contributions

The code is licensed under the [MIT License](LICENSE). By sending a contribution you agree that it is released under the same terms.
