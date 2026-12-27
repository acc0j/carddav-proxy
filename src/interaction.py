import gzip
import logging
from urllib.parse import quote, unquote, urlsplit

import requests
from flask import abort, request, make_response

from settings import (
    UPSTREAM_SERVER,
    THIS_SERVER,
    UPSTREAM_TIMEOUT,
    STRIP_HEADERS_FROM_UPSTREAM,
    STRIP_HEADERS_TO_UPSTREAM,
)

logger = logging.getLogger(__name__)


class UpstreamError(Exception):
    pass


def is_carddav_path(path):
    """Expects a decoded path."""
    if {".", ".."} & set(path.replace("\\", "/").split("/")):
        return False
    path = path.rstrip("/") + "/"
    return path in ("/.well-known/carddav/", "/remote.php/dav/") or path.startswith(
        ("/remote.php/dav/addressbooks/", "/remote.php/dav/principals/")
    )


def proxy_to_upstream(method, route, content, headers, cookies):
    logger.debug(f"upstream request method: {method}")
    logger.debug(f"upstream request route: {route}")
    logger.debug(f"upstream request content: {content}")
    logger.debug(f"upstream request headers: {headers}")
    logger.debug(f"upstream request cookies: {cookies}")

    if UPSTREAM_SERVER is None:
        logger.error("UPSTREAM_SERVER is not set")
        raise Exception("UPSTREAM_SERVER is not set")

    path = f"/{route.lstrip('/')}"
    destination = request.headers.get("destination")  # target of COPY and MOVE
    if not is_carddav_path(path) or (
        destination and not is_carddav_path(unquote(urlsplit(destination).path))
    ):
        abort(404)

    headers = {
        k: v for k, v in headers.items() if k.lower() not in STRIP_HEADERS_TO_UPSTREAM
    }

    try:
        upstream_response = requests.request(
            method=method,
            # quote, so that upstream decodes exactly the path that was checked
            url=UPSTREAM_SERVER.rstrip("/") + quote(path, safe="/!$&'()*+,;=:@"),
            data=content,
            headers=headers,
            cookies=cookies,
            allow_redirects=False,
            timeout=UPSTREAM_TIMEOUT,
        )
    except requests.RequestException as e:
        logger.error(f"upstream request failed: {e}")
        raise UpstreamError(str(e)) from e

    logger.debug(f"upstream response status code: {upstream_response.status_code}")
    logger.debug(f"upstream response content: {upstream_response.content}")
    logger.debug(f"upstream response headers: {upstream_response.headers}")
    logger.debug(f"upstream response cookies: {upstream_response.cookies}")

    return upstream_response


def get_set_cookie_headers(upstream_response):
    # upstream_response.headers joins multiple Set-Cookie headers into an invalid one
    return upstream_response.raw.headers.getlist("set-cookie")


def make_downstream_response(
    content, status_code, headers, set_cookie_headers, addressbook=None
):
    logger.debug(f"downstream response status code: {status_code}")
    logger.debug(f"downstream response content: {content}")
    logger.debug(f"downstream response headers: {headers}")
    logger.debug(f"downstream response cookies: {set_cookie_headers}")
    logger.debug(f"downstream response set addressbook cookie: {addressbook}")

    try:
        if UPSTREAM_SERVER and THIS_SERVER:
            headers["location"] = headers["location"].replace(
                UPSTREAM_SERVER, THIS_SERVER
            )
    except KeyError:
        pass

    headers = [
        (k, v)
        for k, v in headers.items()
        if k.lower() not in STRIP_HEADERS_FROM_UPSTREAM
    ]

    if "gzip" in request.headers.get("accept-encoding", ""):
        headers += [("content-encoding", "gzip")]
        content = gzip.compress(content)

    response = make_response(
        (
            content,
            status_code,
            headers,
        )
    )

    for set_cookie_header in set_cookie_headers:
        response.headers.add("set-cookie", set_cookie_header)

    if addressbook:
        response.set_cookie(
            "carddav_proxy_addressbook",
            addressbook,
            secure=(THIS_SERVER or "").startswith("https://"),
            httponly=True,
            samesite="Lax",
        )

    return response
