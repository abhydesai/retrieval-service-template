# Retrieval service template

A small retrieval service to start from. It stores documents in Postgres and finds the
ones that fit a query in three ways: vector search, search by words with BM25, and a
hybrid of the two. A search can be limited by a filter on the documents' metadata.

Two guards remove a result that does not hold a number or a name the query asks for, or
rank it after the results that do. An
embedding model places "15 inch" and "16 inch" close together, so a search for a 15
inch monitor would otherwise return 16 inch ones. Both guards are off unless the
settings or a request turn one on.

It is a template, not a finished product. It builds the least that makes the service
work, puts each part that differs between uses behind a swap point, and lists what it
leaves out and where each would attach.

The code is general: it knows documents, text and metadata, and nothing about any one
kind of document. The example is [WANDS](https://github.com/wayfair/WANDS), a public
data set of furniture search queries, and an evaluation compares the three ways of
searching on it.

## What it does

- **Collections of documents in Postgres.** Collections are created, listed and deleted.
  A batch of documents is stored all or none. Documents are deleted by their ids or by
  a metadata filter.
- **Three ways to search.** Vector search with an embedding model run locally, search by
  words with BM25, and a hybrid that joins the two rankings.
- **Metadata filters**, applied before the cut to the first k results.
- **Number and name guards**, off by default. With a guard on, a result that lacks a
  number or a name the query asks for is removed or ranked lower.
- **A library with an HTTP server over it.** The library can be used without the server.
- **An evaluation** that compares the three ways of searching against graded labels, run
  on the WANDS furniture search data set.

It compares a query with every stored vector, with no approximate index, and it has no
reranker and does not split long documents. The full list of what is left out is in the
["Not built" table of `docs/SPEC.md`](docs/SPEC.md#not-built-and-where-each-attaches).

## How it works

A write embeds each document's text, counts its words, and stores both with the text
and the metadata in one transaction. A search reads the numbers and names in the query,
runs the way of searching the request names, removes or ranks lower the results the guards refuse, and
returns the first k.

![The path of a write and of a search through the service](docs/images/architecture.svg)

Each step is described in `docs/SPEC.md`, and the tables, the endpoints and the rules
in `docs/spec/retrieval-service.md`.

## Run it

It needs Python 3.12 or later, [uv](https://docs.astral.sh/uv/) and Docker. No key is
needed: the embedding model runs on the machine.

1. Start Postgres with pgvector, from the repo's folder:

   ```sh
   docker compose up --detach --wait
   ```

2. Set the two environment variables the service reads, and start the server. The first
   start downloads the embedding model's file.

   ```sh
   export RETRIEVAL_DATABASE_URL="postgresql://retrieval:retrieval@127.0.0.1:54320/retrieval"
   export RETRIEVAL_CONFIG=retrieval.example.toml
   uv run uvicorn --factory retrieval_service.start_server:create_server_app
   ```

3. In a second terminal, load the mini set of the example into the collection `wands`.
   It takes about a minute, most of it the embedding.

   ```sh
   uv run python -m wands_example.load
   ```

   ```text
   1,000 of 1,093 documents sent
   1,093 of 1,093 documents sent
   ```

4. Search it. `mode` is `vector`, `bm25` or `hybrid`.

   ```sh
   curl -s http://127.0.0.1:8000/collections/wands/search \
     -H 'Content-Type: application/json' \
     -d '{"query": "smart coffee table", "mode": "hybrid", "k": 3}'
   ```

   The reply holds three results, each with its id, score and text. The first is the
   product "smart coffee table with storage".

`docker compose down --volumes` stops Postgres and removes its data.

## Search your own documents

A document is an id, a text and metadata. Documents are kept in named collections.

```sh
curl -s http://127.0.0.1:8000/collections \
  -H 'Content-Type: application/json' -d '{"name": "monitors"}'

curl -s http://127.0.0.1:8000/collections/monitors/documents \
  -H 'Content-Type: application/json' -d '{"documents": [
    {"id": "a", "text": "15 inch monitor with a matte screen", "metadata": {"colour": "black"}},
    {"id": "b", "text": "16 inch monitor with a matte screen", "metadata": {"colour": "black"}},
    {"id": "c", "text": "38.1 cm monitor", "metadata": {"colour": "white"}}]}'

curl -s http://127.0.0.1:8000/collections/monitors/search \
  -H 'Content-Type: application/json' \
  -d '{"query": "15 inch monitor", "mode": "vector", "number_guard": "remove"}'
```

The request turns the number guard on. The search returns the 15 inch monitor and the
38.1 cm one, which is 15 inches. The number guard removed the 16 inch monitor, and the
reply says so:

```json
{
  "results": [
    {"id": "a", "score": 0.9147220526552816, "text": "15 inch monitor with a matte screen"},
    {"id": "c", "score": 0.8158645763276142, "text": "38.1 cm monitor"}
  ],
  "guards": {
    "numbers": ["quantity 15"],
    "names": [],
    "removed_by_number_guard": 1,
    "ranked_lower_by_number_guard": 0,
    "removed_by_name_guard": 0,
    "ranked_lower_by_name_guard": 0
  }
}
```

A request can set each guard itself, with `"number_guard"` and `"name_guard"`, to
`"remove"`, `"rank_first"` or `"off"`. Without `"number_guard"` the same search
returns all three monitors, the 16 inch one second. A request can also limit the
search by metadata, with `"filter": {"colour": "white"}`, and ask for the metadata of
each result with `"include_metadata": true`.

The settings file, `retrieval.example.toml`, holds the guards' defaults and the unit
words the number guard reads. `docs/spec/retrieval-service.md` lists every endpoint,
limit, error and setting.

The name guard needs the name tagger, which is an optional extra because it brings
PyTorch. `uv sync --extra ner` installs it, and the next start of the server downloads
its model. The names in a query are tagged when the name guard is on for the search.
Without the tagger the service runs and the name guard does nothing.

The service is a library with the HTTP layer over it. `wands_example/evaluate.py`
shows the library used with no server.

## Run the evaluation

The evaluation loads a data set into a collection of its own, runs every query in the
three ways of searching, and scores the first 10 results of each against the data
set's graded labels. With Postgres running and the two environment variables set, this
runs it on the mini set and prints the report:

```sh
uv run python -m wands_example.evaluate
```

The mini set shows that the run works. Its scores cannot be compared with scores on
the full set, because most of each query's products are left out. For the full set,
download it and name its folder:

```sh
uv run python -m wands_example.download
uv run python -m wands_example.evaluate ../wands-data
```

### The report of a run on the full set

On the full set hybrid search scored highest of the three ways, with a mean NDCG at 10
of 0.758 against 0.738 for vector search and 0.676 for search by words. The run was
made on Dec 17 2026 on a laptop, with `retrieval.example.toml`, which sets both
guards to `off`, and no name tagger installed. The three tables are the report as the
command printed it, with the best numbers put in bold.

| Way | NDCG at 10 | Precision at 10 | Labelled share | Queries | Left out |
| --- | --- | --- | --- | --- | --- |
| vector | 0.738 | 0.804 | 0.824 | 479 | 1 |
| bm25 | 0.676 | 0.734 | 0.792 | 479 | 1 |
| hybrid | **0.758** | **0.820** | **0.856** | 479 | 1 |

<sub>Bold marks the best of the three numbers in a column.</sub><br>
<sub>Labelled share: the share of the 10 results that have any label for the query. A
result with no label counts as grade 0.</sub><br>
<sub>Left out: a query with no label of grade 2 or 1.</sub><br>
<sub>Both guards were `off`, as the example settings give them.</sub>

Hybrid search is highest on all three metrics, and search by words lowest.

| Pair | Difference | 95% range | The range holds 0 |
| --- | --- | --- | --- |
| vector minus bm25 | +0.063 | +0.044 to +0.083 | no |
| vector minus hybrid | -0.020 | -0.032 to -0.007 | no |
| bm25 minus hybrid | -0.082 | -0.098 to -0.067 | no |

<sub>Difference: of the two ways' mean NDCG at 10.</sub><br>
<sub>The range comes from resampling the queries 1,000 times with a fixed seed.</sub>

No range holds 0, so on this data set the three ways differ by more than the choice of
queries explains.

The number guard read a number in 44 of the queries. The report scores those queries
with the guard at each of its settings:

| The number guard set to | Way | NDCG at 10 | Precision at 10 | Labelled share | Queries | Left out |
| --- | --- | --- | --- | --- | --- | --- |
| remove | vector | 0.597 | 0.602 | 0.639 | 44 | 0 |
| remove | bm25 | 0.577 | 0.595 | 0.652 | 44 | 0 |
| remove | hybrid | 0.631 | 0.625 | 0.670 | 44 | 0 |
| rank_first | vector | **0.696** | **0.732** | **0.780** | 44 | 0 |
| rank_first | bm25 | 0.619 | 0.641 | 0.757 | 44 | 0 |
| rank_first | hybrid | 0.700 | 0.707 | 0.775 | 44 | 0 |
| off | vector | 0.685 | 0.727 | 0.766 | 44 | 0 |
| off | bm25 | **0.639** | **0.691** | **0.805** | 44 | 0 |
| off | hybrid | **0.740** | **0.793** | **0.855** | 44 | 0 |

<sub>Bold marks the best of a way's three numbers in a column.</sub>

On these queries the guard set to `remove` scored lowest in every way: hybrid search
has an NDCG at 10 of 0.631 with it and 0.740 with the guard off.

The labels of these 44 queries show why. Each labelled product's text was checked
against its query's numbers with the guard's own function:

| Label | Grade | Labelled products | Pass the guard | Fail the guard |
| --- | --- | --- | --- | --- |
| Exact | 2 | 625 | 580 | 45 |
| Partial | 1 | 8,700 | 2,762 | 5,938 |
| Irrelevant | 0 | 6,385 | 3,605 | 2,780 |

The guard fails 45 of the 625 products labelled Exact and 5,938 of the 8,700 labelled
Partial. Both metrics count a Partial product as a fitting result, so removing it
lowers the score. On WANDS the guard therefore costs score wherever a product with
another number, or with none, is labelled a partial fit. Whether such a product is a
wrong result depends on the use, and the guard's setting is that choice.

| Part of the run | Seconds |
| --- | --- |
| The load of the 42,994 products | 1,752 |
| The queries, for all three tables | 206 |

<sub>The seconds are from the run of Dec 5 2026. During the run of Dec 17 the laptop
was also doing other work.</sub>

Most of the run's time is the load, which embeds every product.

One public run on WANDS to set beside these figures is
[cocco-byte/rag-product-search](https://github.com/cocco-byte/rag-product-search),
whose README reports:

| Method | NDCG at 10 |
| --- | --- |
| BM25 | 0.696 |
| Dense, `bge-small` | 0.714 |
| Hybrid, reciprocal rank fusion | 0.751 |
| Hybrid with a cross-encoder rerank | **0.763** |

<sub>Bold marks the best of the four numbers.</sub><br>
<sub>Read on Dec 5 2026. Its code was not read.</sub>

Its three methods without a rerank are in the same order as this template's three
ways, with hybrid at 0.751. The figures are not the same measurement: that run scores
257 of the 480 queries, embeds only the attributes a shopper sees, and has no guard.

## Make it your own

1. Create a new repo from this one, under your project's own name.
2. Open a coding agent in the repo and say what you want to search.

The agent then follows `docs/agents/START.md`. It takes these steps, which you can also
take by hand:

1. It asks about the use: the documents, the queries, and what a wrong result is.
2. It runs the example as it is.
3. It compares your answers with what is built, and lists which parts your use needs
   replaced or added. You agree the list before any code changes.
4. It makes the repo yours: the name, the README, the spec's overview and the
   changelog.
5. It plans the first piece of work, if there is one.

## Swap points

A swap point is a part with one built implementation that someone starting from the
template is likely to replace.

| Swap point | What is built |
|---|---|
| The embedder | `bge-small-en-v1.5`, run locally through fastembed |
| The name tagger | GLiNER small, installed as an optional extra |
| The document store | Postgres with pgvector |
| The data set | WANDS, with a mini set in the repo |

What the template leaves out, such as an approximate vector index, a reranker and a
made-up answer document embedded in place of the query (HyDE), is listed with where
each would attach in the
["Not built" table of `docs/SPEC.md`](docs/SPEC.md#not-built-and-where-each-attaches).

## At scale

The embedding model runs in the server's process, so the first break comes with the
documents written: each upsert embeds every text there, and searches on that copy slow
while a load runs. The exact vector search, with no approximate index, is one of the
breaks that follow as collections grow. They are listed in order with their fix and
where it attaches in
["At scale" in `docs/SPEC.md`](docs/SPEC.md#at-scale-what-breaks-first-and-where-the-fix-attaches).

## Files

| File | What it holds |
|---|---|
| `AGENTS.md` | How to work in this repo |
| `docs/SPEC.md` | How the service works, what is built and what is not |
| `docs/spec/retrieval-service.md` | The tables, the searches, the guards, the endpoints and the rules the tests check |
| `docs/spec/evaluation.md` | The metrics, the comparison and the WANDS example |
| `docs/DECISIONS.md` | What was chosen and what was turned down |
| `docs/TECH_STACK.md` | The main technology choices |
| `docs/agents/START.md` | The steps an agent follows in a repo started from this template |
| `retrieval_service/` | The package. `docs/spec/retrieval-service.md` lists its modules |
| `retrieval_service/evaluation/` | The metrics, the run and the report of the evaluation |
| `wands_example/` | The reader of the WANDS data set and its commands: download, load, evaluate and the writing of the mini set |
| `data/wands-mini/` | The mini set, with the data set's license |
| `tests/` | The tests |
| `retrieval.example.toml` | The example settings: the guards' defaults, the name tagger's labels and the unit words |
| `.env.example` | The names of the two environment variables the service reads |
| `compose.yaml` | The Postgres with pgvector that the tests and the example use |
| `package.json`, `pyproject.toml`, `lefthook.yml`, `.gitleaks.toml` | The checks and the pre-commit hook |
| `.github/workflows/ci.yaml` | The `check` job, which runs `npm run check` on every push |
| `.ai-code-review.toml` | The settings of the review run by hand, as `docs/agents/REVIEW.md` describes: the lock file and the mini set's files are left out of what it reads |
| `.claude/settings.json` | The hooks for Claude Code |
| `CHANGELOG.md` | What changed in each version |
| `LICENSE` | The MIT license |

## Change the template

`uv sync` installs the tools, and `uv run lefthook install` sets up the pre-commit
hook. `npm run check` runs the formatter check, the linter, the type checker, the
secrets scan and the tests. It starts the Postgres of `compose.yaml` for the tests,
and needs Node.js and [gitleaks](https://github.com/gitleaks/gitleaks) as well as uv
and Docker. `AGENTS.md` says how to work in the repo.
