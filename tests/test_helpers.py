from base64 import b64encode, b64decode

from app import app
from helpers import split_username, process_authorization_header
from conftest import make_basic_auth_header


class TestSplitUsername:
    def test_with_addressbook(self):
        assert split_username("alice#contacts") == ("alice", "contacts")

    def test_without_hash(self):
        assert split_username("alice") == ("alice", "")

    def test_trailing_hash(self):
        assert split_username("alice#") == ("alice", "")

    def test_empty_string(self):
        assert split_username("") == ("", "")

    def test_multiple_hashes_returns_original(self):
        # ValueError from unpacking 3+ values is caught; returns original string
        assert split_username("alice#book#extra") == ("alice#book#extra", "")


class TestProcessAuthorizationHeader:
    def test_basic_auth_with_addressbook(self):
        headers = make_basic_auth_header("alice#contacts", "password123")
        with app.test_request_context(headers=headers):
            username, addressbook, out_headers = process_authorization_header()
            assert username == "alice"
            assert addressbook == "contacts"
            # Upstream header should have addressbook stripped
            decoded = b64decode(out_headers["authorization"].split(" ", 1)[1]).decode()
            assert decoded == "alice:password123"

    def test_basic_auth_without_addressbook(self):
        headers = make_basic_auth_header("alice", "password123")
        with app.test_request_context(headers=headers):
            username, addressbook, out_headers = process_authorization_header()
            assert username == "alice"
            assert addressbook == ""

    def test_password_with_colons(self):
        headers = make_basic_auth_header("alice#book", "pass:word:123")
        with app.test_request_context(headers=headers):
            username, addressbook, out_headers = process_authorization_header()
            assert username == "alice"
            assert addressbook == "book"
            decoded = b64decode(out_headers["authorization"].split(" ", 1)[1]).decode()
            assert decoded == "alice:pass:word:123"

    def test_no_auth_header(self):
        with app.test_request_context():
            username, addressbook, out_headers = process_authorization_header()
            assert username == ""
            assert addressbook == ""

    def test_non_basic_auth(self):
        headers = {"Authorization": "Bearer sometoken"}
        with app.test_request_context(headers=headers):
            username, addressbook, out_headers = process_authorization_header()
            assert username == ""
            assert addressbook == ""
            assert out_headers["Authorization"] == "Bearer sometoken"

    def test_malformed_base64(self):
        headers = {"Authorization": "Basic !!!invalid"}
        with app.test_request_context(headers=headers):
            username, addressbook, out_headers = process_authorization_header()
            assert username == ""
            assert addressbook == ""
