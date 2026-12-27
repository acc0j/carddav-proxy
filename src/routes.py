import logging

from flask import request
from lxml import etree

from app import app
from helpers import (
    log_downstream_request,
    process_authorization_header,
)
from interaction import (
    UpstreamError,
    get_set_cookie_headers,
    make_downstream_response,
    proxy_to_upstream,
)

logger = logging.getLogger(__name__)

HTTP_METHODS = ["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "HEAD"]
WEBDAV_METHODS = [
    "PROPFIND",
    "PROPPATCH",
    "MKCOL",
    "COPY",
    "MOVE",
    "LOCK",
    "UNLOCK",
    "REPORT",
]


@app.route(
    "/remote.php/dav/addressbooks/users/<string:path_username>/",
    methods=["PROPFIND"],
)
def address_book_listing(path_username):
    logger.debug("invoking address book listing")
    log_downstream_request()

    username, addressbook, upstream_request_headers = process_authorization_header()

    if not addressbook:
        addressbook = request.cookies.get("carddav_proxy_addressbook")

    if username:
        route = f"/remote.php/dav/addressbooks/users/{username}/"
    else:
        route = f"/remote.php/dav/addressbooks/users/{path_username}/"

    upstream_response = proxy_to_upstream(
        method=request.method,
        route=route,
        content=request.data,
        headers=upstream_request_headers,
        cookies=request.cookies,
    )

    if addressbook:
        accepted_href = (route, f"{route}{addressbook}/")

        try:
            parser = etree.XMLParser(resolve_entities=False)
            xml_response = etree.fromstring(upstream_response.content, parser=parser)
            nodes_to_remove = []
            for response_node in xml_response:
                href_nodes = response_node.xpath(
                    "d:href", namespaces=xml_response.nsmap
                )
                if len(href_nodes) != 1:
                    return make_downstream_response(
                        content=upstream_response.content,
                        status_code=upstream_response.status_code,
                        headers=upstream_response.headers,
                        set_cookie_headers=get_set_cookie_headers(upstream_response),
                        addressbook=addressbook,
                    )
                href_node = href_nodes[0]
                if href_node.text not in accepted_href:
                    nodes_to_remove.append(response_node)
            for node in nodes_to_remove:
                xml_response.remove(node)

            downstream_response_content = etree.tostring(
                xml_response, encoding=str
            ).encode()
        except (etree.XMLSyntaxError, ValueError) as e:
            logger.warning(f"failed to parse XML response for filtering: {e}")
            downstream_response_content = upstream_response.content
    else:
        downstream_response_content = upstream_response.content

    return make_downstream_response(
        content=downstream_response_content,
        status_code=upstream_response.status_code,
        headers=upstream_response.headers,
        set_cookie_headers=get_set_cookie_headers(upstream_response),
        addressbook=addressbook,
    )


@app.route("/", methods=HTTP_METHODS + WEBDAV_METHODS)
@app.route("/<path:route>", methods=HTTP_METHODS + WEBDAV_METHODS)
def main(route=""):
    logger.debug("invoking main")

    log_downstream_request()

    _, _, upstream_request_headers = process_authorization_header()

    upstream_response = proxy_to_upstream(
        method=request.method,
        route=route,
        content=request.data,
        headers=upstream_request_headers,
        cookies=request.cookies,
    )

    return make_downstream_response(
        content=upstream_response.content,
        status_code=upstream_response.status_code,
        headers=upstream_response.headers,
        set_cookie_headers=get_set_cookie_headers(upstream_response),
    )


@app.errorhandler(UpstreamError)
def handle_upstream_error(error):
    logger.error(f"upstream error: {error}")
    return "Bad Gateway", 502


def setup_routes():
    pass
