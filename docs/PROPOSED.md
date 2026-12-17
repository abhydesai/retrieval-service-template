# Proposed

A dated list of what has been proposed for this repo and not yet agreed: a feature, a
fix or a change that someone raised and that may or may not be done.

## Keeping this list

- Add an entry when something is proposed and put off, so that it is not forgotten.
- Add new entries at the end.
- When the user agrees to a proposal, create its file in `docs/work/` and delete the
  entry here.
- When the user turns a proposal down, add an entry to `docs/DECISIONS.md` and delete
  the entry here.
- Before proposing something, search this file for an earlier entry on it.

## Entry format

```markdown
### YYYY-MM-DD: what is proposed, in one sentence

- Why: the reason, in a sentence or two.
```

## List

### 2026-12-17: both guards default to `off`, or move out of the service to sit beside the example

- Why: the number guard and the name guard are rules of a product search, and the
  service is meant for any documents. A pipeline that answers questions from a handbook
  had to send both as `off`, because the number guard removed the passage that answered
  a question holding a number. This would change the 2026-12-05 entries on the guards in
  `docs/DECISIONS.md`.

### 2026-12-17: the evaluation's main table compares the three ways of searching with both guards off

- Why: the tables are run with the guards as the settings give them, so the main table
  compares three guarded searches and not the three ways of searching. The guards'
  effect already has tables of its own.

### 2026-12-17: documents can be deleted by a metadata filter

- Why: a caller that stores one source document as several pieces cannot remove them
  without knowing every id. The RAG pipeline template works around it by deleting a
  fixed range of 1,000 ids, in a second request after the upsert.
