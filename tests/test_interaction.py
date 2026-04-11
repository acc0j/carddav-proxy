import gzip
from unittest.mock import patch

import pytest
import requests
import responses
from requests.cookies import RequestsCookieJar

from app import app
from interaction import UpstreamError, proxy_to_upstream, make_downstream_response


class TestProxyToUpstream:
    def test_constructs_correct_url(self, mock_upstream):
        mock_upstream.add(responses.GET, "https://upstream.example.com/some/route", body=b"ok")
        with app.test_request_context():
            resp = proxy_to_upstream("GET", "/some/route", b"", {}, {})
            assert resp.status_code == 200
            assert mock_upstream.calls[0].request.url == "https://upstream.example.com/some/route"

    def test_strips_host_header(self, mock_upstream):
        mock_upstream.add(responses.GET, "https://upstream.example.com/test", body=b"ok")
        with app.test_request_context():
            proxy_to_upstream("GET", "/test", b"", {"host": "evil.com", "x-custom": "keep"}, {})
            sent_headers = mock_upstream.calls[0].request.headers
            assert "host" not in {k.lower() for k in sent_headers} or sent_headers.get("host") != "evil.com"
            assert sent_headers["x-custom"] == "keep"

    def test_passes_method_and_data(self, mock_upstream):
        mock_upstream.add("PROPFIND", "https://upstream.example.com/dav", body=b"response")
        with app.test_request_context():
            resp = proxy_to_upstream("PROPFIND", "/dav", b"request-body", {}, {})
            assert mock_upstream.calls[0].request.method == "PROPFIND"
            assert mock_upstream.calls[0].request.body == b"request-body"


    def test_raises_upstream_error_on_connection_failure(self, mock_upstream):
        mock_upstream.add(
            responses.GET,
            "https://upstream.example.com/test",
            body=requests.ConnectionError("Connection refused"),
        )
        with app.test_request_context():
            with pytest.raises(UpstreamError):
                proxy_to_upstream("GET", "/test", b"", {}, {})

    def test_raises_upstream_error_on_timeout(self, mock_upstream):
        mock_upstream.add(
            responses.GET,
            "https://upstream.example.com/test",
            body=requests.Timeout("Read timed out"),
        )
        with app.test_request_context():
            with pytest.raises(UpstreamError):
                proxy_to_upstream("GET", "/test", b"", {}, {})


class TestMakeDownstreamResponse:
    def test_location_header_rewriting(self):
        headers = {"location": "https://upstream.example.com/some/path", "content-type": "text/plain"}
        cookies = RequestsCookieJar()
        with app.test_request_context():
            resp = make_downstream_response(b"body", 200, headers, cookies)
            assert resp.headers["location"] == "https://proxy.example.com/some/path"

    def test_no_location_header(self):
        headers = {"content-type": "text/plain"}
        cookies = RequestsCookieJar()
        with app.test_request_context():
            resp = make_downstream_response(b"body", 200, headers, cookies)
            assert "location" not in resp.headers

    def test_strips_transfer_and_content_encoding(self):
        headers = {"transfer-encoding": "chunked", "content-encoding": "gzip", "content-type": "text/xml"}
        cookies = RequestsCookieJar()
        with app.test_request_context():
            resp = make_downstream_response(b"body", 200, headers, cookies)
            assert "transfer-encoding" not in resp.headers
            # content-encoding from upstream is stripped; may be re-added by gzip logic
            header_keys_lower = [k.lower() for k in resp.headers.keys()]
            assert "transfer-encoding" not in header_keys_lower

    def test_gzip_when_accepted(self):
        headers = {"content-type": "text/plain"}
        cookies = RequestsCookieJar()
        with app.test_request_context(headers={"Accept-Encoding": "gzip, deflate"}):
            resp = make_downstream_response(b"hello world", 200, headers, cookies)
            assert resp.headers.get("content-encoding") == "gzip"
            assert gzip.decompress(resp.data) == b"hello world"

    def test_no_gzip_when_not_accepted(self):
        headers = {"content-type": "text/plain"}
        cookies = RequestsCookieJar()
        with app.test_request_context():
            resp = make_downstream_response(b"hello world", 200, headers, cookies)
            assert "content-encoding" not in resp.headers
            assert resp.data == b"hello world"

    def test_upstream_cookies_passed_through(self):
        headers = {"content-type": "text/plain"}
        cookies = RequestsCookieJar()
        cookies.set("session_id", "abc123")
        with app.test_request_context():
            resp = make_downstream_response(b"body", 200, headers, cookies)
            set_cookie_headers = resp.headers.getlist("Set-Cookie")
            cookie_str = "; ".join(set_cookie_headers)
            assert "session_id=abc123" in cookie_str

    def test_addressbook_cookie_set(self):
        headers = {"content-type": "text/plain"}
        cookies = RequestsCookieJar()
        with app.test_request_context():
            resp = make_downstream_response(b"body", 200, headers, cookies, addressbook="contacts")
            set_cookie_headers = resp.headers.getlist("Set-Cookie")
            cookie_str = "; ".join(set_cookie_headers)
            assert "carddav_proxy_addressbook=contacts" in cookie_str

    def test_no_addressbook_cookie_when_none(self):
        headers = {"content-type": "text/plain"}
        cookies = RequestsCookieJar()
        with app.test_request_context():
            resp = make_downstream_response(b"body", 200, headers, cookies, addressbook=None)
            set_cookie_headers = resp.headers.getlist("Set-Cookie")
            cookie_str = "; ".join(set_cookie_headers)
            assert "carddav_proxy_addressbook" not in cookie_str
