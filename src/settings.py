import logging
import os

logger = logging.getLogger(__name__)

LOG_LEVEL = os.environ.get("LOG_LEVEL", "INFO").upper()
UPSTREAM_SERVER = os.environ.get("UPSTREAM_SERVER")
THIS_SERVER = os.environ.get("THIS_SERVER")
UPSTREAM_TIMEOUT = (
    int(os.environ.get("UPSTREAM_CONNECT_TIMEOUT", "5")),
    int(os.environ.get("UPSTREAM_READ_TIMEOUT", "30")),
)
# Connection-level headers must not be forwarded, content-length is recalculated.
STRIP_HEADERS_TO_UPSTREAM = (
    "host",
    "connection",
    "content-length",
    "keep-alive",
    "proxy-authorization",
    "proxy-connection",
    "te",
    "trailer",
    "transfer-encoding",
    "upgrade",
)
STRIP_HEADERS_FROM_UPSTREAM = "transfer-encoding", "content-encoding", "set-cookie"

if not UPSTREAM_SERVER:
    logger.warning("UPSTREAM_SERVER is not set")
if not THIS_SERVER:
    logger.warning("THIS_SERVER is not set")
