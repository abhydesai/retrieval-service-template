# Spec

How the whole app works. Update it in the same change that alters how the app works.

## Keeping this file short

This file stays an overview that can be read in one sitting. When a section grows past
about a page, move its detail to `docs/spec/<area>.md` and leave here a short summary with
a link to that file. A reader starts here and opens only the area files the task needs.

## What each section holds

- "What the app does": what the app is, who it is for and what it does for them.
- "How it works": the main parts of the app and how they connect, with an architecture
  diagram of the app whose file is in `docs/images/`.
- "Areas": one entry per area, with a short summary and a link to its file in
  `docs/spec/` if it has one.

## What the app does

A retrieval service: a server that stores documents and finds the ones that fit a query.
It is for someone who needs search over their own documents, by itself or as the
retriever of a system that answers questions from retrieved text.

A document is an id, a text and metadata. Documents are kept in named collections. A
query is searched in one of three ways, which the request names:

- Vector search: the query and the documents are turned into vectors by an embedding
  model, and the documents nearest to the query by cosine come first.
- Search by words: the documents are scored against the query's words with BM25.
- Hybrid search: both are run, and their two rankings are joined into one.

A search can be limited to documents whose metadata holds given values. Two guards
act on a result that does not hold a number or a name the query asks for, because an
embedding model places "15 inch" and "16 inch" close together. Each guard is set to
remove such a result or to rank it after the results that hold them.

The service is a library with an HTTP layer over it. The library can be used without
the server.

The project is a template. Someone starts from it and changes it for their own use, so it
builds little, puts each part that differs between uses behind a swap point, and lists
what it leaves out and where each would attach.

The code is general. It knows documents, text and metadata, and nothing about any one
kind of document. The example is a public data set of furniture search queries,
[WANDS](https://github.com/wayfair/WANDS), whose reader sits outside the package.

## What is built

The parts that need no database are built: the types, the splitting of a text into
words, the BM25 score, the fusion of two rankings, the reading of numbers, the two
guards, the metrics of the evaluation and the range on a difference, with
`retrieval.example.toml`. The store is built too: the tables, the collections, the
upsert, the delete and the reads the searches need, with the interfaces of the three
swap points. The service object is built: the write path, the three searches and the
guards, tested with an embedder and a name tagger made up in the tests. The settings
file, the wiring and the HTTP layer are built, and tested in process with the same
made-up parts. The embedder, the name tagger and the command that starts the server
are built, and were checked by hand with their models, since the tests download none.
The example's reader and its three commands are built: the download, the writing of
the mini set and the load into a running server. The mini set is in
`data/wands-mini/`, with the data set's license. The evaluation's run and its report
are built, with a command that runs them on the example.
Everything in "Features" below is built. Update this section in the change that
builds or removes a part.

## How it works

![The path of a write and of a search through the service](images/architecture.svg)

A write, `POST /collections/{name}/documents`, takes this path:

1. The request is checked. A document with no id, no text or a metadata value of a kind
   the service does not hold is refused, and nothing is written.
2. Embedder. Each document's text is turned into a vector. The model reads the start of
   a text up to its limit and ignores the rest.
3. Words. Each text is split into words, and the words are counted.
4. Store. The texts, the metadata, the vectors and the word counts of the whole request
   are written to Postgres in one transaction. A document whose id exists is replaced.

A search, `POST /collections/{name}/search`, takes this path:

1. The request is checked. The way of searching must be named.
2. Guards. The numbers in the query are read. If a name tagger is installed, the names
   in the query are tagged.
3. Search. Vector search asks Postgres for the 100 nearest documents that pass the
   filter. Search by words reads the word counts of the documents that pass the filter
   and hold a word of the query, and scores them with BM25. Hybrid search does both and
   joins the two rankings by reciprocal rank fusion.
4. Guards. A result whose text does not hold every number and every name read in step 2
   is removed, or ranked after the results that do, as each guard is set.
5. The first k results are returned, with each one's score and text, and its metadata
   if the request asks for it. The reply also says what the guards read and how many
   results each removed or ranked lower.

`GET /healthz` answers 200 and says whether a name tagger is installed.

The tables, the types, the swap points, the settings, the endpoints, the errors and the
rules are in `docs/spec/retrieval-service.md`. The evaluation is in
`docs/spec/evaluation.md`.

## Features

| Feature | Kind |
|---|---|
| Collections that are created, listed and deleted | Core |
| Upsert of a batch of documents, all or none, and delete by id | Core |
| Vector search by cosine over every vector, with ties broken by id | Core |
| Search by words with BM25, written in the repo over counts held in Postgres | Core |
| Hybrid search by reciprocal rank fusion | Core |
| A metadata filter, applied before the cut to k, where a stored value can be a list | Core |
| Storage in Postgres with pgvector | Core |
| One embedder, `bge-small-en-v1.5` run locally | Core |
| A number guard, set in the settings and in a request to remove a result, to rank it lower, or off | Extra |
| A name guard with a name tagger, installed as an optional extra | Extra |
| An evaluation that compares the three ways of searching against graded labels | Extra |
| The WANDS example: a mini set in the repo, a command that loads it into a running server, a command that runs the evaluation on it, and a command that downloads the full set | Extra |

## Not built, and where each attaches

| Feature | Where it attaches |
|---|---|
| An approximate vector index | An index made per collection in the store, over the vector column cast to the collection's length |
| Splitting a long document into pieces | The caller, before the upsert: each piece is sent as its own document with the parent's id in its metadata |
| A count of documents cut at the embedding model's limit | A method on `Embedder`, reported in the upsert's reply |
| Another embedding model, or one called over a network | A new class that implements `Embedder`, made in `start_server.py` in place of the built one |
| Vectors supplied by the caller | A field on the upsert and search requests, checked against the collection's length |
| A check for a new document that contradicts a stored one | The caller, before the upsert: it searches the collection for the documents nearest to the new one, has a model judge each pair, and decides whether to send the write |
| A reranker over the first results | In the service, after the guards and before the cut to k |
| A made-up answer document embedded in place of the query (HyDE): a model writes a text that would answer the query, and the vector search uses that text's vector | In the service, where the query is embedded for the vector search. BM25 and the guards still read the query itself. The model is a new interface passed in, as the embedder is |
| Rewriting the query, or searching with several versions of it | In the service, before the ranking: each version is ranked, and the rankings are joined by the fusion that joins the two searches. The guards still read the query itself |
| Range filters, and filters joined by OR | The function that turns a filter into query conditions |
| Stemming and stop words | The function that splits a text into words |
| BM25 scored inside the database | The store's method that returns word counts, replaced by one that returns scores |
| A guard applied inside the query, so that k results are found when they exist beyond the first 100 | Numbers and names stored per document at the upsert, and a condition in the store's queries |
| Another name tagger, such as a list of known names | A new class that implements `NameTagger`, made in `start_server.py` in place of the built one |
| Callers' keys and rate limits | Middleware where the app is created |
| Pages of results | A field on the search request, applied at the cut to k |
| Several databases, or a store other than Postgres | A new class that implements `DocumentStore`, named in the wiring function |
| Changes to the tables of a database that holds data | A migration tool, run where the store creates its tables at startup |
| Answering a question from the retrieved text | A separate system that calls this service as its retriever |
| A container for the service, TLS and deployment | Outside the package, around the command that starts the server |

## Areas

- Retrieval service: the tables, the request paths, the guards and the rules.
  `docs/spec/retrieval-service.md`.
- Evaluation: the metrics, the comparison and the WANDS example.
  `docs/spec/evaluation.md`.
