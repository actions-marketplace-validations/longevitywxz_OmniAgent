ARG PYTHON_IMAGE=python:3.12-slim
FROM ${PYTHON_IMAGE} AS builder
WORKDIR /src
COPY studio/requirements.txt /tmp/studio.txt
RUN python -m pip wheel --only-binary=:all: --no-cache-dir --wheel-dir /dist -r /tmp/studio.txt
COPY . .
RUN python -m pip wheel --no-deps --no-cache-dir --wheel-dir /dist .

FROM ${PYTHON_IMAGE}
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN --mount=type=bind,from=builder,source=/dist,target=/dist \
    python -m pip install --no-cache-dir --no-index --find-links=/dist "omniagent-evidence[studio]" \
    && python -m pip check && omniagent demo
USER 65532:65532
WORKDIR /tmp
EXPOSE 8765
ENTRYPOINT ["omniagent"]
CMD ["studio", "--container", "--no-browser"]
