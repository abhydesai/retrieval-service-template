# Starting your own retrieval service from this template

Follow these steps once, in order, in a repo that was started from
`retrieval-service-template`. The last step deletes this file. In the template's own
repo, skip this file.

Change no code until step 3 is agreed. Ask the questions a few at a time and wait for
the answers.

## 1. Ask about the use

- What the documents are, where they come from, about how many there are, and how
  often they change.
- How long a document's text is. The embedding model reads the start of a text up to
  its limit and ignores the rest.
- What metadata a document has, and which of it a search is limited by.
- Who sends the queries, a person or another system, and what a query looks like.
- What a wrong result is. Whether a result with another number than the query's, or
  from another name than the query's, is wrong or only less good.
- Whether the queries and the documents are in English.
- Whether there are queries with labelled results to evaluate on.
- The project's name, as it is written in a title, and whether the repo is public or
  private.
- Where the service runs, and where its Postgres is.
- How a change reaches `main` and whether `ai-code-review` reviews each change, as
  `docs/agents/REVIEW.md` describes.

## 2. Run the example as it is

Follow "Run it" and "Run the evaluation" in `README.md`, on the mini set. Show the
person the reply to a search and the report the evaluation prints. This shows the
person what they start from: the three ways of searching, the guards' part of a reply,
and the tables of a report.

Go on when a search has returned results and the evaluation has printed its report.
If Docker is not installed or the embedding model cannot be downloaded, say so to the
person and take the reason to step 3 as one of the answers.

## 3. Agree what changes

Compare the answers with what is built. `docs/SPEC.md` lists what is built and, under
"Not built, and where each attaches", what is left out. The table below covers the
common cases.

| The answer | What it needs |
|---|---|
| The documents are in files of the person's own format | A reader like `wands_example/read_wands.py` that gives documents, and a load command like `wands_example/load.py` |
| The documents are longer than the embedding model reads | Splitting in the caller before the upsert, each piece sent as its own document with the parent's id in its metadata |
| Another embedding model, or one called over a network | A new class that implements `Embedder`, named in `start_server.py`. A collection made with another model is refused, so the documents are loaded again |
| The queries or the documents are not in English | Another embedding model, and a look at `split_into_words`, which has no stemming |
| The queries hold quantities in units the example does not list | The unit words in the settings file. No code changes |
| A result with another number is only less good | `number_guard = "rank_first"` or `"off"` in the settings file |
| The queries hold names, such as brands | The extra `ner`, and the labels of the name tagger in the settings file |
| The names are known in advance | A new class that implements `NameTagger` over the list of names |
| A search is limited by a range, or by one of several values | A change to the function that turns a filter into query conditions |
| More documents than a search over every vector serves in time | An index made per collection in the store |
| There are queries with labelled results | A reader that gives documents, queries and grades, and a command like `wands_example/evaluate.py` |
| There are no labelled queries | The evaluation stays unused until there are. The example and its mini set can be deleted |
| The service is called by several callers that must be told apart | Middleware where the app is created |

Show the person the list of what their answers need, in the order you would build it,
and say what stays as it is. Wait for the person to agree to the list. "Swap points" in
`docs/spec/retrieval-service.md` says what each replacement must hold.

## 4. Make the repo the person's own

- `README.md`: replace the title and the opening with the project's own name and use.
  Remove "Make it your own", "The report of a run on the full set" and the row for
  `docs/agents/START.md` in "Files". Rename "Change the template" to "Change the
  code". Rewrite "Run it" and "Run the evaluation" once the person's own documents
  load.
- `AGENTS.md`: replace the "Started from" line with "Started from
  [retrieval-service-template](https://github.com/abhydesai/retrieval-service-template),
  version" followed by the version in the template's `CHANGELOG.md`. Write the answers
  on the way of working under "Before the merge" and "Commits and pushes".
- `.github/workflows/review-pull-requests.yaml`: it runs `ai-code-review` on every pull
  request, and each run is paid. If the person uses that review, ask them to add
  `OPENROUTER_API_KEY` and `ANTHROPIC_API_KEY` to the repo's Actions secrets. If not,
  delete the workflow and `.ai-code-review.toml`, and in `README.md` their rows in
  "Files". In both cases, remove from `README.md` the paragraph on the inherited
  workflow under "Change the code".
- `docs/SPEC.md`: rewrite "What the app does" for this project. Keep the rest, and
  update it in each change that alters how the service works.
- `docs/DECISIONS.md`: keep it. Its entries say why the service works as it does. Add
  an entry for each choice made in step 3, with what was turned down.
- `docs/agents/IMPROVE.md`: remove any dated lines under "Mistakes seen once". They
  are from the template's own build.
- `docs/work/`: delete a file left from the template's own build.
- `CHANGELOG.md`: replace its entries with one line that names the template version the
  project started from.
- `pyproject.toml`: set `name`, `description` and `version`, then run `uv lock`. Set
  `name` in `package.json` too. The package folder `retrieval_service` keeps its name
  unless the person asks for another.
- `retrieval.example.toml`: copy it to the project's own settings file and set the
  guards and the unit words from the answers.
- `compose.yaml`: it is a local Postgres for the tests and the example. A deployment
  sets its own address in `RETRIEVAL_DATABASE_URL`.
- `wands_example/` and `data/wands-mini/`: keep them while the README's commands use
  them. When the person's own documents replace them, update "The WANDS example" and
  rules 36 to 38 in `docs/spec/evaluation.md` in the same change, and the paths in
  `.ai-code-review.toml`.
- `LICENSE`: it is the template's MIT license. Ask the person which license their
  project has. The MIT license asks that the template's copyright and permission notice
  stay with the code taken from it, so keep that notice in the repo under any choice.
  `data/wands-mini/LICENSE` is the data set's own and stays with its files.

Run `npm run check`.

## 5. Plan the first change and delete this file

If step 3 named anything to build, create the file for the first piece of work in
`docs/work/`, as `docs/work/README.md` describes. Then delete this file and the
"Starting your own retrieval service" section of `AGENTS.md`.

Ask the person to commit and push. Wait until the `check` job has passed on GitHub.
