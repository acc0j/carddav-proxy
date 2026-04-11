from base64 import b64decode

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


class TestMainRoute:
    def test_get_passthrough(self, client, mock_upstream):
        mock_upstream.add(
            responses.GET,
            "https://upstream.example.com/some/path",
            body=b"upstream body",
            status=200,
        )
        resp = client.get(
            "/some/path",
            headers=make_basic_auth_header("alice", "pass"),
        )
        assert resp.status_code == 200
        assert resp.data == b"upstream body"

    def test_auth_header_rewritten(self, client, mock_upstream):
        mock_upstream.add(
            responses.GET,
            "https://upstream.example.com/test",
            body=b"ok",
            status=200,
        )
        resp = client.get(
            "/test",
            headers=make_basic_auth_header("alice#book", "pass"),
        )
        # Verify the upstream request had the addressbook stripped
        sent_auth = mock_upstream.calls[0].request.headers["Authorization"]
        decoded = b64decode(sent_auth.split(" ", 1)[1]).decode()
        assert decoded == "alice:pass"

    def test_upstream_error_passthrough(self, client, mock_upstream):
        mock_upstream.add(
            responses.GET,
            "https://upstream.example.com/failing",
            body=b"Internal Server Error",
            status=500,
        )
        resp = client.get(
            "/failing",
            headers=make_basic_auth_header("alice", "pass"),
        )
        assert resp.status_code == 500

    def test_webdav_method_passthrough(self, client, mock_upstream):
        mock_upstream.add(
            "REPORT",
            "https://upstream.example.com/dav/report",
            body=b"<report/>",
            status=207,
        )
        resp = client.open(
            "/dav/report",
            method="REPORT",
            headers=make_basic_auth_header("alice", "pass"),
        )
        assert resp.status_code == 207
