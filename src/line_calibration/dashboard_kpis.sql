-- One row per synthetic shift. Join to operations_kpis.sql on scenario and seed.
WITH dwell AS (
    SELECT r.scenario, r.seed,
           SUM(MAX(0.0, MIN(COALESCE(sink.finished_at, r.observed_until), r.observed_until)
                        - MAX(entry.started_at, r.observed_from))) /
           (r.observed_until - r.observed_from) AS mean_wip
    FROM runs r JOIN operations entry USING (scenario, seed)
    LEFT JOIN operations sink ON sink.scenario = entry.scenario AND sink.seed = entry.seed
        AND sink.job_id = entry.job_id AND sink.station = 2
    WHERE entry.station = 0
    GROUP BY r.scenario, r.seed
), times AS (
    SELECT r.scenario, r.seed, o.station,
        SUM(MAX(0.0, MIN(COALESCE(o.finished_at,r.observed_until),r.observed_until)
                     - MAX(o.started_at,r.observed_from))) AS processing,
        SUM(CASE WHEN o.station < 2 AND o.finished_at IS NOT NULL THEN
            MAX(0.0, MIN(COALESCE(e.event_time,r.observed_until),r.observed_until)
                     - MAX(o.finished_at,r.observed_from)) ELSE 0 END) AS blocked,
        COUNT(CASE WHEN o.finished_at >= r.observed_from AND o.finished_at < r.observed_until THEN 1 END) AS expected,
        COUNT(CASE WHEN o.finished_at >= r.observed_from AND o.finished_at + 30 < r.observed_until THEN 1 END) AS received
    FROM runs r JOIN operations o USING (scenario, seed)
    LEFT JOIN events e ON e.scenario=o.scenario AND e.seed=o.seed AND e.station=o.station
        AND e.job_id=o.job_id AND e.kind='transfer'
    GROUP BY r.scenario,r.seed,o.station
)
SELECT r.scenario, r.seed, r.observed_from, r.observed_until, COALESCE(d.mean_wip,0) AS mean_wip,
       s.station, COALESCE(t.blocked,0)/(r.observed_until-r.observed_from) AS blocked_fraction,
       MAX(0.0,1-(COALESCE(t.processing,0)+COALESCE(t.blocked,0))/(r.observed_until-r.observed_from)) AS starved_fraction,
       COALESCE(t.expected,0) AS expected_logs, COALESCE(t.received,0) AS received_logs
FROM runs r CROSS JOIN (SELECT 0 AS station UNION ALL SELECT 1 UNION ALL SELECT 2) s
LEFT JOIN times t ON t.scenario=r.scenario AND t.seed=r.seed AND t.station=s.station
LEFT JOIN dwell d USING (scenario,seed)
ORDER BY r.scenario,r.seed,s.station;
