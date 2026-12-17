# Default the guards to off

Status: planned

## What and why

The number guard and the name guard default to `remove`. They are rules of a product
search, and the service is meant for any documents. A pipeline that answers questions
from a handbook had to send both guards as `off`, because the number guard removed the
passage that answered a question holding a number.

The user agreed on 2026-12-17 that both guards default to `off`. The guards stay in
the service, and a caller that wants one turns it on. This changes the default in the
2026-12-05 entries on the guards in `docs/DECISIONS.md`; the three values `remove`,
`rank_first` and `off` stay as they are.

This work also covers a second proposal the user agreed to on 2026-12-17: the
evaluation's main table compares the three ways of searching with both guards off. The
table is run with the guards as the settings give them, so the new default gives it,
and step 3 of the plan runs it again.

## Spec

- `GuardSettings` gives `off` for `number_guard` and `name_guard` when nothing else is
  said.
- `retrieval.example.toml` gives `off` for both.
- A request can still set each guard to `remove`, `rank_first` or `off`, and the
  settings file can still give another default.
- The product example turns a guard on where it shows one: the README's search for a
  15 inch monitor gives `"number_guard": "remove"` in the request.
- The evaluation's tables of the ways of searching and of their differences are run
  with the guards as the settings give them, which is now `off`. The tables of one
  guard's settings give that guard's value in each request, as they do now.

## Plan

- [ ] 1. The default in `GuardSettings` and in `retrieval.example.toml`, with the
      tests that rest on the old default. Proof: `npm run check` passes, and a search
      with no guard in the request and none in the settings removes nothing.
- [ ] 2. `docs/spec/retrieval-service.md`, `docs/spec/evaluation.md` and the README's
      walk-through say `off` is the default, and the walk-through's request turns the
      number guard on.
- [ ] 3. The evaluation is run again on the full WANDS set, and the README's tables
      and the notes under them take the new numbers.
- [ ] 4. An entry in `docs/DECISIONS.md` that says how to read the 2026-12-05 entries,
      and an entry in `CHANGELOG.md`. Then this file is deleted with its row in the
      README's file table.

## Open questions

None.

## Notes for the next session

Nothing is built yet. Start at step 1.
