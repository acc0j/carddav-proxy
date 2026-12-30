# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

CardDAV-Proxy is a reverse proxy that sits between macOS Contacts and a Nextcloud CardDAV server. It works around macOS's limitation of only syncing the first address book by filtering the PROPFIND response to return one address book at a time. Users specify which address book to sync via a `username#addressbook` convention in their account credentials.

## Architecture

Flask app served by gunicorn (4 workers, port 8000). Request flow:

1. **`app.py`** — Flask app factory with logging configuration
2. **`routes.py`** — Two route handlers: `address_book_listing` (PROPFIND on `/remote.php/dav/addressbooks/users/<username>/`) which filters XML responses to a single address book, and `main` (catch-all for all HTTP/WebDAV methods; non-CardDAV paths get a 404)
3. **`helpers.py`** — Extracts and rewrites Basic Auth credentials, splitting the `username#addressbook` format
4. **`interaction.py`** — Proxies requests upstream via `requests` library and constructs downstream Flask responses, handling the CardDAV path allowlist (`is_carddav_path`, checked for every upstream request), header stripping, gzip compression, location rewriting, and unmodified `Set-Cookie` passthrough
5. **`settings.py`** — Environment variable configuration

The address book filtering works by parsing the XML PROPFIND response with lxml, removing `<d:response>` nodes whose `<d:href>` doesn't match the selected address book. The addressbook name is extracted from the Basic Auth username or from a `carddav_proxy_addressbook` cookie.

## Build & Run

```bash
# Run the tests, then build and push Docker image (amd64 + arm64)
./build.sh

# Run locally (requires env vars)
UPSTREAM_SERVER=https://nextcloud.example.com THIS_SERVER=https://proxy.example.com \
  gunicorn --workers=4 --bind=0.0.0.0:8000 main:app
# Run from src/ directory, or set PYTHONPATH=src
```

## Environment Variables

- `UPSTREAM_SERVER` — Nextcloud server URL (required)
- `THIS_SERVER` — This proxy's public URL (used for Location header rewriting)
- `LOG_LEVEL` — Python log level, default `INFO` (DEBUG logs credentials)
- `UPSTREAM_CONNECT_TIMEOUT` — Timeout in seconds for connecting to upstream, default `5`
- `UPSTREAM_READ_TIMEOUT` — Timeout in seconds for reading upstream response, default `30`

## Dependencies

Flask, requests, lxml, gunicorn. Pinned in `container/requirements.txt`.
