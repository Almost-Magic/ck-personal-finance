# CK Personal Finance

Version 1.5.0

This repository holds the CK Personal Finance application that matches the Windows download. It runs locally, keeps personal finance data on the computer, and does not connect bank accounts or outside services.

## Run locally

Use Python 3.12 or newer.

```bash
python -m venv .venv
.venv/bin/python -m pip install -e ".[dev]"
CKPF_DATA_DIR=./data PORT=5002 .venv/bin/python -m uvicorn server:app --host 127.0.0.1 --port 5002
```

Open `http://127.0.0.1:5002`. From home (this computer or the home network) the app does not ask for sign-in. If the app is reached from outside the home network, set `CKPF_SIGNIN_USERNAME` and `CKPF_SIGNIN_PASSWORD` and sign in.

The Ask feature can use a local Ollama model when one is installed. If Ollama is not installed, Ask still answers from the local records.

## Test

```bash
.venv/bin/python -m pytest tests -q
```

## Privacy

Personal finance data stays in the local data folder. There is no bank connection, no cloud sync, and no email or message sending.
