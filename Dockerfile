FROM python:3.12-slim-bookworm

# --- ODBC Driver 18 for SQL Server (required by pyodbc / db.py) ---
RUN apt-get update && apt-get install -y --no-install-recommends \
        curl \
        gnupg \
        unixodbc \
    && curl -sSL -O https://packages.microsoft.com/config/debian/12/packages-microsoft-prod.deb \
    && dpkg -i packages-microsoft-prod.deb \
    && rm packages-microsoft-prod.deb \
    && apt-get update \
    && ACCEPT_EULA=Y apt-get install -y --no-install-recommends msodbcsql18 \
    && apt-get purge -y curl gnupg \
    && apt-get autoremove -y \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY mcp_server.py mcp_analyst.py api.py db.py ./
COPY analysts/ ./analysts/

# Container processes must listen on all interfaces; only the host-side
# port publish (see docker-compose.yml / DEPLOY.md) controls external
# exposure. Each service below binds a different port.
ENV MCP_HOST=0.0.0.0 \
    MCP_PORT=8765 \
    PYTHONUNBUFFERED=1

EXPOSE 8765 8767 8000

# Overridden per-service in docker-compose.yml
CMD ["python", "mcp_server.py"]
