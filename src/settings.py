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
STRIP_HEADERS_TO_UPSTREAM = "host"
STRIP_HEADERS_FROM_UPSTREAM = "transfer-encoding", "content-encoding"

if not UPSTREAM_SERVER:
    logger.warning("UPSTREAM_SERVER is not set")
if not THIS_SERVER:
    logger.warning("THIS_SERVER is not set")
