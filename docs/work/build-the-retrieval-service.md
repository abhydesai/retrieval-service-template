# Build the retrieval service

Status: in progress

## What and why

Build the service that `docs/SPEC.md`, `docs/spec/retrieval-service.md` and
`docs/spec/evaluation.md` describe. Nothing exists yet beyond the documents.

## Spec

`docs/SPEC.md` and the two files in `docs/spec/`. The rule numbers below are the ones in
those two files.

## Plan

Each step ends with `npm run check` passing. Each stage is one pull request, with a
review before its merge.

Stage 1

- [x] 1. Checks, hooks and CI as `docs/agents/CHECKS.md` describes, for the Python half
      only, with the agent hooks for Claude Code. A Docker Compose file with the
      pgvector image, started by `npm run check`. Proof: `npm run check` passes on a
      placeholder module and a test that reaches Postgres, and the `check` job passes
      on GitHub. The test also settles two facts the spec rests on: a vector column
      with no declared length holds vectors of two lengths, and a distance between two
      lengths is an error. Then delete `docs/agents/START.md` and "Starting a new
      project" from `AGENTS.md`.

Stage 2, the parts that need no database. It is two pull requests, steps 2 and 4 and
then step 3, to keep each one small enough to review.

- [x] 2. `retrieval_types.py`, `split_into_words.py`, `score_bm25.py` and
      `fuse_rankings.py`. Proof: rules 1 to 7.
- [x] 3. `read_numbers.py`, `number_guard.py` and `name_guard.py`, with the units of the
      example settings. Proof: rules 8 to 14.
- [x] 4. `evaluation/ranking_metrics.py` and `evaluation/resample_queries.py`. Proof:
      rules 31 to 35.

Stage 3, the store. It is two pull requests, the collections and then the documents,
to keep each one small enough to review.

- [x] 5. `swap_points.py`, `filter_conditions.py` and `postgres_document_store.py`: the
      tables, collections, upsert, delete, and the reads the searches need. Proof:
      rules 15 to 23.

Stage 4, the service and the HTTP layer. Step 7 is two pull requests, the settings
with the wiring and then the errors' statuses with the app, to keep each one small
enough to review.

- [x] 6. `retrieval_service.py`, with an embedder and a name tagger written in the
      tests. Proof: rules 24 to 28 and 39.
- [x] 7. `service_settings.py`, `service_errors.py`, `service_wiring.py` and
      `create_app.py`, with `retrieval.example.toml`. Proof: rule 29, and each endpoint
      called once in process.
- [x] 8. `fastembed_embedder.py`, `gliner_name_tagger.py` behind the extra `ner`, and
      `start_server.py`, the app that Uvicorn runs. Proof by hand, since the tests
      download no model: the server is started, a collection is made, and a search
      returns results; the same with the extra installed, with a tagged name in the
      reply. Rule 30.

Stage 5, the example and the evaluation. Step 9 is two pull requests: the code, and
then the mini set's files. The review reads its list of files to leave out from
`main`, so the list has to be merged before the files are in a pull request.

- [x] 9. `wands_example/`: the reader, the mini set in `data/wands-mini/` with the
      data set's license, the download command and the load command. Proof: rules 36
      and 37, and by hand, the load command fills a running server with the mini set.
- [x] 10. `evaluation/run_evaluation.py` and `evaluation/render_report.py`. Proof:
      rule 38. By hand, the run on the full set, with its report, its time and the
      public NDCG figures for WANDS beside it.

Stage 6. It is two pull requests, step 11 and then step 12, because a version is cut
in a pull request of its own.

- [x] 11. The README: how to start Postgres and the server, how to load documents and
      search, how to run the evaluation, the swap points and the files, with the
      report of the full run. The architecture diagram is checked against the code.
      Proof: on a fresh clone, the README's steps alone load the mini set and return a
      search result. Also `docs/agents/START.md`, written for someone who starts a
      project from this template, with a "Starting a new project" section in
      `AGENTS.md` that points to it.
- [ ] 12. The first version, cut as `AGENTS.md` describes.

## Open questions

None.

## Notes for the next session

The design decisions are in `docs/DECISIONS.md`. Step 1's test settled the pgvector
facts: a column with no declared length holds vectors of two lengths, a distance
between two lengths is an error, and a search over the rows of one length works.

Step 3 also added `retrieval.example.toml`, which step 7 lists, because the tests of the
number guard read its unit words. Its unit list was written for this template and has
not been checked against a data set: "in" after a number is read as inches also where
it is the preposition. `npm run check` passes on this machine since Docker was
installed. By hand, the numbers of the 44 WANDS queries that hold a digit were read
with the example's unit words. I compared each reading by eye with the three kinds of
number the spec defines, and found none read as the wrong kind.

Step 5 also added `service_errors.py`, which step 7 lists, with the two errors the store
raises; step 7 adds the rest and the statuses. The store has a third read, the
documents of given ids, because a search by words ranks ids and the results need their
texts. Its tests run in a schema of their own, `store_tests`, since the store commits.
By hand, an upsert of 1,000 documents of 150 distinct words each took 1.4 seconds on
this machine, and 1.5 seconds when it replaced them.

Step 6 put the guards' defaults, the unit words and the tolerance in `GuardSettings`,
in `retrieval_service.py`; step 7's settings file fills it. The service checks a request
itself, so the library refuses what the HTTP layer refuses: an empty id, text or query,
metadata of a kind not held, a collection's name, k, and the 1,000 of one request. The
reply shows a number of the query as its kind and value, such as "quantity 15". A
document deleted between the ranking and the read of its text is left out of the
results.

Step 7 left the command that starts the server to step 8, and Uvicorn with it, because
the server needs the embedder. In `service_wiring.py`, `read_environment` gives the
settings and the database's address, and `build_service` takes them with the embedder
and the name tagger and returns the service with the store, which the caller closes.
Step 8 makes the two parts from the settings (`settings.name_tagger` holds the labels
and the threshold) and gives `create_app` the service. The settings file is checked
with pydantic, which FastAPI brings. The tests call the app through Starlette's test
client, which needs `httpx2`. A request waits for a connection for the pool's 30
seconds before it is answered 503. The app keeps FastAPI's `/docs` and
`/openapi.json`, whose description of a 422 is the framework's and not the service's
shape.

Step 8's proof by hand, on this machine, against the Postgres of `compose.yaml` in a
schema of its own: the server was started with the command in "Starting the server" of
`docs/spec/retrieval-service.md`, a collection of four made-up documents was written,
and the three searches returned results. `GET /healthz` said `"name_tagger": false`
without the extra and `true` with it. With the extra, the query "gracie oaks desk
lamp" was tagged "gracie oaks", and the name guard removed the two documents without
that name. Forty searches sent eight at a time were all answered 200. After the stop,
Postgres held no connection of the server. The embedder gave 384 numbers of unit norm,
the same vector for a text as a query and as a document, and a vector for a text far
past 512 tokens. The tagger's model is loaded through PyTorch, and its file is 611 MB.
The model tagged "ACME" and not "Gracie Oaks" in "Gracie Oaks desk lamp by ACME", so
the tags of a query with capitals differ from those of the same query in lower case.

Step 9's first pull request holds the reader, the download, the writer of the mini set
and the load command, with rules 36 and 37. Its second holds the mini set's three files
and the data set's license, the `LICENSE` file of the pinned commit. By hand, on this
machine, for the second: the writer run again gave the same three files, and the load
command with no folder sent the mini set's 1,093 documents to a running server in 53
seconds. By hand, on this machine, for the first: the download wrote the three files of
the full set, 96 MB. The writer gave a mini set of 30 queries, 1,113 labels and 1,093
products, the counts in `docs/spec/evaluation.md`, in 2.3 MB. The reader gave 42,994
documents for the full set, none with an empty text, and every document of the mini set
equal to the same product read from the full set. The load command sent the mini set to
a running server in 56 seconds, and again in 50 seconds with the count still 1,093. For
the query "smart coffee table" each of the three searches returned the product of that
name first, and a search with a filter on an attribute returned only products that hold
it.

Two facts of the data set found in step 9. Of its 233,448 labels, 1,575 repeat a pair
of a query and a product, and 14 pairs have two different labels; the reader keeps
the later one. And 29,550 products have an attribute key more than once after the
empty pairs are dropped; the 32,184 in `docs/DECISIONS.md` also counted a product
whose only repeated key is the empty one.

Step 10's proof by hand, on this machine, on Dec 5 2026: `uv run python -m
wands_example.evaluate ../wands-data`, with `retrieval.example.toml` and no name tagger
installed, so the number guard was set to `remove` and the name guard did nothing. The
load of the 42,994 products took 1,752 seconds and the 480 queries 206 seconds. A few
minutes into the load the process held about 7 GB of memory; its peak was not measured.

| Way | NDCG at 10 | Precision at 10 | Labelled share | Queries | Left out |
| --- | --- | --- | --- | --- | --- |
| vector | 0.730 | 0.793 | 0.812 | 479 | 1 |
| bm25 | 0.670 | 0.726 | 0.778 | 479 | 1 |
| hybrid | 0.748 | 0.805 | 0.839 | 479 | 1 |

| Pair | Difference of the mean NDCG at 10 | 95% range | The range holds 0 |
| --- | --- | --- | --- |
| vector minus bm25 | +0.060 | +0.042 to +0.080 | no |
| vector minus hybrid | -0.018 | -0.029 to -0.005 | no |
| bm25 minus hybrid | -0.078 | -0.093 to -0.063 | no |

The 44 queries in which the number guard read a number:

| The number guard set to | Way | NDCG at 10 | Precision at 10 | Labelled share |
| --- | --- | --- | --- | --- |
| remove | vector | 0.597 | 0.602 | 0.639 |
| remove | bm25 | 0.577 | 0.595 | 0.652 |
| remove | hybrid | 0.631 | 0.625 | 0.670 |
| rank_first | vector | 0.696 | 0.732 | 0.780 |
| rank_first | bm25 | 0.619 | 0.641 | 0.757 |
| rank_first | hybrid | 0.700 | 0.707 | 0.775 |
| off | vector | 0.685 | 0.727 | 0.766 |
| off | bm25 | 0.639 | 0.691 | 0.805 |
| off | hybrid | 0.740 | 0.793 | 0.855 |

On these 44 queries the guard set to `remove` scored lowest in every way. The first
table was run with `remove`, so its figures include that loss. Checked in step 11 with
`text_holds_every_number` on every labelled product of the 44 queries: the guard fails
45 of the 625 products labelled Exact, 5,938 of the 8,700 labelled Partial and 2,780 of
the 6,385 labelled Irrelevant. The metrics count a Partial product as fitting, so the
loss comes from the Partial products the guard removes.

The public figures, from the README of
[cocco-byte/rag-product-search](https://github.com/cocco-byte/rag-product-search), read
on Dec 5 2026. Its code has not been read.

| Method | NDCG at 10 |
| --- | --- |
| BM25 | 0.696 |
| Dense, `bge-small` | 0.714 |
| Hybrid, reciprocal rank fusion | 0.751 |
| Hybrid with a cross-encoder rerank | 0.763 |

They are scored on 257 of the 480 queries, with only the shopper-facing attributes
embedded and no guard, so they are not the same measurement as this run's. Step 11
records the report in the README.

Step 11's proof by hand, on this machine: the branch was cloned into an empty folder,
and the commands of "Run it" in the README were run there as written. The server
started, the load sent the mini set's 1,093 documents, and the search for "smart
coffee table" returned three results, the first the product "smart coffee table with
storage". The evaluation on the mini set printed its report there too. The embedding
model's file was already in this machine's cache, so its download was not part of the
proof. The requests of "Search your own documents" were sent to a running server, and
the reply printed in the README is the one it gave.

The architecture diagram was checked against `retrieval_service.py`. Its boxes and
their order match the write path. On the search path the diagram and `docs/SPEC.md`
show the query's numbers and names read before the search, and the code reads them
after it, in `_apply_guards`. The reply is the same either way, so neither was changed.

