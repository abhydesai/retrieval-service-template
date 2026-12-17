# Retrieval service

The detail behind `docs/SPEC.md`: the modules, the types, the tables, the swap points,
how each search and each guard works, the endpoints, the errors, the settings and the
rules the tests check.

## Modules

The package is `retrieval_service/`. A module that needs no database holds plain
functions, so that its tests run with nothing started.

| Module | What it holds | Needs the database |
|---|---|---|
| `retrieval_types.py` | The types below | No |
| `swap_points.py` | The interfaces `Embedder`, `NameTagger` and `DocumentStore` | No |
| `split_into_words.py` | The function that splits a text into words | No |
| `score_bm25.py` | The BM25 formula, and the ranking of documents from their word counts | No |
| `fuse_rankings.py` | Reciprocal rank fusion | No |
| `read_numbers.py` | The numbers in a text, each as a bare number, a quantity or a code number | No |
| `number_guard.py` | Whether a text holds every number of a query | No |
| `name_guard.py` | Whether a text holds every name of a query | No |
| `filter_conditions.py` | A filter as the conditions of a query | No |
| `postgres_document_store.py` | The tables, the writes and the reads the searches need | Yes |
| `retrieval_service.py` | The service object: the write path, the three searches, the guards | Yes |
| `fastembed_embedder.py` | The embedder | No, but it downloads a model |
| `gliner_name_tagger.py` | The name tagger, used only when the extra is installed | No, but it downloads a model |
| `service_settings.py` | The settings file | No |
| `service_errors.py` | The errors and their statuses | No |
| `service_wiring.py` | The function that builds the service from the settings | Yes |
| `create_app.py` | The HTTP layer | Yes |
| `start_server.py` | The app the server runs, built from the environment with the embedder and the name tagger | Yes |

`retrieval_service/evaluation/` and the WANDS reader are in `docs/spec/evaluation.md`.

## Starting the server

```sh
uv run uvicorn --factory retrieval_service.start_server:create_server_app
```

The two environment variables under "Settings" must be set. Uvicorn's own options,
such as `--host` and `--port`, are given on the command. For the name tagger, the
extra is installed first with `uv sync --extra ner`. A later `uv sync` without
`--extra ner` removes it.

At the start the server reads the settings, loads the embedding model and, when the
extra is installed, the tagger's model, and opens the store. The first start downloads
each model's file. A model that cannot be downloaded or loaded stops the start with
the error of the library that loads it. When the server stops, the store is closed.

## Types

All are frozen dataclasses in `retrieval_types.py`.

- `MetadataValue`: a text, a number, true or false, or a list of those.
- `Document`: `id` (text, not empty), `text` (not empty), `metadata` (a mapping from a
  key to a `MetadataValue`; a key is a text that is not empty).
- `Collection`: `name`, `embedding_model`, `vector_length`, `document_count`.
- `DocumentToStore`: a `Document` with its vector and the count of each of its words,
  as the write path hands it to the store.
- `SearchRequest`: `query`, `mode` (`vector`, `bm25` or `hybrid`), `k`, `filter` (a
  mapping from a key to one text, number, true or false), `include_metadata`,
  `number_guard` and `name_guard` (each `remove`, `rank_first`, `off` or not given).
- `SearchResult`: `id`, `score`, `text`, and `metadata` when the request asked for it.
- `GuardReport`: the numbers read from the query, each as its kind and value, such as
  "quantity 15"; the names tagged in it; and how many results each guard removed or
  ranked lower.
- `SearchReply`: the results and the `GuardReport`.

## Tables

The store creates these at startup if they do not exist.

| Table | Columns | Notes |
|---|---|---|
| `collections` | `id`, `name`, `embedding_model`, `vector_length`, `document_count`, `word_count` | `name` is unique. The two counts are the collection's totals, which BM25 needs |
| `documents` | `collection_id`, `id`, `text`, `metadata`, `embedding`, `word_count` | The key is the collection and the id. `metadata` is `jsonb`. `embedding` is a pgvector column declared with no length |
| `word_counts` | `collection_id`, `word`, `document_id`, `count` | The key is the collection, the word and the document. Rows go when their document goes |

- All collections share the `documents` table. Its vector column has no declared
  length, so it holds vectors of any length. A collection's row records its length and
  the model that made its vectors, and the service checks every write and every query
  vector against them.
- A write changes `documents`, `word_counts` and the two totals on the collection's row
  in one transaction. The collection's row is locked for the write, so two writes to
  one collection run one after the other.
- No table is created or dropped while the service runs.
- When one upsert holds an id twice, the last one is kept.

The store gives the searches three reads: the ids and scores of the nearest documents,
the word counts BM25 needs, and the documents of given ids, from which the service
takes the texts and the metadata of the results.

## Swap points

| Swap point | Interface | What is built |
|---|---|---|
| The embedder | `Embedder`: `model_name`, `vector_length`, `embed_documents(texts)`, `embed_query(text)` | `bge-small-en-v1.5` through fastembed, run locally |
| The name tagger | `NameTagger`: `tag(query)` gives the names in a query | GLiNER small, asked for the labels in the settings. Installed with `uv sync --extra ner` |
| The store | `DocumentStore`: the writes and reads listed under "Modules" | Postgres with pgvector |
| The data set | A reader that gives documents, queries and graded labels | WANDS, in `wands_example/`, outside the package |

- The embedder has one method for a query and one for documents because many models
  prepare the two differently. The built embedder gives the same vector from both.
- Vectors have unit norm: the squares of a vector's numbers sum to 1. A vector of all
  zeros is refused, because cosine is not defined for it.
- With no name tagger installed the service starts, the name guard does nothing, and
  `GET /healthz` says so.

## Words

`split_into_words` lower-cases a text and returns its runs of letters and digits. A
decimal number stays one word (`72.5`). Every other character separates words. There is
no stemming and no list of words to leave out.

BM25 and the name guard both use this function, for documents and for queries.

## Vector search

Postgres orders the documents of the collection that pass the filter by cosine distance
to the query's vector, then by id, and returns the first 100. No vector index is built,
so every vector is compared and the order is exact. A result's score is 1 minus the
distance.

## Search by words

The store returns, for each word of the query, the count of that word in every document
of the collection that passes the filter and holds it, with each document's length in
words. It also returns the number of documents that hold each word, counted over the
whole collection, and the collection's two totals.

`score_bm25` then scores each document. With N the documents in the collection, n the
documents that hold the word, f the word's count in the document, L the document's
length in words and A the mean length:

```text
weight of a word   = ln(1 + (N - n + 0.5) / (n + 0.5))
score of a word    = weight * f * (k1 + 1) / (f + k1 * (1 - b + b * L / A))
score of a document = the sum over the query's distinct words
```

k1 is 1.2 and b is 0.75. The documents are ordered by score from high to low, then by
id, and the first 100 are kept.

The number of documents that hold a word is counted from `word_counts` at each search.
After a delete, every score is therefore the same as in a collection that never held
the deleted document.

## Hybrid search

Both searches run with the same filter, each giving up to 100 results. A document's
fused score is the sum, over the rankings that hold it, of 1 / (60 + its rank), with
ranks counted from 1. The results are ordered by fused score from high to low, then by
id. A weighted sum of the two scores is not used, because cosine and BM25 are on
different scales.

## The filter

A filter names keys and gives one value for each. A document passes when, for every
key, its stored value equals the given value or is a list that holds it. Equality keeps
the kind of value: the number 5 does not equal the text "5".

The filter is part of the query's conditions in both searches, so it is applied before
the cut to 100 and to k.

## The number guard

An embedding model places "15 inch" and "16 inch" close together. A result passes the
number guard when its text holds every number of the query. A result that does not pass
is removed or ranked lower, as "What a guard does with a result" below describes.

### Reading the numbers in a text

`read_numbers` reads a query and a document the same way. Thousands commas are removed
(`1,299` is 1299), and a hyphen separates.

| Kind | What it is | Example |
|---|---|---|
| Quantity | A number followed by a unit word from the settings, with or without a space or hyphen between them. The units library converts it to the base unit of its kind | `15 inch`, `15"`, `200g`, `90-day` |
| Code number | A number inside a run of letters and digits that is not a quantity | 1080 in `1080p`, 3096809 in `w003096809` |
| Bare number | Any other number | 5 in `5 drawer`, 2820 in `kpf 2820` |

- A fraction is read as its value, and a whole number followed by a fraction as their
  sum: `3 1/2 inch` and `3-1/2 inch` are both 3.5 inches.
- A size written with an x between its numbers is read as separate numbers: `18x18` is
  18 and 18.
- A unit word that is not in the settings is not a unit: `800 lumens` is the bare
  number 800 until `lumens` is added.
- The unit words of the example settings were written for this template and have not
  been checked against a data set. "in" after a number is read as inches also where it
  is the preposition. The numbers of the WANDS queries that hold a digit were read
  with them and compared by eye with the three kinds above, and none was read as the
  wrong kind.

### When a number of the query has a match in a document

| The query's number | Matches in the document |
|---|---|
| A bare number | A bare number or a quantity with the same value as written |
| A quantity | A quantity of the same kind within 1% of the larger of the two, after conversion; or a bare number with the same value as written |
| A code number | The same number inside a code |

One number of the document can match more than one number of the query: for the query
"18x18", read as 18 and 18, a document with a single 18 has a match for both.

A result fails for its unit only when the query and the document both give a unit and
the two disagree. For the query "15 inch monitor":

| Document text | Passes | Why |
|---|---|---|
| "15 inch monitor", "15 in monitor", `15" monitor` | Yes | The same quantity |
| "38.1 cm monitor" | Yes | 15 inches after conversion |
| "screen size : 15" | Yes | A bare number with the same value |
| "16 inch monitor" | No | A different number |
| "15.6 inch monitor" | No | More than 1% from 15 inches |
| "15 cm monitor" | No | The same number, another length |
| "15 watt monitor" | No | The same number, another kind of quantity |

The 1% allows for a value that was converted and rounded, as 38.1 cm for 15 inches.

## The name guard

The name tagger gives the names in the query. A result passes the name guard when its
text holds every name. A name and a text are both split with `split_into_words`, and the text
holds the name when it has the name's words together and in order. So case and
punctuation do not matter, and "gracie oaks" is not matched by "oaks by gracie".

The tagger reads the query only. It makes two kinds of error: a name it does not tag
gets no guard, and a plain word it tags as a name fails the results that lack that word.
The reply lists the names tagged, so a caller can see either.

The built tagger's tags can change with a query's capitals. Checked by hand, it tagged
"gracie oaks" in "gracie oaks desk lamp", and "ACME" but not "Gracie Oaks" in "Gracie
Oaks desk lamp by ACME".

## What a guard does with a result

Each guard is set to one of three values:

| Value | What the guard does with a result that does not pass |
|---|---|
| `remove` | The result is removed |
| `rank_first` | The result stays, and is placed after every result that passes |
| `off` | Nothing. The guard does not run |

The guards run after the search and before the cut to k: on the 100 results of a vector
search or a search by words, and on the fused list of a hybrid search.

- With `remove`, a search can return fewer than k results, or none, also when a
  document that would pass lies beyond the first 100.
- With `rank_first`, no result is removed. The results that pass come first and the
  others follow, and each of the two groups keeps the order the search gave. Every
  result keeps its score, so the results are then not in order of score.
- The number guard runs first. When both guards are set to `rank_first`, the results
  that pass both come first.

Each guard has a default in the settings, and a request can give another value for
itself. `GuardSettings` and the example settings file give `off` for both guards. The
reply counts what each guard removed or ranked lower.

## Endpoints

Every body is JSON.

| Endpoint | Body | Reply |
|---|---|---|
| `GET /healthz` | | 200 with `{"status": "ok", "name_tagger": true}` |
| `GET /collections` | | 200 with `{"collections": [...]}`: each collection's name, embedding model, vector length and document count |
| `POST /collections` | `{"name"}` | 201 with the collection. The embedding model and vector length are the running embedder's |
| `DELETE /collections/{name}` | | 204. Its documents and word counts go with it |
| `POST /collections/{name}/documents` | `{"documents": [{"id", "text", "metadata"}]}` | 200 with `{"upserted": n}` |
| `POST /collections/{name}/documents/delete` | `{"ids": [...]}` or `{"filter": {...}}` | 200 with `{"deleted": n}`, the documents deleted |
| `POST /collections/{name}/search` | `{"query", "mode", "k", "filter", "include_metadata", "number_guard", "name_guard"}` | 200 with `{"results": [{"id", "score", "text", "metadata"}], "guards": {...}}` |

| Limit | Value |
|---|---|
| A collection's name | Lower-case letters, digits, `-` and `_`, starting with a letter or digit, at most 63 characters |
| Documents in one upsert, and ids in one delete | 1,000 |
| `k` | 1 to 100, and 10 when not given |

- Documents are deleted with `POST` and a body, because an id may hold a "/".
- A delete gives `ids` or `filter`. A body with both, or with neither, is refused, and
  so is a key sent as `null`.
- A delete by ids replies with how many of the ids existed.
- A delete by a filter takes the filter a search takes, under "The filter". Every
  document of the collection that passes is deleted in one transaction, and the limit
  on ids in one delete does not apply. A filter that no document passes gives
  `{"deleted": 0}`.
- An empty filter in a delete is refused, because it would pass every document. A
  collection is emptied by deleting it.
- `query` and `mode` are required. Which way of searching is best depends on the data,
  and the evaluation measures it.
- `include_metadata` is false when not given.
- The HTTP layer takes text only. Vectors are made by the service's embedder.
- A value of another kind than the body's is refused and not converted: the text "5"
  is not a `k` of 5. A key the endpoint does not have is refused.
- A result has the key `metadata` only when the request asked for it.
- `GET /healthz` says that the process answers. It does not reach Postgres.
- A document deleted between a search's ranking and the read of its text is left out
  of the results.
- The app keeps FastAPI's `/docs` and `/openapi.json`. Their description of a 422 is
  the framework's and not the shape under "Errors".

## Errors

Every error has one shape: `{"error": {"code", "message"}}`.

| Code | Status | When |
|---|---|---|
| `invalid_request` | 422 | A body that does not fit the endpoint, a limit passed, an empty text or id, a metadata value of a kind not held |
| `collection_not_found` | 404 | The collection does not exist |
| `collection_exists` | 409 | A collection with that name exists |
| `embedder_mismatch` | 409 | The collection was made with another embedding model or vector length than the running embedder's |
| `store_unavailable` | 503 | Postgres cannot be reached |

- The table is every error the service gives a shape. A path or a method the service
  does not have, and an error the table does not name, get the framework's own reply:
  404, 405 or 500.
- `store_unavailable` is the reply to every operational error of the Postgres driver.
  The driver raises it when a connection cannot be made or is lost, and for some
  other failures of the server, which the service does not tell apart. The reply does
  not hold the driver's text, which goes to the log.
- A request that finds no free connection waits for one for the pool's time limit, 30
  seconds, before it is answered `store_unavailable`.

## Settings

The settings are a TOML file, named by the environment variable `RETRIEVAL_CONFIG`.
`retrieval.example.toml` is the example. The database's address is read from the
environment variable `RETRIEVAL_DATABASE_URL`, because it holds a password.
`.env.example` lists the two names. Every key of the example is required, and a key
the file does not have in the example is refused, so the service does not start on a
typo. A value of another kind is not converted: `true` is not a number.
`[units.aliases]` may be left out, and an alias is refused when its word is not in
`words`.

```toml
[guards]
number_guard = "off"       # the default when a request does not say:
name_guard = "off"         # "remove", "rank_first" or "off"
unit_tolerance = 0.01      # quantities with units; bare numbers must be equal

[name_tagger]
labels = ["brand"]         # what the tagger is asked to find
threshold = 0.5

[units]
# a number followed by one of these words is a quantity
words = ["inch", "inches", "in", "\"", "foot", "feet", "ft", "'", "cm", "watt", "w"]

[units.aliases]
# a unit word the units library does not read as written, and its name there
"\"" = "inch"
"'" = "foot"
w = "watt"
```

The settings name the words that count as units, and the units library, `pint`, gives
each one's kind and converts it. A word that is not in `words` is not a unit, also when
the library knows it. The example file holds lengths, weights, volumes, times, power,
voltage, battery capacity, data sizes, frequencies and percent.

These are constants in the code and not settings: the 100 results each search gives,
BM25's k1 and b, and the 60 of the fusion.

## Rules

Each rule is checked by at least one test. A rule that needs the database is tested
against Postgres, which `npm run check` starts.

| Rule | Needs the database |
|---|---|
| 1. `split_into_words` lower-cases, keeps a decimal number as one word, and separates on every other character | No |
| 2. The BM25 score of a document equals the formula above, worked by hand for a small case | No |
| 3. BM25 orders by score from high to low, then by id | No |
| 4. A document that holds no word of the query is not in the BM25 results | No |
| 5. The fused score of a document equals the sum of 1 / (60 + rank) over the rankings that hold it | No |
| 6. A document in one ranking only is in the fused results | No |
| 7. Fused results with equal scores are ordered by id | No |
| 8. `read_numbers` reads a quantity, a code number and a bare number as the table above gives | No |
| 9. A fraction and a whole number with a fraction are read as one value | No |
| 10. Every row of the "15 inch monitor" table passes or fails as the table says | No |
| 11. A code number of the query matches only a number inside a code | No |
| 12. Every result passes the number guard when the query has no number | No |
| 13. A text holds a name when it has the name's words together and in order, whatever the case and punctuation | No |
| 14. Every result passes the name guard when the query has no tagged name, and when the service has no name tagger | No |
| 15. A filter becomes one condition per key, which matches an equal value and a list that holds the value | No |
| 16. An upsert of an id that exists replaces the text, the metadata, the vector and the word counts | Yes |
| 17. An upsert in which one document is invalid writes nothing | Yes |
| 18. After a delete, every BM25 score equals the score in a collection that never held the deleted document | Yes |
| 19. After any sequence of upserts and deletes, the collection's two totals equal the totals counted from its documents | Yes |
| 20. Vector search returns the documents in order of cosine, with equal ones ordered by id | Yes |
| 21. A filter on a key matches a document whose value equals it and one whose list holds it, and no other | Yes |
| 22. The filter is applied before the cut: a search with a filter returns k passing documents when k exist | Yes |
| 23. A collection holds vectors of its own length only, and two collections of different lengths are searched without error | Yes |
| 24. A write or a search on a collection made with another model or vector length is refused | Yes |
| 25. A search returns the same ids in the same order when repeated | Yes |
| 26. Each guard follows the settings when the request does not say, and the request when it does | Yes |
| 27. The reply reports the numbers read, the names tagged and the count each guard removed or ranked lower | Yes |
| 28. `include_metadata` returns a document's metadata as it was stored, a list as a list | Yes |
| 29. Every error has the one shape and the status in the table | Yes |
| 30. No file under `retrieval_service/` holds a word from the example data set: "product", "wands" or "wayfair" | No |
| 39. A guard set to `rank_first` removes no result: the results that pass come first, and each group keeps the order the search gave | Yes |
| 40. A delete by a filter removes the documents that pass the filter and no other, and rules 18 and 19 hold after it | Yes |
| 41. A delete with both ids and a filter, with neither, or with an empty filter is refused and deletes nothing | Yes |

Rules 31 to 38 are in `docs/spec/evaluation.md`.
