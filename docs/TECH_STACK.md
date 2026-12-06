# Tech stack

The main technology choices for this repo: one line per choice, saying what it is and why
it was chosen, for example the language and framework of the frontend and of the backend,
the database, and where the app is hosted. The dependency files list every package, so
this file lists only the choices a change should not go against. The test, lint and format
tools are in `docs/agents/CHECKS.md`.

Update it in the same change that adds or replaces a choice.

## Choices

- Python 3.12. `tomllib` and the typing the code uses are in the standard library.
- Postgres with the pgvector extension for all storage: the texts, the metadata, the
  vectors and the word counts. One database holds everything a search reads, and it
  serves more than one process.
- No vector index. pgvector compares every vector, so the order is exact.
- BM25 written in the repo, over word counts held in Postgres tables. No BM25
  extension: the ones looked at either correct their counts for deleted rows only at a
  later clean-up, or carry a license that restricts a template.
- `psycopg` 3 with a connection pool, and the `pgvector` package for the vector type.
  The queries are written as SQL in the store. No ORM.
- FastAPI with Uvicorn for the HTTP layer. Request validation takes little code, and
  the app can be tested in process. Handlers are ordinary functions, since the work is
  a database call and a model run.
- `fastembed` with `BAAI/bge-small-en-v1.5` for the embeddings. It runs the model
  locally through the ONNX runtime, so the install has no PyTorch and no key.
- GLiNER small (`urchade/gliner_small-v2.1`) for the name tagger, as the optional extra
  `ner`. The `gliner` package requires PyTorch, so it stays out of the default install,
  and with it out of CI.
- `pint` for the conversions of the number guard, with the unit words listed in the
  settings file. The settings decide which words count as units, because the library
  by itself reads words such as "pcs" and "gray" as units.
- `httpx2` for the HTTP calls of the example: the download and the load command. It is
  the client that Starlette's test client is built on, so the load is tested in
  process.
- TOML for the settings. The database's address is read from the environment.
- `pydantic` to check the settings file and the bodies of the HTTP requests. FastAPI
  brings it, and one strict model per table or body refuses an unknown key and a
  value of another kind with little code.
- Docker Compose with the image `pgvector/pgvector:0.8.7-pg18` for the Postgres that
  the tests and the example use. `npm run check` starts it, on a person's machine and
  in CI.
- `uv` to run the app and the tests. It is the Python tool in `docs/agents/CHECKS.md`.
- pytest, `ruff` and `ty` for the checks, as `docs/agents/CHECKS.md` gives for a Python
  backend. This repo has no frontend, so it sets up only that half.
- `npm run check` to run the checks, with `lefthook` for the pre-commit hook, as
  `docs/agents/CHECKS.md` names them. Node.js is needed for the checks only.
