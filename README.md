# Columnar Transposition Explorer

Project brief: design an encryption and decryption algorithm using transposition ciphers based on Columnar Transposition.

An interactive, dependency-free web UI for learning the columnar transposition cipher. The lecture’s classroom flow is visible in the workbench:

1. Normalize the message (classic mode keeps A–Z and uppercases it).
2. Write it row-wise across the columns.
3. Use either sequential left-to-right order or keyword alphabetical ranks (ties broken left-to-right).
4. Read the columns to encrypt, or reverse those steps to decrypt.

The UI offers both modes: sequential order reads columns left-to-right, while keyword order uses alphabetical key ranks. The default demo reproduces the lecture’s 5-column example exactly with `ABCDE`.

## Run locally

```bash
python3 server.py
```

Then open [http://127.0.0.1:8000](http://127.0.0.1:8000).

The server uses only Python’s standard library. There is no database and no external API call; the UI and algorithm run locally.

## Deploy to Vercel

The project is preconfigured for Vercel with `vercel.json` and Python serverless functions in `api/`:

1. Import the GitHub repository in Vercel (or run `npx vercel` from the repo root).
2. Leave the build command empty — `vercel.json` sets `"outputDirectory": "web"` to serve the static frontend and automatically exposes `/api/health` and `/api/transform` from `api/`.

## Project layout

- `cipher.py` — Python algorithm and transformation trace
- `server.py` — local HTTP server plus shared JSON API handlers
- `api/` — Vercel Python serverless entry points (`/api/health`, `/api/transform`)
- `vercel.json` — Vercel static output (`web/`) and serverless bundling config
- `web/` — browser UI and styles (`index.html`, `app.js`, `styles.css`)
- `frontend/src/main.ts` — canonical TypeScript source for the UI
- `tests/` — Python cipher/server tests and Node frontend tests
