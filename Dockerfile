FROM registry.acacia0.com/base-python:2.0-3.14
LABEL authors="jeroen@acacia0.com"

USER root

COPY container/requirements.txt /install/requirements.txt
RUN pip install -r /install/requirements.txt
COPY container/init.sh /init.sh
COPY src /app

USER unprivileged
