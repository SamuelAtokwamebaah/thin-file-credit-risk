-- Structural integrity. Every one of these should come back clean; the point of
-- running them is that "should" is not "does", and a join that silently doubles
-- rows is the kind of fault that survives all the way to a published number.

WITH train AS (SELECT * FROM read_parquet('data/interim/application_train.parquet')),
     test  AS (SELECT * FROM read_parquet('data/interim/application_test.parquet')),
     bur   AS (SELECT * FROM read_parquet('data/interim/bureau.parquet'))

SELECT 1 AS seq, 'train rows'                      AS check, count(*)::VARCHAR AS value,
       'expect 307,511'                  AS expected FROM train
UNION ALL
SELECT 2, 'train unique applicant ids',     count(DISTINCT SK_ID_CURR)::VARCHAR,
       'must equal train rows'           FROM train
UNION ALL
SELECT 3, 'test rows',                      count(*)::VARCHAR,
       'expect 48,744'                   FROM test
UNION ALL
SELECT 4, 'test unique applicant ids',      count(DISTINCT SK_ID_CURR)::VARCHAR,
       'must equal test rows'            FROM test
UNION ALL
SELECT 5, 'ids in both train and test',
       (SELECT count(*)::VARCHAR FROM (SELECT SK_ID_CURR FROM train
                                       INTERSECT SELECT SK_ID_CURR FROM test)),
       'must be 0, or the split leaks'
UNION ALL
SELECT 6, 'target values seen',
       -- ORDER BY inside the aggregate, because the order rows are
       -- concatenated in is no more fixed than the order they are
       -- returned in. Phase 11 saw this come back as '1, 0' against an
       -- expectation column reading 'must be 0, 1 only'.
       (SELECT string_agg(DISTINCT TARGET::VARCHAR, ', '
                          ORDER BY TARGET::VARCHAR) FROM train),
       'must be 0, 1 only'
UNION ALL
SELECT 7, 'rows with null target',          count(*) FILTER (WHERE TARGET IS NULL)::VARCHAR,
       'must be 0'                       FROM train
UNION ALL
SELECT 8, 'bureau rows',                    (SELECT count(*)::VARCHAR FROM bur),
       '1,716,428'
UNION ALL
SELECT 9, 'bureau applicants not in train or test',
       (SELECT count(*)::VARCHAR FROM (
            SELECT DISTINCT SK_ID_CURR FROM bur
            EXCEPT SELECT SK_ID_CURR FROM train
            EXCEPT SELECT SK_ID_CURR FROM test)),
       'expect 0; any others are unexplained'
UNION ALL
SELECT 10, 'train applicants with bureau history',
       (SELECT count(DISTINCT SK_ID_CURR)::VARCHAR FROM bur
        WHERE SK_ID_CURR IN (SELECT SK_ID_CURR FROM train)),
       'the thick-file cohort'

-- Ten rows joined by UNION ALL and, until Phase 11, no ORDER BY at all, so
-- the order was whatever the engine chose. It happened to be the written
-- order every time anyone looked, which is not the same as being fixed.
-- `seq` states the intended order; src/audit.py drops the column before
-- storing, so the published output is unchanged. Entry 21 of
-- docs/verification.md.
ORDER BY seq;
