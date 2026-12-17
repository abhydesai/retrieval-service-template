# Decisions

A dated log of decisions about this repo: what was chosen, and what was turned down or not
built.

## Keeping this log

- Add an entry when the user decides for or against something that someone might later
  question or redo, for example a feature that was considered and not built. Leave out
  routine implementation detail.
- Add new entries at the end. Don't edit old entries. To reverse a decision, add a new
  entry that names the one it replaces.
- Before proposing a new approach or feature, search this file for an earlier decision on
  it.
- When this file gets long, move the older entries to `docs/decisions/` and link to them
  from here.

## Entry format

```markdown
### YYYY-MM-DD: the decision in one sentence

- Why: the reason, in a sentence or two.
- Rejected or not built: what was turned down, and why.
```

## Log

### 2026-12-05: the project is a retrieval service, a server with an HTTP layer over a library

- Why: search over one's own documents is used by itself and as the retriever of a
  system that answers questions, and both need the same service.
- Rejected or not built: answering a question from the retrieved text. It is a
  separate, later system that calls this one. A follow-up question that depends on an
  earlier query belongs to that system too.

### 2026-12-05: three ways of searching are built: vector, BM25 and a hybrid of the two

- Why: which of the three is best depends on the data, and a template should let its
  user measure that.
- Rejected or not built: a default way of searching. A request must name one.

### 2026-12-05: the code knows documents, text and metadata, and nothing of any one kind of document

- Why: the template is meant for any documents. The example data set, WANDS, is
  furniture products, and its reader sits outside the package.
- Rejected or not built: a field, a name or a rule in the package that belongs to the
  example.

### 2026-12-05: a document's attributes are metadata that can be filtered on, and are returned when the request asks

- Why: a caller often knows an exact attribute it wants, and a filter finds it where a
  search might not.
- Rejected or not built: metadata returned with every result. The request asks for it
  with `include_metadata`, which is false when not given.

### 2026-12-05: storage is persisted, in Postgres with pgvector

- Why: a deployed service keeps its documents across restarts and serves more than one
  process.
- Rejected or not built: storage in memory, which every draft spec but one proposed.
  SQLite with the vectors held in the server's memory, which a second round of drafts
  picked for its small install: it does not grow past one process.

### 2026-12-05: BM25 is written in the repo, with its counts in Postgres tables

- Why: Postgres's own full-text search is not BM25. With the counts in tables, a
  delete changes the scores at once and the formula can be read in the code.
- Rejected or not built: a BM25 extension. One corrects its counts for deleted rows
  only at a later clean-up, and two others carry the AGPL license.

### 2026-12-05: there is one store, and its tests run against a real Postgres

- Why: a second store in memory would be tested in place of the real one, and its
  behaviour would drift from Postgres's.
- Rejected or not built: an in-memory store for the tests. A `services` block in the
  CI workflow: `npm run check` starts Postgres from the Docker Compose file, the same
  way on a person's machine and in CI. Tests that skip when there is no Docker: the
  check fails.

### 2026-12-05: the embedding model is bge-small-en-v1.5 through fastembed, and the embedder has one method for a query and one for a document

- Why: fastembed runs the model locally with no PyTorch in the install. Many models
  prepare a query and a document differently, so the interface keeps the two apart.
- Rejected or not built: `all-MiniLM-L6-v2` through sentence-transformers, which most
  draft specs proposed and which brings PyTorch.

### 2026-12-05: a metadata value can be a list, and a filter matches a list that holds the value

- Why: a document can have the same attribute more than once, such as two colours. A
  filter on one of them must find the document.
- Rejected or not built: one value per key with the first kept, which drops the other
  values. One value per key with the values joined into one text, which an equality
  filter cannot match.

| WANDS products | Count |
|---|---|
| All products | 42,994 |
| Products with an attribute key that appears more than once | 32,184 |

### 2026-12-05: all collections share one table, whose vector column has no declared length

- Why: the tables stay a fixed set, and nothing is created or dropped while the
  service runs. The service is the only write path, so its check of each vector's
  length covers every write.
- Rejected or not built: a table per collection, each with a vector column of its own
  length. One length for the whole database.

### 2026-12-05: a WANDS product's attributes are appended to its text, and a text over the model's limit is cut

- Why: the description and the attributes together stand as the product's
  documentation. With the attributes last, the embedding model always reads the name
  and the description, and BM25 reads the whole text. The attributes stay in the
  metadata for filtering.
- Rejected or not built: attributes in the metadata only. Splitting a long document
  into pieces inside the service.

| Text of a WANDS product | Products over the model's 512 tokens, of 42,994 |
|---|---|
| Name, class, category path and description | 39 |
| Those four and the attributes | 26,437 |

### 2026-12-05: the evaluation reports NDCG at 10 and precision at 10

- Why: NDCG is what the public runs on WANDS report. Precision says plainly how many
  of the 10 results fit.
- Rejected or not built: recall at 10. The first WANDS query has 3,016 products
  labelled Exact or Partial, so the best possible 10 would score 10 of 3,016.

### 2026-12-05: a number guard removes a result that does not hold every number of the query

- Why: for "what's the best 15 inch monitor", 15 and 16 are not the same, and an
  embedding model places them close together. The exact number must appear. A unit
  counts too: 15 inches is not 15 centimetres.
- Rejected or not built: ranking such a result lower. Leaving numbers to BM25 alone.
  Removing a result whose number has no unit when the query's has one: many documents
  give a size with no unit.

### 2026-12-05: the service finds the names in a query itself, with GLiNER small as the tagger

- Why: a search over a catalogue is expected to respect a brand in the query. On the
  480 WANDS queries GLiNER tagged real names in lower-case text and left plain words
  alone far more often than spaCy's small model did.
- Rejected or not built: leaving names to the caller, who would pass the words that
  must appear. spaCy's small model. Treating a capitalised word as a name: no WANDS
  query has a capital letter. Treating a rare word as a name: a misspelled word is
  rare too.

| Tagger, on the 480 WANDS queries | Queries with a name tagged | Time per query |
|---|---|---|
| spaCy `en_core_web_sm`, any kind of name | 73 | Not timed |
| GLiNER small, label brand, through PyTorch | 80 | 14.5 ms |
| GLiNER small, label brand, through the full ONNX file | 80 | 5.0 ms |
| GLiNER small, label brand, through the 8-bit ONNX file | 66 | 3.2 ms |

The full ONNX file gave the same tags as PyTorch on every query. The 8-bit file
differed on 18 queries. No tagger was scored against a list of true names.

### 2026-12-05: the name tagger is an optional extra, not in the default install

- Why: the `gliner` package requires PyTorch. CI and the review of a pull request
  install the dependencies on every run and can run no downloaded model, so they would
  pay for PyTorch and never use it.
- Rejected or not built: GLiNER in the default install. Running GLiNER's ONNX file
  with the model's input and output code rewritten in the repo.

### 2026-12-05: whether each guard is applied is configurable

- Why: a guard helps when a number or a name is a requirement and hurts when it is
  not, and that depends on the data and the query.
- Rejected or not built: guards that are always on.

### 2026-12-05: the scoring, the fusion, the guards and the metrics are plain functions that need no database

- Why: the review of a pull request confirms a finding by running a test in a
  container with no network and no Postgres. A finding in a plain function can be
  confirmed there. A finding in a query cannot, and is checked by hand.
- Rejected or not built: tests that start a Postgres of their own without Docker. A
  change to the review tool.

### 2026-12-05: choices made while the spec was written, which the user has not yet confirmed

- The guards run after the search, on its first 100 results. A guard inside the query
  would need numbers and names stored per document.
- A result without a tagged name is removed, as for a number.
- BM25 is scored in Python from the word counts the store returns, so that one formula
  is both the one tested and the one used.
- The units of the number guard are a hand-kept table in the settings, with no units
  library.
- Each search gives 100 results to the fusion, which is reciprocal rank fusion with
  the constant 60. BM25 uses k1 1.2 and b 0.75.
- The HTTP layer takes text only, and the embedder sets a collection's vector length.
- Documents are deleted with `POST` and a list of ids.
- NDCG's gain is the grade itself. A query with no fitting label is left out of the
  means and counted. The comparison of two ways of searching carries a range from
  resampling the queries.
- The mini set is the first 30 WANDS queries with at most 15 products of each label
  for each query.
- The filter's matching runs inside the query, so it is tested against Postgres. Only
  the function that turns a filter into conditions is plain.

### 2026-12-05: each guard is set to remove a result, to rank it lower, or off

- Why: with removal alone, a search for "15 inch monitor" returns 4 results when only
  4 of its first 100 hold 15 inches. Set to `rank_first`, a guard removes nothing: the
  results that pass come first and the others follow, so the search returns k results.
  Which of the two fits depends on whether the number or the name is a requirement.
- Rejected or not built: searching deeper when fewer than k results pass. A guard
  inside the query.
- This replaces "ranking such a result lower" as rejected in the entry on the number
  guard, the on and off of the entry "whether each guard is applied is configurable",
  and "a result without a tagged name is removed" in the entry of unconfirmed choices.
  It confirms that entry's first choice: the guards run after the search, on its first
  100 results.

### 2026-12-05: the unit words of the number guard are listed in the settings, and pint converts them

- Why: the settings decide which words count as units, so a user reads and changes
  the list, and no one types conversion factors. Left to itself, the library reads
  words that are not units in this text as units, and misses marks that are.
- Rejected or not built: a table in the settings with each unit's kind and factor
  typed by hand. The library alone, with no list of words.
- This replaces "a hand-kept table in the settings, with no units library" in the
  entry of unconfirmed choices.

| Word after a number in the 42,994 WANDS product names | Times | pint reads it as |
|---|---|---|
| ft | 704 | foot |
| cu | 190 | a fraction of an atomic mass unit |
| k | 114 | the Boltzmann constant |
| pcs | 28 | parsec |
| gray | 2 | gray, a unit of radiation dose |
| ' (the foot mark) | 12,973 | not read |
| w | 34 | not read |

### 2026-12-05: BM25 is scored in Python from the word counts the store returns

- Why: the formula exists once, is tested against a case worked by hand with no
  database, and can be read in the code. The user confirmed this choice from the
  entry of unconfirmed choices.
- Rejected or not built: scoring in SQL. Scoring in SQL with the Python formula kept
  as the reference of the tests, which is two formulas to keep equal.

### 2026-12-05: a fraction is read as its value, and a size such as "18x18" as separate numbers

- Why: "3 1/2 inch" and "3.5 inch" are the same quantity. For a size, each number
  needs a match somewhere in the document, and one number of the document can match
  twice, so "18 inch square" passes for "18x18". The guard fails a result only on a
  clear disagreement. The user confirmed this choice from the entry of unconfirmed
  choices.
- Rejected or not built: counting repeats, so that a number twice in the query must be
  twice in the document. Reading a size as one thing that the document must hold in
  the same form. Both fail a document that gives the size another way. As chosen,
  "18 x 20" passes for "18x18".

### 2026-12-05: the example has a command that loads its documents into a running server

- Why: a user of the template needs to see how a caller fills the service, and the
  README's steps need a command that does it. The command sends the documents over
  HTTP in batches, as a caller would.
- Rejected or not built: a loading command in the package. Reading files of one
  format belongs to the example.

### 2026-12-05: the service does not check a new document against stored ones for a contradiction

- Why: two documents with different ids that say opposite things are both stored. To
  catch that, a model would have to read pairs of texts on every write, since an
  embedding places a statement and its opposite close together. What to do with a
  contradiction, refuse, mark or replace, depends on the user's data.
- Rejected or not built: a contradiction check in the write path. It attaches in the
  caller, before the upsert. A document sent with an id that exists is replaced, as
  before.

### 2026-12-05: choices made while the HTTP layer was built, which the user has not yet confirmed

- A request's body is read strictly: a value of another kind is refused and not
  converted, and so is a key the endpoint does not have. The settings file is read
  the same way.
- Only the five errors of the spec's table get the one shape. An unknown path keeps
  the framework's reply, since the table has no code for it.
- Every operational error of the Postgres driver is answered `store_unavailable`.
- `GET /collections` replies with an object that holds the list, as the other
  endpoints reply with objects.

### 2026-12-05: choices made while the embedder, the name tagger and the server's command were built, which the user has not yet confirmed

- The server is started with Uvicorn's own command and a factory function,
  `create_server_app`. Uvicorn's options then need no code in the repo.
- `create_app` takes a function to call when the server stops, and the server gives it
  the store's `close`.
- The tagger's model is loaded through PyTorch with the `gliner` package's own loader,
  from `urchade/gliner_small-v2.1`. The ONNX file was faster in the earlier comparison
  and is a second download from another repository.
- Whether the extra is installed is decided by whether the `gliner` package can be
  found. No setting turns the tagger off; the name guard is set to `off` for that.
- The embedder returns the vectors as fastembed gives them, which for this model have
  unit norm.

### 2026-12-05: choices made while the example's reader and commands were built, which the user has not yet confirmed

- A product's text holds its parts on separate lines, and each attribute as
  `key: value` on a line of its own.
- When the data set labels a pair of a query and a product twice, the later label is
  kept.
- The mini set is written by a command in the example, `write_mini_set`, so that it
  can be made again from the full set.
- The mini set's three files are left out of the review of a pull request. They are
  rows of the data set, and the code that writes them is reviewed.
- The load command and the download use `httpx2`, which moves from the development
  dependencies to the dependencies.
- The load command waits up to 10 minutes for a reply, because one request embeds up
  to 1,000 documents.

### 2026-12-05: choices made while the evaluation's run and report were built, which the user has not yet confirmed

- The evaluation deletes a collection of its name before the load. Documents left in
  it from another run would be ranked and would change the scores.
- The example's command evaluates in the collection `wands-evaluation`, not in `wands`,
  which the load command fills for the server.
- The queries a guard reads are found by one search by words per query with the guard
  on, because the service says what a guard read only in the reply to a search.
- The tables of the ways and of their differences are run with the guards as the
  settings give them. In the table of one guard's settings, the other guard stays as
  the settings give it.
- The report is Markdown tables, so that it can be pasted into the README as it is
  printed.
- The command that runs the evaluation on the example is in `wands_example/`, because
  it names the example's reader.

### 2026-12-05: choices made while the README was written, which the user has not yet confirmed

- The README starts Postgres with `docker compose up`, not `npm run postgres`, so
  that running the service needs no Node.js. The checks still need it.
- The README holds the report of the full run as the command printed it, with the
  best numbers in bold, and beside it a count of how many labelled products of the 44
  queries with a number pass the number guard. The count says why the guard set to
  `remove` scores lower on this data set.
- The architecture diagram and the steps of a search in `docs/SPEC.md` show the
  query's numbers and names read before the search. The code reads them after it. The
  reply is the same either way, so the documents keep the order that is easier to
  follow.

### 2026-12-05: the review runs by hand, not from a workflow on each pull request

- Why: a repo made from the template inherits the workflow, and without the two model
  keys in its Actions secrets the review fails on the first pull request. The review
  by hand in `docs/agents/REVIEW.md` is the one path.
- Rejected or not built: keeping the workflow; a guard that skips the review when the
  keys are missing.

### 2026-12-06: Add the community files from agent-repo-template 2026-12-06.1

- Why: the repo is public, and GitHub's Community standards checklist looks for a code of
  conduct, a contributing guide, a security policy, issue templates and a pull request
  template. All five were added; security reports go through GitHub's private
  vulnerability reporting.
- Rejected or not built: an email or forwarding address for reports, since the maintainer
  is one person; the Contributor Covenant, whose promise to investigate every report one
  person cannot keep.

### 2026-12-17: documents can be deleted by a metadata filter

- Why: a caller that stores one source document as several pieces could remove them
  only by knowing every id. The delete endpoint takes a filter in place of ids, the
  same filter a search takes, and deletes every document that passes it in one
  transaction.
- An empty filter is refused, since it would pass every document, and a collection is
  emptied by deleting it. The limit on ids in one delete does not apply to a filter.
- Rejected or not built: a replace of a source document's pieces in one request.

### 2026-12-17: both guards default to off

- Why: the guards are rules of a product search, and the service is meant for any
  documents. A pipeline that answers questions from a handbook had to send both guards
  as `off`, because the number guard removed the passage that answered a question
  holding a number. `GuardSettings` and `retrieval.example.toml` now give `off` for
  both, and a caller that wants a guard turns it on in the settings or in a request.
- How to read the 2026-12-05 entries on the guards: they stand, except that no guard
  is applied unless it is turned on. The three values `remove`, `rank_first` and `off`
  stay as they are.
- The evaluation's tables of the ways of searching and of their differences are still
  run with the guards as the settings give them, which is now `off`. The run on the
  full WANDS set in the README was made again with the new default.
- Rejected or not built: taking the guards out of the service. A fixed `off` in the
  evaluation's code for the tables of the ways of searching.
