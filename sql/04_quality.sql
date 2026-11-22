-- Data-quality faults that must be fixed before anything is fitted.
--
-- Each row is a fault found by running this query, not a fault someone warned
-- about. The last column says what Phase 3 does with it, because an audit that
-- lists problems without deciding anything just moves the decision later.

WITH app AS (SELECT * FROM read_parquet('data/interim/application_train.parquet'))

-- +1000 years of employment is a placeholder, and it is a perfect 1:1 match
-- with ORGANIZATION_TYPE = 'XNA'. Both mark the same 55,374 people, who are
-- pensioners and the unemployed. Left as a number it would tell the model that
-- these applicants have worked for a millennium.
SELECT 'DAYS_EMPLOYED = 365243 (a sentinel, not a duration)'     AS fault,
       count(*)                                                  AS rows_affected,
       round(100.0 * count(*) / (SELECT count(*) FROM app), 1)    AS pct_of_book,
       round(100.0 * avg(TARGET), 2)                             AS default_rate_pct,
       'null it, and keep a flag: these default LESS'            AS treatment
FROM app WHERE DAYS_EMPLOYED = 365243

UNION ALL
SELECT 'ORGANIZATION_TYPE = ''XNA''', count(*),
       round(100.0 * count(*) / (SELECT count(*) FROM app), 1),
       round(100.0 * avg(TARGET), 2),
       'same people as above; one flag covers both'
FROM app WHERE ORGANIZATION_TYPE = 'XNA'

UNION ALL
SELECT 'AMT_INCOME_TOTAL above the 99.9th percentile (900,000)', count(*),
       round(100.0 * count(*) / (SELECT count(*) FROM app), 1),
       round(100.0 * avg(TARGET), 2),
       'binning handles it; no row is dropped'
FROM app WHERE AMT_INCOME_TOTAL > 900000

UNION ALL
SELECT 'AMT_INCOME_TOTAL above 10,000,000 (max is 117,000,000)', count(*),
       round(100.0 * count(*) / (SELECT count(*) FROM app), 1),
       round(100.0 * avg(TARGET), 2),
       'almost certainly a reporting error, but kept and binned'
FROM app WHERE AMT_INCOME_TOTAL > 10000000

UNION ALL
SELECT 'CODE_GENDER = ''XNA''', count(*),
       round(100.0 * count(*) / (SELECT count(*) FROM app), 1),
       round(100.0 * avg(TARGET), 2),
       'too few to bin; folds into the largest category'
FROM app WHERE CODE_GENDER = 'XNA'

UNION ALL
SELECT 'NAME_FAMILY_STATUS = ''Unknown''', count(*),
       round(100.0 * count(*) / (SELECT count(*) FROM app), 1),
       round(100.0 * avg(TARGET), 2),
       'too few to bin; folds into the largest category'
FROM app WHERE NAME_FAMILY_STATUS = 'Unknown'

-- The tiebreaker is not decoration. The first two faults mark the SAME
-- 55,374 people, so their counts are equal and `rows_affected DESC`
-- alone leaves DuckDB free to return them in either order. Phase 11
-- caught it doing exactly that: the rebuild swapped the two rows, so
-- audit_metrics.json did not reproduce. An ORDER BY that does not
-- determine the order is not an ORDER BY. Entry 21 of
-- docs/verification.md.
ORDER BY rows_affected DESC, fault;
