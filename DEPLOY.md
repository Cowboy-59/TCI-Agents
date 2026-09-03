# TCI-Agents — Office Server Installation Guide

Audience: IT staff installing this on a server at the office (Pharr/Laredo).
This document is self-contained — no prior context about the app is assumed.

## 1. What you're installing

Two independent services, built from one shared Docker image, that give
read-only access to the TMW (operations) and TFW (maintenance) SQL Server
databases:

| Service       | File             | Protocol       | Port |
|---------------|------------------|----------------|------|
| `mcp-analyst` | `mcp_analyst.py` | MCP over HTTP  | 8767 |
| `api`         | `api.py`         | REST (FastAPI) | 8000 |

Both are **read-only** against the two databases — neither can run
INSERT/UPDATE/DELETE or any DDL. That's enforced in the application code
(`api.py`), not by database permissions, so the SQL login used still only
needs read access as a defense-in-depth measure — ask the app owner
(William Cowart) if you need the exact required grants.

**Note:** the raw mssql MCP (`mcp_server.py`, port 8765) used to live here
too but has moved to its own repo/install — see the `MCP` repo and its own
`DEPLOY.md`. It can be installed independently of this one.

## 2. Network requirement — read this first

Whatever server runs this **must be able to reach the SQL Server on port
1433** (currently `10.20.0.6:1433` — confirm current value in the `.env`
you're given, see §4). Before installing anything, verify from the target
server:

- Linux: `nc -zv 10.20.0.6 1433` (or `curl -v telnet://10.20.0.6:1433`)
- Windows: `Test-NetConnection -ComputerName 10.20.0.6 -Port 1433`

If that fails, stop and resolve network/firewall/VPN routing first —
nothing above the network layer will work otherwise. (We hit exactly this
during development: a Tailscale subnet router serving that address range
was offline, which broke DB access for every client on the tailnet, not
just this app.)

## 3. Choose an install path by target OS

**Linux is recommended** if you have a choice — Docker Engine on Linux is
free for any organization size. Docker Desktop (the Windows/Mac product)
requires a paid subscription for companies over a certain size/revenue —
check current Docker licensing terms before choosing that path for a
company server.

### 3a. Linux server (Ubuntu/Debian) — recommended

```bash
# Install Docker Engine + Compose plugin
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker $USER   # log out/in after this
sudo systemctl enable --now docker

# Get the code
git clone https://github.com/Cowboy-59/TCI-Agents.git
cd TCI-Agents
```

### 3b. Windows Server

```powershell
# Enable WSL2 (elevated PowerShell, then reboot)
wsl --install

# After reboot, install Docker Desktop (elevated)
winget install --id Docker.DockerDesktop -e

# Launch Docker Desktop once from the Start menu and let it finish
# starting before continuing.

# Get the code
git clone https://github.com/Cowboy-59/TCI-Agents.git
cd TCI-Agents
```

## 4. Configure database credentials

Create a file named `.env` in the repo root (same folder as
`docker-compose.yml`). This file is **not** in the git repo — you'll be
given the real values out-of-band (not over email/chat in plaintext):

```
DB_SERVER=10.20.0.6
DB_PORT=1433
DB_USER=<provided separately>
DB_PASSWORD=<provided separately>
DB_TFW=TFW_TEST2
DB_TMW=TMW_Test
```

On Linux, lock down its permissions once created:

```bash
chmod 600 .env
```

## 5. Decide network exposure — important

By default, `docker-compose.yml` publishes both ports bound to
`127.0.0.1` only — meaning **only the server itself** can reach them, not
other machines on the office network. This is the safe default because
**neither service has authentication** — anyone who can reach a published
port has full read access to TMW/TFW data.

- **If only this server needs to use them** (e.g., it also runs the
  client that calls these tools): leave the defaults as-is. Nothing
  further to do.
- **If other machines on the office network need to reach them**
  (e.g., someone's laptop running a client that talks to this server):
  in `docker-compose.yml`, change the relevant `ports:` lines from
  `127.0.0.1:PORT:PORT` to `PORT:PORT`, **and** add host firewall rules
  restricting inbound access on 8767/8000 to specific known source
  IPs. Do not open these ports to the general office network or the
  internet without that restriction.

If you're unsure which case applies, ask before changing the defaults —
widening exposure is easy to do later and hard to notice if done by
accident now.

## 6. Build and start

```bash
docker compose up -d --build
```

This builds one shared image (Python 3.12 + Microsoft ODBC Driver 18 +
`requirements.txt`) and starts both containers. All ODBC/driver
dependencies are baked into the image — no separate ODBC driver install
needed on the host.

## 7. Verify

```bash
docker compose ps
```

Both should show `Up`, not `Restarting`. If either is `Restarting`,
check its logs:

```bash
docker compose logs --tail=50 mcp-analyst
docker compose logs --tail=50 api
```

Functional check (from the server itself, or from wherever the ports are
reachable per §5):

```bash
curl http://127.0.0.1:8000/
# Expect: {"status":"ok","databases":{"tfw":"TFW_TEST2","tmw":"TMW_Test"}}

curl http://127.0.0.1:8000/tfw/tables
# Expect: a JSON list of tables. A pyodbc "Login timeout expired" error
# here means the network requirement in §2 isn't actually satisfied from
# inside the container — re-check connectivity.
```

## 8. Auto-start on boot

`docker-compose.yml` already sets `restart: unless-stopped` on both
services, so they come back automatically whenever the Docker daemon
restarts. Just make sure the Docker service itself is enabled to start on
boot:

- Linux: `sudo systemctl enable docker` (done above in §3a)
- Windows: Docker Desktop has a "Start Docker Desktop when you sign in"
  setting — enable it, and set the Windows account it runs under to
  auto-login, or run Docker Desktop as a scheduled task at boot.

## 9. Updating later

```bash
git pull
docker compose up -d --build
```

Rebuilds only what changed and recreates affected containers; unaffected
services keep running.

## 10. Support

- App/code issues (bugs, feature requests, database schema questions):
  William Cowart (wlcowart@trans-con.com).
- Infra issues (server provisioning, network/firewall, Docker host
  health): IT.
