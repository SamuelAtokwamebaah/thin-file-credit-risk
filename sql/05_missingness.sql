-- Missingness across all 122 columns, worst first.
--
-- Two things to watch for. A column missing for most of the book may still be
-- usable, because in a weight-of-evidence scorecard "missing" is a bin like any
-- other and can carry real signal. What matters more is whether a column is
-- missing UNEVENLY between the cohorts, which is the question 01 asks of the
-- external scores specifically.

SELECT
    column_name,
    column_type,
    round(null_percentage, 1) AS null_pct
FROM (SUMMARIZE SELECT * FROM read_parquet('data/interim/application_train.parquet'))
WHERE null_percentage > 0
ORDER BY null_percentage DESC, column_name;
