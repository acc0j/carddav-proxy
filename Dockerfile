FROM git.acacia0.com/acacia0/base-python:2.0-3.14 AS app
LABEL authors="jeroen@acacia0.com"

USER root

COPY container/requirements.txt /install/requirements.txt
RUN pip install -r /install/requirements.txt
COPY container/init.sh /init.sh
COPY src /app

USER unprivileged

# Only built by build.sh, to run the tests against the exact contents of the image.
FROM app AS test
USER root
COPY requirements-dev.txt /install/requirements-dev.txt
RUN pip install -r /install/requirements-dev.txt
COPY pyproject.toml /test/
COPY tests /test/tests
USER unprivileged
# No cache, because this user cannot write to /test.
RUN cd /test && PYTHONPATH=/app python -m pytest -p no:cacheprovider

# The published image, without the tests. Must stay last, since it is the default target.
FROM app
