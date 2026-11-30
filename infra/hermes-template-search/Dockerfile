ARG HERMES_BASE_IMAGE=zhijuan-hermes:v2026.9.24
FROM ${HERMES_BASE_IMAGE}
USER root
# Exact optional MCP versions declared by the pinned Hermes source's mcp extra.
RUN pip install --no-cache-dir mcp==2.0.0 httpx2==2.7.0 starlette==1.3.1
USER solver
WORKDIR /work
