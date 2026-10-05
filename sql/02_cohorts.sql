-- Thin-file cohorts, and the evidence for where the line goes.
--
-- PRIMARY   thin = no rows at all in bureau.csv
-- SECONDARY thin = at most 2 rows, the bottom quartile of those who have any
--
-- The primary definition is not a guess. External-score availability collapses
-- at exactly zero bureau records and recovers immediately at one, so the line
-- is drawn where the data already breaks. This query is the evidence for that
-- claim, and every later result is reported under both definitions so a finding
-- that depends on the cut is visible as such.

WITH n AS (
    SELECT SK_ID_CURR, count(*) AS k
    FROM read_parquet('data/interim/bureau.parquet')
    GROUP BY SK_ID_CURR
),
j AS (
    SELECT
        a.TARGET,
        a.EXT_SOURCE_1, a.EXT_SOURCE_2, a.EXT_SOURCE_3,
        coalesce(n.k, 0) AS k
    FROM read_parquet('data/interim/application_train.parquet') a
    LEFT JOIN n USING (SK_ID_CURR)
)
SELECT
    CASE WHEN k >= 6 THEN '6 or more' ELSE k::VARCHAR END  AS bureau_records,
    count(*)                                               AS applicants,
    round(100.0 * count(*) / sum(count(*)) OVER (), 1)     AS pct_of_book,
    round(100.0 * avg(TARGET), 2)                          AS default_rate_pct,
    round(100.0 * avg((EXT_SOURCE_1 IS NULL)::INT), 1)     AS ext1_missing_pct,
    round(100.0 * avg((EXT_SOURCE_2 IS NULL)::INT), 1)     AS ext2_missing_pct,
    round(100.0 * avg((EXT_SOURCE_3 IS NULL)::INT), 1)     AS ext3_missing_pct
FROM j
GROUP BY CASE WHEN k >= 6 THEN '6 or more' ELSE k::VARCHAR END,
         least(k, 6)
ORDER BY least(k, 6);
