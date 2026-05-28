import scrapy


class WarcItem(scrapy.Item):
    """A Scrapy item representing an HTTP response to be stored in WARC format.

    Required fields:
        url (str): The URL of the HTTP response (the final URL after any
            redirects). Used as the WARC ``Target-URI``.
        status (int): The HTTP status code, e.g. ``200``.
        headers (list): HTTP response headers as a list of ``(name, value)``
            byte-string or string tuples, e.g.
            ``[(b"Content-Type", b"text/html")]``.
        body (bytes): The raw response body.

    Optional fields:
        protocol (str): The HTTP protocol version string, e.g. ``"HTTP/1.1"``.
            Defaults to ``"HTTP/1.1"`` when not provided.

    Example::

        from scrapy_feedexporter_warc.items import WarcItem

        item = WarcItem(
            url="https://example.com/",
            status=200,
            headers=[(b"Content-Type", b"text/html; charset=utf-8")],
            body=b"<html><body>Hello</body></html>",
            protocol="HTTP/1.1",
        )
    """

    # The URL of the HTTP response (final URL after redirects)
    url = scrapy.Field()

    # The HTTP status code, e.g. 200
    status = scrapy.Field()

    # HTTP response headers as a list of (name, value) tuples
    headers = scrapy.Field()

    # Raw response body as bytes
    body = scrapy.Field()

    # HTTP protocol version string, e.g. "HTTP/1.1"
    protocol = scrapy.Field()
