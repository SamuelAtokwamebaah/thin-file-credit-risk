-- Does the mitigation hypothesis have a premise?
--
-- Thin-file means no record at the credit BUREAU. It does not necessarily mean
-- no record at all. previous_application holds this lender's own history with
-- the same applicant, and a borrower invisible to the bureau may still have
-- borrowed here before.
--
-- If thin-file applicants have in-house history at a decent rate, there is a
-- real alternative signal to test. If they do not, the hypothesis is dead and
-- the mitigation test should say so rather than proceed.

WITH b AS (
    SELECT SK_ID_CURR, count(*) AS k
    FROM read_parquet('data/interim/bureau.parquet') GROUP BY SK_ID_CURR
),
p AS (
    SELECT SK_ID_CURR, count(*) AS k
    FROM read_parquet('data/interim/previous_application.parquet') GROUP BY SK_ID_CURR
),
j AS (
    SELECT
        a.TARGET,
        coalesce(b.k, 0) = 0  AS thin,
        coalesce(p.k, 0)      AS n_prev
    FROM read_parquet('data/interim/application_train.parquet') a
    LEFT JOIN b USING (SK_ID_CURR)
    LEFT JOIN p USING (SK_ID_CURR)
)
SELECT
    CASE WHEN thin THEN 'thin file (no bureau)' ELSE 'thick file' END AS cohort,
    count(*)                                        AS applicants,
    round(100.0 * avg((n_prev > 0)::INT), 1)        AS pct_with_in_house_history,
    round(avg(n_prev), 2)                           AS mean_prior_applications,
    median(n_prev)                                  AS median_prior_applications,
    round(100.0 * avg(TARGET), 2)                   AS default_rate_pct
FROM j
GROUP BY thin
ORDER BY thin;
