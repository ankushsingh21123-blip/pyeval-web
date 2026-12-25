# pyeval-web
Small full-stack app: static frontend, Python serverless API, Postgres.

- Stores fixed tasks and pre-written candidate answers; "Run tests" scores a stored answer against test cases (via the pyeval harness) and saves the run.
- `POST /api/lint` parses pasted code with `ast` only. Client code is never executed; runs accept only an `answer_id` of a stored fixture.
- Tests run in GitHub Actions against a real Postgres service container.
- Env: `DATABASE_URL` (set in hosting, never committed).

Built with AI assistance (Instinct) for Ankush Singh.

## Verify locally

Use a disposable local PostgreSQL database with schema creation rights and set `DATABASE_URL` for the test process only. Install `requirements.txt` and pytest, then run `python -m pytest -q`. Each database test creates and removes its own schema. The tests leave shared application tables alone.

On the [hosted dashboard](https://pyeval-web.vercel.app/), choose **correct iterative** for a 3/3 example or **off by one** to see a failed case. Static lint works independently of the database. The lint endpoint receives the snippet, so use example code without private information. Only bundled fixtures run as Python.
