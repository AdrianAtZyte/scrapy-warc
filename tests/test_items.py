"""Tests for WarcItem schema."""

import pytest
import scrapy

from scrapy_feedexporter_warc.items import WarcItem


class TestWarcItemSchema:
    def test_has_url_field(self):
        item = WarcItem(url="https://example.com/")
        assert item["url"] == "https://example.com/"

    def test_has_status_field(self):
        item = WarcItem(status=200)
        assert item["status"] == 200

    def test_has_headers_field(self):
        headers = [(b"Content-Type", b"text/html")]
        item = WarcItem(headers=headers)
        assert item["headers"] == headers

    def test_has_body_field(self):
        item = WarcItem(body=b"<html/>")
        assert item["body"] == b"<html/>"

    def test_has_protocol_field(self):
        item = WarcItem(protocol="HTTP/1.1")
        assert item["protocol"] == "HTTP/1.1"

    def test_all_fields_together(self):
        item = WarcItem(
            url="https://example.com/",
            status=200,
            headers=[(b"Content-Type", b"text/html")],
            body=b"<html/>",
            protocol="HTTP/1.1",
        )
        assert item["url"] == "https://example.com/"
        assert item["status"] == 200
        assert item["protocol"] == "HTTP/1.1"

    def test_unset_field_raises_key_error(self):
        item = WarcItem(url="https://example.com/")
        with pytest.raises(KeyError):
            _ = item["status"]

    def test_get_returns_none_for_unset_field(self):
        item = WarcItem(url="https://example.com/")
        assert item.get("status") is None
        assert item.get("protocol") is None

    def test_get_returns_default_for_unset_field(self):
        item = WarcItem(url="https://example.com/")
        assert item.get("protocol", "HTTP/1.1") == "HTTP/1.1"

    def test_unknown_field_raises_key_error(self):
        with pytest.raises(KeyError):
            WarcItem(nonexistent_field="value")

    def test_item_is_scrapy_item(self):
        assert issubclass(WarcItem, scrapy.Item)

    def test_field_names(self):
        expected_fields = {"url", "status", "headers", "body", "protocol"}
        assert set(WarcItem.fields.keys()) == expected_fields

    def test_no_extra_fields(self):
        """WarcItem must not silently grow extra fields beyond the defined schema."""
        assert len(WarcItem.fields) == 5

    def test_item_equality(self):
        a = WarcItem(
            url="https://example.com/",
            status=200,
            headers=[],
            body=b"",
            protocol="HTTP/1.1",
        )
        b = WarcItem(
            url="https://example.com/",
            status=200,
            headers=[],
            body=b"",
            protocol="HTTP/1.1",
        )
        assert a == b

    def test_item_dict_conversion(self):
        item = WarcItem(url="https://example.com/", status=404)
        d = dict(item)
        assert d == {"url": "https://example.com/", "status": 404}
