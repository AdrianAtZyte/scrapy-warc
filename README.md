# scrapy-feedexporter-warc

A Scrapy feed exporter for storing crawled web pages in [WARC](https://en.wikipedia.org/wiki/Web_ARChive) (Web ARChive) format.

WARC is the standard archival format used by the [Internet Archive](https://archive.org/) and many web-crawling pipelines. This library makes it easy to write WARC files directly from a Scrapy spider using the standard `FEEDS` mechanism.

---

## Installation

```bash
pip install scrapy-feedexporter-warc
```

Requires Python 3.9+ and Scrapy 2.6+.

---

## Quick start

### 1. Register the exporter in your Scrapy settings

```python
# settings.py

from scrapy_feedexporter_warc.exporters import WarcItemFilter

FEED_EXPORTERS = {
    "warc": "scrapy_feedexporter_warc.exporters.WarcExporter",
}

FEEDS = {
    "output.warc": {
        "format": "warc",
        # Only write WarcItem instances; skip all other item types.
        "item_filter": WarcItemFilter,
    },
}
```

### 2. Yield `WarcItem` objects from your spider

```python
# myspider.py

import scrapy
from scrapy_feedexporter_warc.items import WarcItem


class MySpider(scrapy.Spider):
    name = "my_spider"
    start_urls = ["https://example.com/"]

    def parse(self, response):
        yield WarcItem(
            url=response.url,
            status=response.status,
            headers=[
                (k, v[0])
                for k, v in response.headers.items()
            ],
            body=response.body,
            protocol="HTTP/1.1",
        )
```

Run the spider:

```bash
scrapy crawl my_spider
```

This produces an `output.warc` file containing one WARC response record per crawled page.

---

## `WarcItem` schema

`WarcItem` is the predefined item class that the exporter understands. All fields except `protocol` are **required** when an item is passed to the exporter; items with any required field missing are skipped with a warning.

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `url` | `str` | Yes | The URL of the HTTP response (final URL after redirects). Used as the WARC `Target-URI`. |
| `status` | `int` | Yes | HTTP status code, e.g. `200`. |
| `headers` | `list` | Yes | HTTP response headers as a list of `(name, value)` tuples. |
| `body` | `bytes` | Yes | Raw response body. |
| `protocol` | `str` | No | HTTP protocol version string. Defaults to `"HTTP/1.1"` when omitted. |

### Building headers from a Scrapy response

Scrapy stores response headers as `bytes` keys and `list[bytes]` values. The simplest way to convert them:

```python
headers = [(k, v[0]) for k, v in response.headers.items()]
```

---

## Configuration reference

### `FEED_EXPORTERS`

Register the WARC format so Scrapy knows which class to use:

```python
FEED_EXPORTERS = {
    "warc": "scrapy_feedexporter_warc.exporters.WarcExporter",
}
```

### `FEEDS`

Standard Scrapy `FEEDS` configuration. The `item_filter` key is strongly recommended so that only `WarcItem` instances reach the exporter:

```python
from scrapy_feedexporter_warc.exporters import WarcItemFilter

FEEDS = {
    "output.warc": {
        "format": "warc",
        "item_filter": WarcItemFilter,
    },
}
```

#### Gzip-compressed output (`.warc.gz`)

To write individually gzip-compressed WARC records (the standard `.warc.gz` format), pass `gzip=True` via the exporter's constructor. Because Scrapy does not forward arbitrary feed options to exporters, the recommended approach is to subclass `WarcExporter`:

```python
# settings.py
from scrapy_feedexporter_warc.exporters import WarcExporter, WarcItemFilter


class GzipWarcExporter(WarcExporter):
    def __init__(self, file, *args, **kwargs):
        kwargs.setdefault("gzip", True)
        super().__init__(file, *args, **kwargs)


FEED_EXPORTERS = {
    "warc.gz": "myproject.settings.GzipWarcExporter",
}

FEEDS = {
    "output.warc.gz": {
        "format": "warc.gz",
        "item_filter": WarcItemFilter,
    },
}
```

### Using `item_filter` with mixed item spiders

When a spider yields multiple item types (e.g. a `ProductItem` and a `WarcItem`), use `WarcItemFilter` to ensure that only `WarcItem` instances go to the WARC feed while other items continue to their own feeds:

```python
from scrapy_feedexporter_warc.exporters import WarcItemFilter

FEEDS = {
    # WARC archive – only WarcItems
    "pages.warc": {
        "format": "warc",
        "item_filter": WarcItemFilter,
    },
    # JSON Lines – only ProductItems (example)
    "products.jsonl": {
        "format": "jsonlines",
    },
}
```

---

## Running the tests

```bash
pip install -e ".[dev]"
pytest
```

---

## License

BSD-3-Clause. See [LICENSE](LICENSE).
