-- Structural integrity. Every one of these should come back clean; the point of
-- running them is that "should" is not "does", and a join that silently doubles
-- rows is the kind of fault that survives all the way to a published number.

WITH train AS (SELECT * FROM read_parquet('data/interim/application_train.parquet')),
     test  AS (SELECT * FROM read_parquet('data/interim/application_test.parquet')),
     bur   AS (SELECT * FROM read_parquet('data/interim/bureau.parquet'))

SELECT 'train rows'                      AS check, count(*)::VARCHAR AS value,
       'expect 307,511'                  AS expected FROM train
UNION ALL
SELECT 'train unique applicant ids',     count(DISTINCT SK_ID_CURR)::VARCHAR,
       'must equal train rows'           FROM train
UNION ALL
SELECT 'test rows',                      count(*)::VARCHAR,
       'expect 48,744'                   FROM test
UNION ALL
SELECT 'test unique applicant ids',      count(DISTINCT SK_ID_CURR)::VARCHAR,
       'must equal test rows'            FROM test
UNION ALL
SELECT 'ids in both train and test',
       (SELECT count(*)::VARCHAR FROM (SELECT SK_ID_CURR FROM train
                                       INTERSECT SELECT SK_ID_CURR FROM test)),
       'must be 0, or the split leaks'
UNION ALL
SELECT 'target values seen',
       (SELECT string_agg(DISTINCT TARGET::VARCHAR, ', ') FROM train),
       'must be 0, 1 only'
UNION ALL
SELECT 'rows with null target',          count(*) FILTER (WHERE TARGET IS NULL)::VARCHAR,
       'must be 0'                       FROM train
UNION ALL
SELECT 'bureau rows',                    (SELECT count(*)::VARCHAR FROM bur),
       '1,716,428'
UNION ALL
SELECT 'bureau applicants not in train or test',
       (SELECT count(*)::VARCHAR FROM (
            SELECT DISTINCT SK_ID_CURR FROM bur
            EXCEPT SELECT SK_ID_CURR FROM train
            EXCEPT SELECT SK_ID_CURR FROM test)),
       'expect 0; any others are unexplained'
UNION ALL
SELECT 'train applicants with bureau history',
       (SELECT count(DISTINCT SK_ID_CURR)::VARCHAR FROM bur
        WHERE SK_ID_CURR IN (SELECT SK_ID_CURR FROM train)),
       'the thick-file cohort';
