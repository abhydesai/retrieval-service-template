# Evaluation

How the three ways of searching are compared on a data set with graded labels, and the
WANDS example the comparison is run on.

## What it measures

A data set gives documents, queries and labels. A label says how well one document fits
one query, as a grade: 2, 1 or 0.

The evaluation loads the documents into a collection, runs every query through vector
search, search by words and hybrid search, takes the first 10 results of each, and
scores them against the labels. It runs in process, through the service object, with no
server started. It needs Postgres running and the embedding model.

The collection is the evaluation's own. A collection of its name is deleted before the
load, so that the scores are of the data set's documents and of no others.

| Metric | What it is |
|---|---|
| NDCG at 10 | The discounted gain of the 10 results, divided by the gain of the best possible 10 for that query. A result's gain is its grade, discounted by log2 of its rank plus 1 |
| Precision at 10 | The number of the 10 results with grade 2 or 1, divided by 10 |
| Labelled share | The number of the 10 results that have any label for the query, divided by 10 |

- A result with no label for the query counts as grade 0. The labelled share shows how
  much of each score rests on that.
- A search that returns fewer than 10 results is still divided by 10.
- A query with no label of grade 2 or 1 is left out of the means and counted, because
  no ranking can score above 0 on it.
- Recall at 10 is not reported. A query in the example can have thousands of fitting
  documents, so the best possible 10 would still score near zero.

## What it reports

- A table with one row per way of searching: the mean of each metric over the queries,
  the number of queries in the mean and the number left out.
- For each pair of ways, the difference of their mean NDCG at 10 with a 95% range. The
  range comes from resampling the queries with replacement 1,000 times with a fixed
  seed, taking both ways' scores for the same resampled queries each time. A range that
  holds 0 means the data does not separate the two ways.
- For the queries in which the number guard read a number, the same table with the
  guard set to `remove`, to `rank_first` and to `off`. The same for the queries with a
  tagged name, when a name tagger is installed.

The first two tables are run with the guards as the service's settings give them,
which is `off` with the example settings. In the table of one guard's settings, the
other guard stays as the settings give it. The report is text: Markdown tables under
plain headings.

## Modules

| Module | What it holds | Needs the database |
|---|---|---|
| `evaluation/ranking_metrics.py` | NDCG, precision and the labelled share of one ranking | No |
| `evaluation/resample_queries.py` | The range on a difference of two means | No |
| `evaluation/run_evaluation.py` | Loading a data set, running the queries and building the report | Yes |
| `evaluation/render_report.py` | The report as text | No |

These hold nothing from any one data set. A data set reaches them through a reader that
gives documents, queries and grades.

## The WANDS example

[WANDS](https://github.com/wayfair/WANDS) is a public data set of furniture search
queries from Wayfair, under the MIT license. The download pins commit `3b74dcf`.

| | Full set | Mini set in the repo |
|---|---|---|
| Queries | 480 | 30 |
| Labels | 233,448 | 1,113 |
| Products | 42,994 | 1,093 |

The full set labels some pairs of a query and a product twice. The reader keeps the
later label of such a pair, so the full set's 233,448 labels give fewer grades.

| In the full set | Count |
|---|---|
| Labels that repeat a pair of a query and a product | 1,575 |
| Pairs with two different labels | 14 |
| Products with an attribute key more than once, after the empty pairs are dropped | 29,550 |

The count of 32,184 such products in `docs/DECISIONS.md` was made before the empty
pairs were dropped, and also counts a product whose only repeated key is the empty one.

The reader is in `wands_example/`, outside the package, and the package never imports
it.

- A product becomes one document, with the product's id as its id. Its text is the
  name, the class, the category path and the description, each on a line of its own,
  with the attributes appended at the end, one `key: value` per line. A part that is
  empty is left out.
- The attributes are also its metadata, one key per attribute. A key that appears more
  than once keeps its values as a list. A pair with an empty key or an empty value is
  dropped.
- The labels Exact, Partial and Irrelevant become the grades 2, 1 and 0.

The mini set is in `data/wands-mini/`, in the three files of the full set and in their
form, with the data set's `LICENSE` file beside them. It holds the first 30 queries, and
for each query at most 15 products of each label, in the order of the labels' file. `uv
run python -m wands_example.write_mini_set` writes it from a downloaded full set. Its
scores show that the run works. They cannot be compared with scores on the full set,
because most of each query's products are left out.

`uv run python -m wands_example.load` fills a running server with the example. It
reads the products through the reader, creates a collection, and sends the documents
to `POST /collections/{name}/documents` in batches of 1,000, the limit of one upsert.
It loads the mini set, or the full set when given its folder. The server is the one
at `http://127.0.0.1:8000` and the collection is `wands`, unless `--server` and
`--collection` name others. When the collection exists it is used as it is, so a
second run replaces the same documents. The package has no loading command of its
own, because reading files of one format belongs to the example.

`uv run python -m wands_example.evaluate` runs the evaluation on the example and
prints the report, with the seconds the load and the queries took. It needs Postgres
running and the two environment variables of the server. It evaluates the mini set, or
the full set when given its folder, in the collection `wands-evaluation`, unless
`--collection` names another. A collection of that name is deleted before the load, so
the option must not name a collection whose documents are to be kept, such as the
`wands` collection of the load command.

`uv run python -m wands_example.download` downloads the full set into the folder
`wands-data` beside the repo. The run on the full set is done by hand and its report
is recorded in the README. It is not part of the tests. A few minutes into the load
of that run the process held about 7 GB of memory. Its peak was not measured.

| File in `wands_example/` | What it holds |
|---|---|
| `read_wands.py` | The reader: the documents, the queries and the grades of a folder |
| `download.py` | The download of the full set |
| `write_mini_set.py` | The writing of the mini set from the full set |
| `load.py` | The command that fills a running server |
| `evaluate.py` | The command that runs the evaluation and prints the report |

## Rules

| Rule | Needs the database |
|---|---|
| 31. NDCG at 10 of a ranking equals a value worked by hand, with a result that has no label counted as 0 | No |
| 32. NDCG at 10 is 1 for the best possible order and 0 when no result has a grade above 0 | No |
| 33. Precision at 10 and the labelled share are divided by 10 when fewer than 10 results are returned | No |
| 34. A query with no label of grade 2 or 1 is left out of every mean and is counted | No |
| 35. The range on a difference is the same on every run, and holds 0 when the two ways have the same scores | No |
| 36. The reader keeps a repeated attribute key as a list, and drops a pair with an empty key or value | No |
| 37. The reader appends the attributes after the description | No |
| 38. The evaluation on the mini set runs to the end and reports all three ways | Yes |
