-- The hinge of the whole project.
--
-- EXT_SOURCE_1/2/3 are normalised scores from outside credit bureaux. They were
-- the strongest predictors in the Kaggle competition by a wide margin. If they
-- are systematically absent for applicants with no bureau history, then a model
-- leaning on them is leaning on something that is not there for exactly the
-- people this project is about.
--
-- thin-file, primary definition: the applicant has no rows at all in bureau.csv.

WITH bureau_counts AS (
    SELECT SK_ID_CURR, count(*) AS n_bureau
    FROM read_parquet('data/interim/bureau.parquet')
    GROUP BY SK_ID_CURR
),
app AS (
    SELECT
        a.SK_ID_CURR,
        a.TARGET,
        coalesce(b.n_bureau, 0)                 AS n_bureau,
        coalesce(b.n_bureau, 0) = 0             AS thin_file,
        a.EXT_SOURCE_1 IS NULL                  AS miss_ext1,
        a.EXT_SOURCE_2 IS NULL                  AS miss_ext2,
        a.EXT_SOURCE_3 IS NULL                  AS miss_ext3,
        (a.EXT_SOURCE_1 IS NULL
         AND a.EXT_SOURCE_2 IS NULL
         AND a.EXT_SOURCE_3 IS NULL)            AS miss_all_three
    FROM read_parquet('data/interim/application_train.parquet') a
    LEFT JOIN bureau_counts b USING (SK_ID_CURR)
)
SELECT
    CASE WHEN thin_file THEN 'thin file (no bureau rows)'
         ELSE 'thick file' END                          AS cohort,
    count(*)                                            AS applicants,
    round(100.0 * count(*) / sum(count(*)) OVER (), 1)  AS pct_of_book,
    round(100.0 * avg(TARGET), 2)                       AS default_rate_pct,
    round(100.0 * avg(miss_ext1::INT), 1)               AS ext1_missing_pct,
    round(100.0 * avg(miss_ext2::INT), 1)               AS ext2_missing_pct,
    round(100.0 * avg(miss_ext3::INT), 1)               AS ext3_missing_pct,
    round(100.0 * avg(miss_all_three::INT), 1)          AS all_three_missing_pct
FROM app
GROUP BY thin_file
ORDER BY thin_file;
