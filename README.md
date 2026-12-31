# Margy

Instagram photo curator and carousel framer built with FastAPI, Google GenAI, Gemini, and SvelteKit.

## Local Development

### Backend (`services/`)

```bash
cp services/.env.example services/.env
services/venv/bin/pip install -r services/requirements.txt -r services/requirements-dev.txt
PYTHONPATH=. services/venv/bin/uvicorn services.server:app --reload --port 8000
```

### Frontend (`ui/`)

```bash
cp ui/.env.example ui/.env
npm --prefix ui install
npm --prefix ui run dev
```

## Testing

```bash
services/venv/bin/python -m pytest -k "not chat and not live"
services/venv/bin/python -m pytest
npm --prefix ui run check
npm --prefix ui run build
```
