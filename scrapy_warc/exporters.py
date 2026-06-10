import logging
from http import HTTPStatus
from io import BytesIO

from scrapy.exporters import BaseItemExporter
from scrapy.extensions.feedexport import ItemFilter
from warcio.statusandheaders import StatusAndHeaders
from warcio.warcwriter import WARCWriter

from scrapy_warc.items import WarcItem

logger = logging.getLogger(__name__)

_HTTP_STATUS_TO_PHRASE = {s.value: s.phrase for s in HTTPStatus}

_REQUIRED_FIELDS = ("url", "status", "headers", "body")


class WarcExporter(BaseItemExporter):
    """Scrapy feed exporter that writes items as WARC response records.

    Each exported item must be a :class:`~scrapy_warc.items.WarcItem`
    (or a compatible mapping) with the following fields:

    - ``url`` (str): The URL of the HTTP response.
    - ``status`` (int): The HTTP status code.
    - ``headers`` (list): HTTP response headers as ``[(name, value), ...]``.
    - ``body`` (bytes): The raw response body.
    - ``protocol`` (str, optional): HTTP protocol version. Defaults to ``"HTTP/1.1"``.

    Items with any required field missing or ``None`` are skipped with a warning.

    Args:
        file: A writable binary file-like object to write WARC records into.
        gzip (bool): If ``True``, each WARC record is individually
            gzip-compressed (appropriate for ``.warc.gz`` output files).
            Defaults to ``False``.

    Configure via Scrapy's ``FEED_EXPORTERS`` and ``FEEDS`` settings::

        # settings.py
        from scrapy_warc.exporters import WarcItemFilter

        FEED_EXPORTERS = {
            "warc": "scrapy_warc.exporters.WarcExporter",
        }

        FEEDS = {
            "output.warc": {
                "format": "warc",
                "item_filter": WarcItemFilter,
            },
        }
    """

    def __init__(self, file, *args, gzip=False, **kwargs):
        super().__init__(**kwargs)
        self._writer = WARCWriter(file, gzip=gzip)

    def export_item(self, item):
        missing = [f for f in _REQUIRED_FIELDS if item.get(f) is None]
        if missing:
            logger.warning(
                "Skipping item with missing required WARC fields %s. Item: %r",
                missing,
                dict(item),
            )
            return

        http_headers = self._build_http_headers(item)

        body = item["body"]
        if isinstance(body, str):
            body = body.encode("utf-8")

        record = self._writer.create_warc_record(
            item["url"],
            "response",
            payload=BytesIO(body),
            http_headers=http_headers,
        )
        self._writer.write_record(record)

    def _build_http_headers(self, item):
        status_code = item["status"]
        phrase = _HTTP_STATUS_TO_PHRASE.get(status_code, "")
        status_line = f"{status_code} {phrase}".strip()
        protocol = item.get("protocol") or "HTTP/1.1"
        headers = item.get("headers") or []
        return StatusAndHeaders(status_line, headers, protocol=protocol)


class GzipWarcExporter(WarcExporter):
    """:class:`WarcExporter` variant that gzip-compresses each WARC record.

    This is a convenience subclass for writing the standard ``.warc.gz``
    format without having to set ``gzip=True`` yourself. Because Scrapy does
    not forward arbitrary feed options to exporters, register this class as a
    separate feed format instead of passing ``gzip`` through ``FEEDS``::

        # settings.py
        from scrapy_warc.exporters import WarcItemFilter

        FEED_EXPORTERS = {
            "warc.gz": "scrapy_warc.exporters.GzipWarcExporter",
        }

        FEEDS = {
            "output.warc.gz": {
                "format": "warc.gz",
                "item_filter": WarcItemFilter,
            },
        }
    """

    def __init__(self, file, *args, **kwargs):
        kwargs.setdefault("gzip", True)
        super().__init__(file, *args, **kwargs)


class WarcItemFilter(ItemFilter):
    """Feed item filter that accepts only :class:`~scrapy_warc.items.WarcItem` instances.

    Use this as the ``item_filter`` in a FEEDS entry to ensure that only
    ``WarcItem`` objects are written to the WARC output, even when the spider
    yields mixed item types::

        FEEDS = {
            "output.warc": {
                "format": "warc",
                "item_filter": WarcItemFilter,
            },
        }
    """

    def accepts(self, item):
        return isinstance(item, WarcItem)
