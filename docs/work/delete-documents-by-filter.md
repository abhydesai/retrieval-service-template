# Delete documents by a metadata filter

Status: planned

## What and why

Documents are deleted by a list of ids only. A caller that stores one source document
as several pieces cannot remove them without knowing every id. A pipeline built on the
service works around it by deleting a fixed range of ids in a second request after the
upsert, which caps the number of pieces a source document can have.

The user agreed on 2026-12-17 that documents can be deleted by a metadata filter.

## Spec

- `POST /collections/{name}/documents/delete` takes `{"filter": {...}}` in place of
  `{"ids": [...]}`. A body gives one of the two: both, or neither, is refused.
- The filter is the one a search takes, under "The filter" in
  `docs/spec/retrieval-service.md`: a document passes when, for every key, its stored
  value equals the given value or is a list that holds it.
- Every document of the collection that passes is deleted in one transaction, however
  many pass. The limit on ids in one delete does not apply to a filter.
- An empty filter is refused, because it would pass every document. A collection is
  emptied by deleting it.
- The reply is `{"deleted": n}`, the number of documents deleted. A filter that no
  document passes gives 0.
- The collection's totals and the word counts follow, as after a delete by ids, so
  every BM25 score equals the score in a collection that never held the documents.
- `DocumentStore` gets the delete by filter as a method of its own.

## Plan

- [ ] 1. The store: the method on `DocumentStore` in `swap_points.py` and in
      `postgres_document_store.py`, with the conditions from `filter_conditions.py`.
      Proof: tests against Postgres that a delete by filter removes the documents
      that pass and no other, and that rules 18 and 19 hold after it.
- [ ] 2. The service and the HTTP layer: `retrieval_service.py` and `create_app.py`,
      with the refusals of both, of neither and of an empty filter. Proof: the
      endpoint called in process with each body.
- [ ] 3. `docs/spec/retrieval-service.md`, the feature table in `docs/SPEC.md` and the
      README say what the endpoint takes, with new rules for the tests of steps 1 and
      2. An entry in `docs/DECISIONS.md` and one in `CHANGELOG.md`. Then this file is
      deleted with its row in the README's file table.

## Open questions

None.

## Notes for the next session

Nothing is built yet. Start at step 1.
