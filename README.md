# Retrieval service template

A small retrieval service to start from. It stores documents in Postgres and finds the
ones that fit a query in three ways: vector search, search by words with BM25, and a
hybrid of the two. A search can be limited by a filter on the documents' metadata.

Two guards remove a result that does not hold a number or a name the query asks for, or
rank it after the results that do. An
embedding model places "15 inch" and "16 inch" close together, so a search for a 15
inch monitor would otherwise return 16 inch ones.

It is a template, not a finished product. It builds the least that makes the service
work, puts each part that differs between uses behind a swap point, and lists what it
leaves out and where each would attach.

The code is general: it knows documents, text and metadata, and nothing about any one
kind of document. The example is [WANDS](https://github.com/wayfair/WANDS), a public
data set of furniture search queries, and an evaluation compares the three ways of
searching on it.

## Status

The service runs: "Starting the server" in `docs/spec/retrieval-service.md` gives the
command. The example and the evaluation are built, and `docs/spec/evaluation.md` gives
their commands. "What is built" in `docs/SPEC.md` lists the parts that exist, and
`docs/work/build-the-retrieval-service.md` holds the build steps. This README does not
yet hold the steps that load documents and run the evaluation.

## How it works

A write embeds each document's text, counts its words, and stores both with the text
and the metadata in one transaction. A search reads the numbers and names in the query,
runs the way of searching the request names, removes or ranks lower the results the guards refuse, and
returns the first k.

![The path of a write and of a search through the service](docs/images/architecture.svg)

Each step is described in `docs/SPEC.md`, and the tables, the endpoints and the rules
in `docs/spec/retrieval-service.md`.

## Swap points

A swap point is a part with one built implementation that someone starting from the
template is likely to replace.

| Swap point | What is built |
|---|---|
| The embedder | `bge-small-en-v1.5`, run locally through fastembed |
| The name tagger | GLiNER small, installed as an optional extra |
| The document store | Postgres with pgvector |
| The data set | WANDS, with a mini set in the repo |

What the template leaves out, such as an approximate vector index and splitting long
documents into pieces, is listed with where each would attach in the
["Not built" table of `docs/SPEC.md`](docs/SPEC.md#not-built-and-where-each-attaches).

## Files

| File | What it holds |
|---|---|
| `AGENTS.md` | How to work in this repo |
| `docs/SPEC.md` | How the service works, what is built and what is not |
| `docs/spec/retrieval-service.md` | The tables, the searches, the guards, the endpoints and the rules the tests check |
| `docs/spec/evaluation.md` | The metrics, the comparison and the WANDS example |
| `docs/DECISIONS.md` | What was chosen and what was turned down |
| `docs/TECH_STACK.md` | The main technology choices |
| `docs/work/build-the-retrieval-service.md` | The build steps |
| `.env.example` | The names of the two environment variables the service reads |
| `CHANGELOG.md` | What changed in each version |
| `LICENSE` | The MIT license |
