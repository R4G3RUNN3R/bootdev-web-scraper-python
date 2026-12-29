# Bounded Python Web Crawler

AI-assisted educational exercise for HTML extraction, recursive traversal,
async concurrency and JSON reporting. Not a production scraper, service or
commercial Voidsmith product.

## Local setup

Python 3.12 and uv are sufficient. The lock pins course-required wheel
versions; these are for training, not assertions of current security.
Use an isolated virtual environment and review dependency advisories before
reusing any code.

    uv sync --frozen --no-build
    uv run -m unittest -v

Tests use in-memory HTML and private synthetic loopback servers only; no
external network is required by the tests. The CLI accepts a URL, optional
concurrency and page count, then writes a sorted private JSON report.

External access is constrained to two course practice domains and exact
paths/rules: public DNS/TLS, robots.txt, no credential-bearing or query
URLs, no cross-origin redirects, at most one request per second, bounded
response bytes and hard page caps. It stops on a denial or provider error.
One graded ecommerce run returned 20 unique pages and the JSON checks
passed. The separate crawler-test.com lesson was blocked by its live
robots policy, which is respected. Do not bypass that policy. Obtain
permission before running any live crawl.

No scraped content, issued credentials, service data or course-provided
solution source is included.
