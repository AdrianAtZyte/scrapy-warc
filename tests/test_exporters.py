"""Tests for WarcExporter and WarcItemFilter."""

import logging
from io import BytesIO

import pytest
import scrapy
from warcio.archiveiterator import ArchiveIterator

from scrapy_warc.exporters import GzipWarcExporter, WarcExporter, WarcItemFilter
from scrapy_warc.items import WarcItem

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

_DEFAULT_HEADERS = [(b"Content-Type", b"text/html; charset=utf-8")]
_DEFAULT_BODY = b"<html><body>Hello, world!</body></html>"


class OtherItem(scrapy.Item):
    """A non-WARC scrapy item used to verify filter rejection."""

    name = scrapy.Field()


def make_warc_item(**overrides):
    """Return a fully-populated WarcItem with sensible defaults."""
    fields = {
        "url": "https://example.com/",
        "status": 200,
        "headers": _DEFAULT_HEADERS,
        "body": _DEFAULT_BODY,
        "protocol": "HTTP/1.1",
    }
    fields.update(overrides)
    return WarcItem(**fields)


def export_items(*items):
    """Export *items* through WarcExporter and return the WARC bytes."""
    buf = BytesIO()
    exporter = WarcExporter(buf)
    exporter.start_exporting()
    for item in items:
        exporter.export_item(item)
    exporter.finish_exporting()
    buf.seek(0)
    return buf


def read_records(buf):
    """Return a list of ArcWarcRecord objects from a WARC buffer."""
    return list(ArchiveIterator(buf))


# ---------------------------------------------------------------------------
# WarcExporter – valid items
# ---------------------------------------------------------------------------


class TestWarcExporterValidItems:
    def test_single_item_produces_one_record(self):
        records = read_records(export_items(make_warc_item()))
        assert len(records) == 1

    def test_multiple_items_produce_multiple_records(self):
        items = [make_warc_item(url=f"https://example.com/{i}") for i in range(3)]
        records = read_records(export_items(*items))
        assert len(records) == 3

    def test_record_type_is_response(self):
        records = read_records(export_items(make_warc_item()))
        assert records[0].rec_type == "response"

    def test_target_uri_matches_item_url(self):
        item = make_warc_item(url="https://example.com/page")
        records = read_records(export_items(item))
        assert (
            records[0].rec_headers.get_header("WARC-Target-URI")
            == "https://example.com/page"
        )

    def test_http_status_code_in_response(self):
        item = make_warc_item(status=200)
        records = read_records(export_items(item))
        assert records[0].http_headers.get_statuscode() == "200"

    def test_http_status_404(self):
        item = make_warc_item(status=404)
        records = read_records(export_items(item))
        assert records[0].http_headers.get_statuscode() == "404"

    def test_http_status_302_redirect(self):
        item = make_warc_item(status=302)
        records = read_records(export_items(item))
        assert records[0].http_headers.get_statuscode() == "302"

    def test_body_bytes_present_in_content(self):
        body = b"<html><body>unique-content-abc</body></html>"
        item = make_warc_item(body=body)
        buf = export_items(item)
        raw_warc = buf.read()
        assert b"unique-content-abc" in raw_warc

    def test_string_body_is_utf8_encoded(self):
        item = make_warc_item(body="<html>string body</html>")
        records = read_records(export_items(item))
        assert len(records) == 1

    def test_protocol_reflected_in_http_headers(self):
        item = make_warc_item(protocol="HTTP/2.0")
        records = read_records(export_items(item))
        assert records[0].http_headers.protocol == "HTTP/2.0"

    def test_default_protocol_when_not_set(self):
        item = WarcItem(
            url="https://example.com/",
            status=200,
            headers=_DEFAULT_HEADERS,
            body=_DEFAULT_BODY,
        )
        records = read_records(export_items(item))
        assert records[0].http_headers.protocol == "HTTP/1.1"

    def test_empty_headers_list(self):
        item = make_warc_item(headers=[])
        records = read_records(export_items(item))
        assert len(records) == 1

    def test_gzip_mode_produces_valid_warc(self):
        buf = BytesIO()
        exporter = WarcExporter(buf, gzip=True)
        exporter.start_exporting()
        exporter.export_item(make_warc_item())
        exporter.finish_exporting()
        buf.seek(0)
        records = read_records(buf)
        assert len(records) == 1
        assert records[0].rec_type == "response"


# ---------------------------------------------------------------------------
# GzipWarcExporter
# ---------------------------------------------------------------------------


class TestGzipWarcExporter:
    def test_is_warc_exporter_subclass(self):
        assert issubclass(GzipWarcExporter, WarcExporter)

    def test_produces_valid_warc(self):
        buf = BytesIO()
        exporter = GzipWarcExporter(buf)
        exporter.start_exporting()
        exporter.export_item(make_warc_item())
        exporter.finish_exporting()
        buf.seek(0)
        records = read_records(buf)
        assert len(records) == 1
        assert records[0].rec_type == "response"

    def test_output_is_gzip_compressed(self):
        buf = BytesIO()
        exporter = GzipWarcExporter(buf)
        exporter.start_exporting()
        exporter.export_item(make_warc_item())
        exporter.finish_exporting()
        buf.seek(0)
        # gzip streams start with the magic bytes 0x1f 0x8b.
        assert buf.read(2) == b"\x1f\x8b"

    def test_explicit_gzip_false_is_overridable(self):
        buf = BytesIO()
        exporter = GzipWarcExporter(buf, gzip=False)
        exporter.start_exporting()
        exporter.export_item(make_warc_item())
        exporter.finish_exporting()
        buf.seek(0)
        assert buf.read(2) != b"\x1f\x8b"


# ---------------------------------------------------------------------------
# WarcExporter – missing / invalid required fields
# ---------------------------------------------------------------------------


class TestWarcExporterMissingFields:
    @pytest.mark.parametrize(
        "missing_field",
        ["url", "status", "headers", "body"],
    )
    def test_missing_required_field_skips_item(self, missing_field, caplog):
        fields = {
            "url": "https://example.com/",
            "status": 200,
            "headers": _DEFAULT_HEADERS,
            "body": _DEFAULT_BODY,
        }
        del fields[missing_field]
        item = WarcItem(**fields)

        with caplog.at_level(logging.WARNING, logger="scrapy_warc.exporters"):
            records = read_records(export_items(item))

        assert len(records) == 0
        assert missing_field in caplog.text

    def test_warning_message_mentions_skipping(self, caplog):
        item = WarcItem(status=200, headers=_DEFAULT_HEADERS, body=_DEFAULT_BODY)
        with caplog.at_level(logging.WARNING, logger="scrapy_warc.exporters"):
            export_items(item)
        assert "Skipping" in caplog.text

    def test_none_body_skips_item(self, caplog):
        item = WarcItem(
            url="https://example.com/",
            status=200,
            headers=_DEFAULT_HEADERS,
            body=None,
        )
        with caplog.at_level(logging.WARNING, logger="scrapy_warc.exporters"):
            records = read_records(export_items(item))
        assert len(records) == 0

    def test_valid_item_after_invalid_item_is_exported(self):
        bad = WarcItem(status=200, headers=_DEFAULT_HEADERS, body=_DEFAULT_BODY)
        good = make_warc_item(url="https://example.com/good")
        records = read_records(export_items(bad, good))
        assert len(records) == 1
        assert (
            records[0].rec_headers.get_header("WARC-Target-URI")
            == "https://example.com/good"
        )


# ---------------------------------------------------------------------------
# WarcItemFilter
# ---------------------------------------------------------------------------


class TestWarcItemFilter:
    def setup_method(self):
        self.filter = WarcItemFilter(feed_options={})

    def test_accepts_warc_item(self):
        assert self.filter.accepts(make_warc_item()) is True

    def test_rejects_plain_dict(self):
        assert (
            self.filter.accepts({"url": "https://example.com/", "status": 200}) is False
        )

    def test_rejects_other_scrapy_item_subclass(self):
        assert self.filter.accepts(OtherItem(name="product")) is False

    def test_rejects_generic_scrapy_item(self):
        class OtherItem(scrapy.Item):
            url = scrapy.Field()

        assert self.filter.accepts(OtherItem(url="https://example.com/")) is False

    def test_rejects_none(self):
        assert self.filter.accepts(None) is False

    def test_rejects_string(self):
        assert self.filter.accepts("https://example.com/") is False

    def test_accepts_warc_item_with_only_required_fields(self):
        item = WarcItem(
            url="https://example.com/",
            status=200,
            headers=_DEFAULT_HEADERS,
            body=_DEFAULT_BODY,
        )
        assert self.filter.accepts(item) is True


# ---------------------------------------------------------------------------
# FEEDS + item_filter – integration-level behaviour
# ---------------------------------------------------------------------------


class TestFeedsItemFilterIntegration:
    """Verify that combining WarcExporter with WarcItemFilter correctly gates
    which items reach the exporter.  This is tested at the component level
    (no full Scrapy crawl needed)."""

    def _export_mixed(self, items):
        """Simulate what Scrapy's feed export pipeline does: apply the filter
        before handing the item to the exporter."""
        buf = BytesIO()
        exporter = WarcExporter(buf)
        item_filter = WarcItemFilter(feed_options={})
        exporter.start_exporting()
        for item in items:
            if item_filter.accepts(item):
                exporter.export_item(item)
        exporter.finish_exporting()
        buf.seek(0)
        return buf

    def test_only_warc_items_are_written(self):
        class OtherItem(scrapy.Item):
            url = scrapy.Field()

        mixed = [
            make_warc_item(url="https://example.com/1"),
            OtherItem(url="https://example.com/other"),
            {"url": "https://example.com/dict"},
            make_warc_item(url="https://example.com/2"),
        ]
        records = read_records(self._export_mixed(mixed))
        assert len(records) == 2
        uris = {r.rec_headers.get_header("WARC-Target-URI") for r in records}
        assert uris == {"https://example.com/1", "https://example.com/2"}

    def test_no_warc_items_produces_empty_warc(self):
        class OtherItem(scrapy.Item):
            name = scrapy.Field()

        items = [OtherItem(name="a"), OtherItem(name="b")]
        records = read_records(self._export_mixed(items))
        assert len(records) == 0

    def test_all_warc_items_pass_through(self):
        items = [make_warc_item(url=f"https://example.com/{i}") for i in range(5)]
        records = read_records(self._export_mixed(items))
        assert len(records) == 5
