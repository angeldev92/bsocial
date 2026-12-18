# Contributing

Thanks for taking a look at Bsocial. The project is built in phases; please open an issue before starting significant work so it can be scoped against the roadmap.

## Getting set up

```bash
git clone https://github.com/burnmywallet/bsocial.git
cd bsocial
cp .env.example .env        # set SECRET_KEY
cd backend && python3.12 -m venv .venv && source .venv/bin/activate && pip install -e ".[dev]"
cd ../frontend && npm install
```

Run the API with `uvicorn app.main:app --reload` from `backend/`, the client with `npm run dev` from `frontend/`. `docker compose up --build` runs the whole stack.

## Before opening a pull request

1. `cd backend && pytest -q` — all tests must pass against PostgreSQL.
2. `cd frontend && npm run typecheck && npm test && npm run build`.
3. Add tests for new behaviour, including the failure path and the permission boundary.
4. Update the docs that the change invalidates (`docs/API.md`, `docs/DATABASE.md`, `docs/DECISIONS.md`).
5. Write the PR description with: what changed, how you verified it (commands and real output), and what remains.

## Style

- Follow `docs/CODING_STANDARDS.md`.
- Commits in the imperative mood, one logical change per commit.
- Never commit secrets, `.env` files, tokens or uploaded media.

## Reporting bugs

Include steps to reproduce, expected vs actual behaviour, and the `x-request-id` header from the failing response — it correlates with the server log line.
