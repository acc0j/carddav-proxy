import re
from base64 import b64decode

import pytest
import requests
import responses

from conftest import make_basic_auth_header


PROPFIND_RESPONSE_XML = """\
<?xml version="1.0" encoding="UTF-8"?>
<d:multistatus xmlns:d="DAV:" xmlns:s="http://sabredav.org/ns"
               xmlns:card="urn:ietf:params:xml:ns:carddav">
  <d:response>
    <d:href>/remote.php/dav/addressbooks/users/alice/</d:href>
    <d:propstat>
      <d:prop>
        <d:resourcetype><d:collection/></d:resourcetype>
      </d:prop>
      <d:status>HTTP/1.1 200 OK</d:status>
    </d:propstat>
  </d:response>
  <d:response>
    <d:href>/remote.php/dav/addressbooks/users/alice/contacts/</d:href>
    <d:propstat>
      <d:prop>
        <d:resourcetype><d:collection/><card:addressbook/></d:resourcetype>
        <d:displayname>Contacts</d:displayname>
      </d:prop>
      <d:status>HTTP/1.1 200 OK</d:status>
    </d:propstat>
  </d:response>
  <d:response>
    <d:href>/remote.php/dav/addressbooks/users/alice/work/</d:href>
    <d:propstat>
      <d:prop>
        <d:resourcetype><d:collection/><card:addressbook/></d:resourcetype>
        <d:displayname>Work</d:displayname>
      </d:prop>
      <d:status>HTTP/1.1 200 OK</d:status>
    </d:propstat>
  </d:response>
</d:multistatus>"""


class TestAddressBookListing:
    def test_filters_to_selected_addressbook(self, client, mock_upstream):
        mock_upstream.add(
            "PROPFIND",
            "https://upstream.example.com/remote.php/dav/addressbooks/users/alice/",
            body=PROPFIND_RESPONSE_XML.encode(),
            status=207,
            content_type="application/xml",
        )
        resp = client.open(
            "/remote.php/dav/addressbooks/users/alice/",
            method="PROPFIND",
            headers=make_basic_auth_header("alice#contacts", "pass"),
        )
        assert resp.status_code == 207
        body = resp.data.decode()
        assert "/alice/contacts/" in body
        assert "/alice/work/" not in body
        # Base path should still be present
        assert 'href>/remote.php/dav/addressbooks/users/alice/<' in body or \
               body.count("<d:response>") == 2  # base + contacts

    def test_falls_back_to_cookie(self, client, mock_upstream):
        mock_upstream.add(
            "PROPFIND",
            "https://upstream.example.com/remote.php/dav/addressbooks/users/alice/",
            body=PROPFIND_RESPONSE_XML.encode(),
            status=207,
            content_type="application/xml",
        )
        client.set_cookie("carddav_proxy_addressbook", "contacts", domain="localhost")
        resp = client.open(
            "/remote.php/dav/addressbooks/users/alice/",
            method="PROPFIND",
            headers=make_basic_auth_header("alice", "pass"),
        )
        assert resp.status_code == 207
        body = resp.data.decode()
        assert "/alice/contacts/" in body
        assert "/alice/work/" not in body

    def test_no_addressbook_passes_through(self, client, mock_upstream):
        mock_upstream.add(
            "PROPFIND",
            "https://upstream.example.com/remote.php/dav/addressbooks/users/alice/",
            body=PROPFIND_RESPONSE_XML.encode(),
            status=207,
            content_type="application/xml",
        )
        resp = client.open(
            "/remote.php/dav/addressbooks/users/alice/",
            method="PROPFIND",
            headers=make_basic_auth_header("alice", "pass"),
        )
        assert resp.status_code == 207
        body = resp.data.decode()
        # All address books should be present
        assert "/alice/contacts/" in body
        assert "/alice/work/" in body

    def test_sets_addressbook_cookie(self, client, mock_upstream):
        mock_upstream.add(
            "PROPFIND",
            "https://upstream.example.com/remote.php/dav/addressbooks/users/alice/",
            body=PROPFIND_RESPONSE_XML.encode(),
            status=207,
            content_type="application/xml",
        )
        resp = client.open(
            "/remote.php/dav/addressbooks/users/alice/",
            method="PROPFIND",
            headers=make_basic_auth_header("alice#contacts", "pass"),
        )
        set_cookie_headers = resp.headers.getlist("Set-Cookie")
        cookie_str = "; ".join(set_cookie_headers)
        assert "carddav_proxy_addressbook=contacts" in cookie_str

    def test_uses_auth_username_for_upstream_url(self, client, mock_upstream):
        mock_upstream.add(
            "PROPFIND",
            "https://upstream.example.com/remote.php/dav/addressbooks/users/alice/",
            body=PROPFIND_RESPONSE_XML.encode(),
            status=207,
            content_type="application/xml",
        )
        # Path says "wronguser" but auth says "alice"
        resp = client.open(
            "/remote.php/dav/addressbooks/users/wronguser/",
            method="PROPFIND",
            headers=make_basic_auth_header("alice#contacts", "pass"),
        )
        assert resp.status_code == 207
        # Upstream should have been called with alice's path, not wronguser's
        assert mock_upstream.calls[0].request.url == \
            "https://upstream.example.com/remote.php/dav/addressbooks/users/alice/"

    def test_malformed_xml_falls_back_to_raw_response(self, client, mock_upstream):
        mock_upstream.add(
            "PROPFIND",
            "https://upstream.example.com/remote.php/dav/addressbooks/users/alice/",
            body=b"<not valid xml",
            status=207,
            content_type="application/xml",
        )
        resp = client.open(
            "/remote.php/dav/addressbooks/users/alice/",
            method="PROPFIND",
            headers=make_basic_auth_header("alice#contacts", "pass"),
        )
        assert resp.status_code == 207
        assert resp.data == b"<not valid xml"

    def test_non_xml_response_falls_back_to_raw(self, client, mock_upstream):
        mock_upstream.add(
            "PROPFIND",
            "https://upstream.example.com/remote.php/dav/addressbooks/users/alice/",
            body=b"<html>Unauthorized</html>",
            status=401,
            content_type="text/html",
        )
        resp = client.open(
            "/remote.php/dav/addressbooks/users/alice/",
            method="PROPFIND",
            headers=make_basic_auth_header("alice#contacts", "pass"),
        )
        assert resp.status_code == 401
        assert b"Unauthorized" in resp.data

    def test_empty_response_falls_back_to_raw(self, client, mock_upstream):
        mock_upstream.add(
            "PROPFIND",
            "https://upstream.example.com/remote.php/dav/addressbooks/users/alice/",
            body=b"",
            status=207,
            content_type="application/xml",
        )
        resp = client.open(
            "/remote.php/dav/addressbooks/users/alice/",
            method="PROPFIND",
            headers=make_basic_auth_header("alice#contacts", "pass"),
        )
        assert resp.status_code == 207

    def test_upstream_connection_failure_returns_502(self, client, mock_upstream):
        mock_upstream.add(
            "PROPFIND",
            "https://upstream.example.com/remote.php/dav/addressbooks/users/alice/",
            body=requests.ConnectionError("Connection refused"),
        )
        resp = client.open(
            "/remote.php/dav/addressbooks/users/alice/",
            method="PROPFIND",
            headers=make_basic_auth_header("alice#contacts", "pass"),
        )
        assert resp.status_code == 502


class TestMainRoute:
    def test_get_passthrough(self, client, mock_upstream):
        mock_upstream.add(
            responses.GET,
            "https://upstream.example.com/remote.php/dav/addressbooks/some/path",
            body=b"upstream body",
            status=200,
        )
        resp = client.get(
            "/remote.php/dav/addressbooks/some/path",
            headers=make_basic_auth_header("alice", "pass"),
        )
        assert resp.status_code == 200
        assert resp.data == b"upstream body"

    def test_auth_header_rewritten(self, client, mock_upstream):
        mock_upstream.add(
            responses.GET,
            "https://upstream.example.com/remote.php/dav/addressbooks/test",
            body=b"ok",
            status=200,
        )
        resp = client.get(
            "/remote.php/dav/addressbooks/test",
            headers=make_basic_auth_header("alice#book", "pass"),
        )
        # Verify the upstream request had the addressbook stripped
        sent_auth = mock_upstream.calls[0].request.headers["Authorization"]
        decoded = b64decode(sent_auth.split(" ", 1)[1]).decode()
        assert decoded == "alice:pass"

    def test_upstream_error_passthrough(self, client, mock_upstream):
        mock_upstream.add(
            responses.GET,
            "https://upstream.example.com/remote.php/dav/addressbooks/failing",
            body=b"Internal Server Error",
            status=500,
        )
        resp = client.get(
            "/remote.php/dav/addressbooks/failing",
            headers=make_basic_auth_header("alice", "pass"),
        )
        assert resp.status_code == 500

    def test_upstream_connection_failure_returns_502(self, client, mock_upstream):
        mock_upstream.add(
            responses.GET,
            "https://upstream.example.com/remote.php/dav/addressbooks/test",
            body=requests.ConnectionError("Connection refused"),
        )
        resp = client.get(
            "/remote.php/dav/addressbooks/test",
            headers=make_basic_auth_header("alice", "pass"),
        )
        assert resp.status_code == 502

    def test_webdav_method_passthrough(self, client, mock_upstream):
        mock_upstream.add(
            "REPORT",
            "https://upstream.example.com/remote.php/dav/addressbooks/dav/report",
            body=b"<report/>",
            status=207,
        )
        resp = client.open(
            "/remote.php/dav/addressbooks/dav/report",
            method="REPORT",
            headers=make_basic_auth_header("alice", "pass"),
        )
        assert resp.status_code == 207

    @pytest.mark.parametrize(
        "path",
        [
            "/",
            "/login",
            "/http://evil.example/x",
            "/https:%2F%2Fevil.example/x",
            "/remote.php/dav/files/alice/",
            "/remote.php/dav/addressbooksX/",
            "/remote.php/dav/addressbooks/../files/alice/",
            "/remote.php/dav/addressbooks/%2e%2e/files/alice/",
            "/remote.php/dav/addressbooks/..%2Ffiles/alice/",
            "/remote.php/dav/addressbooks/..%5Cfiles/alice/",
        ],
    )
    def test_non_carddav_path_is_not_forwarded(self, client, mock_upstream, path):
        resp = client.get(path, headers=make_basic_auth_header("alice", "pass"))
        assert resp.status_code == 404
        assert len(mock_upstream.calls) == 0

    def test_username_cannot_escape_carddav_paths(self, client, mock_upstream):
        resp = client.open(
            "/remote.php/dav/addressbooks/users/alice/",
            method="PROPFIND",
            headers=make_basic_auth_header("../../files/alice", "pass"),
        )
        assert resp.status_code == 404
        assert len(mock_upstream.calls) == 0

    def test_destination_cannot_escape_carddav_paths(self, client, mock_upstream):
        resp = client.open(
            "/remote.php/dav/addressbooks/users/alice/work/a.vcf",
            method="COPY",
            headers={"Destination": "https://proxy.example.com/remote.php/dav/files/a"},
        )
        assert resp.status_code == 404
        assert len(mock_upstream.calls) == 0

    @pytest.mark.parametrize(
        "path",
        [
            "/.well-known/carddav",
            "/remote.php/dav/",
            "/remote.php/dav/principals/users/alice/",
            "/remote.php/dav/addressbooks/users/alice/work/a%3Fb%20%252e%252e.vcf",
        ],
    )
    def test_carddav_path_is_forwarded_unchanged(self, client, mock_upstream, path):
        mock_upstream.add(responses.GET, re.compile(r".*"), body=b"ok")
        client.get(path)
        assert (
            mock_upstream.calls[0].request.url == f"https://upstream.example.com{path}"
        )

    def test_chunked_request_is_sent_with_content_length_only(
        self, client, mock_upstream
    ):
        path = "/remote.php/dav/addressbooks/users/alice/work/a.vcf"
        mock_upstream.add(responses.PUT, f"https://upstream.example.com{path}")
        client.put(
            path,
            data=b"hello",
            content_type="text/vcard",
            headers={"Transfer-Encoding": "chunked", "Connection": "keep-alive, TE"},
            environ_overrides={"wsgi.input_terminated": True},  # as gunicorn does
        )
        sent = mock_upstream.calls[0].request.headers
        assert "Transfer-Encoding" not in sent
        assert sent.get("Connection") != "keep-alive, TE"
        assert sent["Content-Length"] == "5"
