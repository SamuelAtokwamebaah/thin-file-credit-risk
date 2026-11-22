# Getting the data

The analysis runs on **Home Credit Default Risk**, a Kaggle competition dataset.
It is not committed to this repository and it is not redistributable, so you
download it yourself. This takes about ten minutes, most of it waiting.

## Before anything else: accept the competition rules

**This is the step that catches people.** The API will refuse the download with a
403 until you have accepted the rules in a browser, and the error message does
not say so clearly.

1. Sign in at <https://www.kaggle.com>.
2. Go to <https://www.kaggle.com/c/home-credit-default-risk/rules>.
3. Click **I Understand and Accept**.

The competition closed in 2018. Accepting the rules now is still required for
access, and still permitted.

## Get an API token

1. Kaggle, top right, your avatar, then **Settings**.
2. Scroll to **API** and click **Create New Token**. A file called
   `kaggle.json` downloads.
3. Move it to `C:\Users\Samuel\.kaggle\kaggle.json`. Create the `.kaggle`
   folder if it is not there.

That file is a credential. It is gitignored here, but do not copy it into any
repository, and do not paste its contents anywhere.

## Install the client and download

```
pip install kaggle==2.2.4
kaggle competitions download -c home-credit-default-risk -p data/raw
```

Then extract the five files the project uses, leaving the zip in place:

```
cd data/raw
tar -xf home-credit-default-risk.zip application_train.csv application_test.csv bureau.csv previous_application.csv HomeCredit_columns_description.csv
```

`previous_application.csv` is the large one, and it is not optional.
`src/features.py` builds the Phase 6 in-house behaviour features from it, and
`src/to_parquet.py` stops the run if it is missing.

`tar` ships with Windows 11 and handles zip files, so there is nothing else to
install. Keep the zip: the optional files come out of it later without a second
download.

Then convert once to Parquet, which everything downstream reads:

```
python src/to_parquet.py
```

**If you would rather not use the CLI**, the same files download from
<https://www.kaggle.com/c/home-credit-default-risk/data> with the Download All
button. Unzip into `data/raw/`. The result is identical.

## Sizes, and why this matters on your machine

The download is roughly **700 MB zipped and about 2.7 GB unzipped**. Treat those
as approximate until the files are actually on disk; Phase 2 prints the real
sizes and row counts as its first output.

Two constraints on this machine, both measured rather than assumed:

- **Disk.** About 27 GB free. The pipeline extracts only the five files it
  uses, roughly 770 MB, and **keeps the 689 MB zip** so the optional files can
  be added later without downloading 688 MB again. Total cost on disk is about
  1.5 GB.
- **Memory.** 15.7 GB installed, and only about 2.4 GB free when I measured it,
  because Word and a browser were open. `application_train.csv` loaded naively
  with `pd.read_csv` takes roughly 1.5 to 2 GB, which would be uncomfortably
  close to that ceiling.

**So the pipeline does not load the CSVs naively.** On first run it converts each
file to Parquet once, with narrowed dtypes: `float64` down to `float32` where the
precision is not needed, repeated text columns to `category`, and integer flags
to `int8`. That typically cuts `application_train` to around 250 to 400 MB.

After that, DuckDB queries the Parquet files directly from disk and only
materialises the columns a query actually asks for, so the Phase 2 audit never
holds a whole table in memory at once. That is the main reason DuckDB is in this
project rather than a convenience.

Closing Word and your browser before the first run is still worth doing.

## Which files this project uses

| file | used in | why |
|---|---|---|
| `application_train.csv` | Phase 2 onward | the modelling table, one row per approved application, with the `TARGET` label |
| `application_test.csv` | Phase 5 | unlabelled, used only for the population stability index |
| `bureau.csv` | Phase 2 | one row per prior credit bureau record. This file alone defines thin-file against thick-file |
| `previous_application.csv` | Phase 6 | this lender's own history with the applicant, which a thin-file borrower can have even with no bureau record. The in-house behaviour features are built from it |
| `HomeCredit_columns_description.csv` | reference | the field dictionary |

The remaining files, `bureau_balance`, `POS_CASH_balance`,
`installments_payments` and `credit_card_balance`, are **not used by default**.
They are where most of the competition's accuracy gains came from, and adding
them is the obvious way to improve the score.

They are left out of the baseline on purpose. Each addition gets its own commit,
stating what it changed and by how much, so that an improvement can be attributed
to a specific feature rather than absorbed into a number that silently got
better. A model that is good for reasons nobody recorded is not a model anyone
can defend.
