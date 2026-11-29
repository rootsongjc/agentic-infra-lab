# One image, three uses: the demo application, the OpenSandbox MCP server (upstream ships
# it as a Python package without an image), and the job sandboxes, which need Python and
# Pillow for the scripts in /opt/ail. Built by hack/local/build-image.sh and imported
# into the node's containerd; it is not published anywhere.
ARG BASE_IMAGE=docker.io/library/python:3.12-slim
FROM ${BASE_IMAGE}
ENV PYTHONUNBUFFERED=1 PIP_DISABLE_PIP_VERSION_CHECK=1 PIP_NO_CACHE_DIR=1
COPY requirements.txt /tmp/requirements.txt
# An optional package index comes in as a build secret, so it is in no layer.
RUN --mount=type=secret,id=pip_index \
    PIP_INDEX_URL="$(cat /run/secrets/pip_index 2>/dev/null || echo https://pypi.org/simple)" \
    pip install --root-user-action=ignore -r /tmp/requirements.txt
COPY sandbox/ /opt/ail/
# Short names for the two sandbox steps: the agent types them, and every token it types takes time.
RUN printf '#!/bin/sh\nexec python3 /opt/ail/normalize.py\n' > /usr/local/bin/normalize && \
    printf '#!/bin/sh\nexec python3 /opt/ail/finish.py\n' > /usr/local/bin/finish && \
    chmod 755 /usr/local/bin/normalize /usr/local/bin/finish
COPY ail_demo/ /app/ail_demo/
RUN useradd --uid 10001 --create-home ail && mkdir -p /data /work && chown ail /data /work
WORKDIR /app
USER 10001
CMD ["python", "-m", "ail_demo.main"]
