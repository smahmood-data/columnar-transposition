# Columnar Transposition Explorer

Project brief: design an encryption and decryption algorithm using transposition ciphers based on Columnar Transposition.

An interactive, dependency-free web UI for learning the columnar transposition cipher. The lecture’s classroom flow is visible in the workbench:

1. Normalize the message (classic mode keeps A–Z and uppercases it).
2. Write it row-wise across the columns.
3. Use either the lecture’s left-to-right order or keyword ranks.
4. Read the columns to encrypt, or reverse those steps to decrypt.

The UI offers both modes: lecture order reads columns left-to-right, while keyword order uses alphabetical key ranks. The default demo reproduces the lecture’s 5-column example exactly with `ABCDE`.

## Run locally

```bash
python3 server.py
```

Then open [http://127.0.0.1:8000](http://127.0.0.1:8000).

The server uses only Python’s standard library. There is no database and no external API call; the UI and algorithm run locally.

## Project layout

- `cipher.py` — Python algorithm and transformation trace
- `server.py` — small local JSON API plus static-file server
- `web/` — browser UI and styles
- `frontend/src/main.ts` — canonical TypeScript source for the UI
- `tests/test_cipher.py` — known-example, duplicate-key, ragged-grid, and all-character tests

The app offers the classic lecture format (letters only), an explicit all-character mode, optional `X`/`Z` padding, and a visible matrix/chunk trace for every transform.

