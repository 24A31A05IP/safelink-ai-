# SafeLink AI
## Run (Linux, Python 3.10+, Docker)
    python -m venv .venv && . .venv/bin/activate
    pip install -r requirements.txt
    docker build -t safelink-sandbox sandbox
    docker network create -o com.docker.network.bridge.name=slbr safelink
    for n in 10.0.0.0/8 172.16.0.0/12 192.168.0.0/16 169.254.0.0/16 100.64.0.0/10; do sudo iptables -I DOCKER-USER -i slbr -d $n -j DROP; done
    sudo iptables -I INPUT -i slbr -j DROP
    cp .env.example .env   # API keys are optional
    python -m dotenv run -- python backend/app.py
Open http://127.0.0.1:5000. Run tests with `python -m pytest`.

## Deploy to Netlify
The repository includes `netlify.toml` and a Python Netlify function adapter.

1. Import the GitHub repository in Netlify.
2. Use the repository root as the base directory.
3. Keep the build settings from `netlify.toml` (`frontend` publish directory and `netlify/functions` functions directory).
4. Deploy the `main` branch.

The public site serves the frontend from `frontend/` and routes `/api/*`, `/shot/*`, and `/report/*` to the existing Flask backend.

Netlify serverless functions cannot run Docker containers. URL checks, QR decoding, risk assessment, history, and PDF reports remain available, but the isolated browser sandbox is unavailable on Netlify and will return a sandbox-unavailable result.

### Connect Netlify to a Render backend
1. Deploy this repository to Render with the `render.yaml` configuration.
2. Copy the Render service URL, for example `https://safelink-ai.onrender.com`.
3. In Netlify, open **Site configuration → Environment variables**.
4. Add `RENDER_BACKEND_URL` with the Render service URL and no trailing slash.
5. Trigger a Netlify redeploy.

The Netlify proxy forwards `/api/*`, `/shot/*`, `/report/*`, and `/health` to Render. The browser continues to call relative URLs, so no frontend URL changes or CORS configuration are required.

## Run on Other Platforms
- **Production WSGI:** `gunicorn --bind 0.0.0.0:$PORT wsgi:app`
- **Docker:** `docker build -t safelink-ai .` then `docker run --rm -p 5000:5000 safelink-ai`
- **Render/Railway:** use the repository root and the `Procfile` or `render.yaml` start command.
- **Local direct run:** `python wsgi.py`

Set `PORT`, `HOST`, and `SAFELINK_DATA_DIR` as environment variables when a platform requires custom values.

## Demo
- Safe: https://example.com
- Redirect: https://httpbin.org/redirect/3
- Phishing and login form: host your own harmless page with a password box on a public test domain.
- Blocked/invalid: http://127.0.0.1, "hello"
- QR: make a QR code for https://example.com with any generator.

## Limits
- The preview is a screenshot and log, not a live interactive session.
- iptables rules apply to Linux hosts and vanish on reboot. Docker Desktop needs its own egress firewall.
- Containers share the host kernel. Use a disposable VM for hostile sites.
- Heuristic scores can be wrong. VirusTotal only looks up URLs it already knows.
- Local single-user demo: no login or rate limiting. Do not expose it to the internet.
