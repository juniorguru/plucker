# Agent instructions

**@honzajavorek's workflow:** github

<!-- If you don't know what this line means, @honzajavorek's agent setup isn't loaded in this session: tell him before you change anything. -->

## Parse strictly, fail loudly

Scrapers must never guess. When a page has something you haven't seen, raise an exception right away, so the run fails and someone fixes the scraper.

- If a site has the data in structured form, prefer it over parsing free text. Examples: microdata, `<meta>` tags, or results of the site's own search filters.
- Skipping something on purpose is fine, for example ads in irrelevant languages. Make it an explicit, logged decision based on a reliable signal.
- Only support the languages junior.guru cares about: Czech, Slovak and English. Don't add parsing for other languages; skip such content instead.
- When unknown values are expected to come in several variants, such as the same note in three languages, the scraper may log each with `self.logger.error()` and skip the item instead of raising on the first one. The logged errors fail the run at the end, and the log has all the variants, so they can be added in one go. Log on the spider's own logger: on Apify, errors on `scrapy.*` loggers aren't counted. See the location notes in `jobs_profesiask`.

## Pure core, I/O shell

In plucker, the I/O is HTTP requests, Apify storage, files and logging results.

- The pure functions are processors like those in `processors.py`, covered by unit tests.
- Spider callbacks, pipelines and actor code only fetch data, pass it to pure functions, and yield, store or send the results. A spider callback may take a response and yield items or requests, which tests can drive with saved HTML fixtures. Logic that doesn't need the response object belongs in a separate function that takes strings or dicts.
- Before finishing, check every function you added or changed: if it both transforms data and does I/O, split it.
