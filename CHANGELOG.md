# Changelog

What changed in each version of the template, for someone who started from an earlier
one. Add an entry when a change is one a user of the template would notice.

A version is named by its date and is a git tag of the same name. A second version on
the same day adds a number, as in `2026-12-04.1`.

## Unreleased

## 2026-12-17

- Both guards default to `off`: `GuardSettings` and `retrieval.example.toml` gave
  `remove`. A project that relied on the old default sets `number_guard` and
  `name_guard` to `remove` in its settings file, or sends them in a request. The
  README's report of the run on the full WANDS set is from a run with the new default.
- `POST /collections/{name}/documents/delete` takes `{"filter": {...}}` in place of
  `{"ids": [...]}`, and deletes every document that passes the filter. A store written
  for the `DocumentStore` interface needs the new method `delete_documents_by_filter`.
- An "At scale" section in `docs/SPEC.md`, with a short one in the README: what
  breaks first as the service grows, the sign of it, and where each fix attaches.
- A code of conduct, a contributing guide, a security policy, issue forms and a pull
  request template, from agent-repo-template 2026-12-06.1.

## 2026-12-05.1

- The review workflow, `.github/workflows/review-pull-requests.yaml`, is removed. A
  pull request is reviewed by hand before the merge, as `docs/agents/REVIEW.md`
  describes.

## 2026-12-05

The first version. It holds everything `docs/SPEC.md` describes:

- Added the HTTP endpoints: collections are created, listed and deleted, a batch of
  documents is upserted all or none, documents are deleted by id, and a collection is
  searched. `GET /healthz` says that the process answers.
- Added three ways of searching, which a request names: vector search by cosine,
  search by words with BM25, and a hybrid that joins the two rankings by reciprocal
  rank fusion.
- Added a metadata filter, applied before the cut to k. A stored value can be a list.
- Added the number guard and the name guard. Each is set to `remove`, `rank_first` or
  `off` in the settings, and a request can set it for itself. The reply says what the
  guards read and how many results each removed or ranked lower.
- Storage is Postgres with pgvector. `compose.yaml` starts one for the tests and the
  example.
- Added the swap points, each with one built implementation: the embedder
  (`bge-small-en-v1.5` through fastembed), the name tagger (GLiNER small, installed
  with `uv sync --extra ner`), the store and the data set.
- Added the settings file, with `retrieval.example.toml` and `.env.example` to copy.
- The service is a library with the HTTP layer over it, and can be used with no
  server.
- Added the evaluation, which compares the three ways of searching against graded
  labels with NDCG at 10 and precision at 10, and gives a range on each difference.
- Added the WANDS example, in `wands_example/`: a mini set in `data/wands-mini/`, and
  commands that load it into a running server, run the evaluation on it and download
  the full set.
- Added the README's sections on running the service, searching your own documents
  and running the evaluation, with the report of a run on the full WANDS set.
- Added `docs/agents/START.md`, the steps an agent follows once to make the service
  someone's own.
