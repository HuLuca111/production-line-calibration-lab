WITH run_counts AS (
    SELECT r.scenario, r.seed,
           COUNT(o.job_id) AS completed_jobs
    FROM runs AS r
    LEFT JOIN operations AS o
      ON o.scenario = r.scenario AND o.seed = r.seed
     AND o.station = 2
     AND o.finished_at >= r.observed_from
     AND o.finished_at < r.observed_until
    GROUP BY r.scenario, r.seed
),
window_flows AS (
    SELECT r.scenario, r.seed,
           o2.finished_at - o0.started_at AS flow_minutes
    FROM runs AS r
    JOIN operations AS o2
      ON o2.scenario = r.scenario AND o2.seed = r.seed
     AND o2.station = 2
     AND o2.finished_at >= r.observed_from
     AND o2.finished_at < r.observed_until
    JOIN operations AS o0
      ON o0.scenario = o2.scenario AND o0.seed = o2.seed
     AND o0.job_id = o2.job_id AND o0.station = 0
),
ranked_flows AS (
    SELECT scenario, seed, flow_minutes,
           ROW_NUMBER() OVER (
               PARTITION BY scenario, seed ORDER BY flow_minutes
           ) AS flow_rank,
           COUNT(*) OVER (PARTITION BY scenario, seed) AS flow_count
    FROM window_flows
),
p90 AS (
    SELECT scenario, seed, flow_minutes AS p90_flow_minutes
    FROM ranked_flows
    WHERE flow_rank = (9 * flow_count + 9) / 10
),
utilization AS (
    SELECT r.scenario, r.seed,
           SUM(CASE WHEN o.station = 0 THEN
               MAX(0.0, MIN(COALESCE(o.finished_at, r.observed_until), r.observed_until)
                         - MAX(o.started_at, r.observed_from)) ELSE 0.0 END)
               / (r.observed_until - r.observed_from) AS m1_utilization,
           SUM(CASE WHEN o.station = 1 THEN
               MAX(0.0, MIN(COALESCE(o.finished_at, r.observed_until), r.observed_until)
                         - MAX(o.started_at, r.observed_from)) ELSE 0.0 END)
               / (r.observed_until - r.observed_from) AS m2_utilization,
           SUM(CASE WHEN o.station = 2 THEN
               MAX(0.0, MIN(COALESCE(o.finished_at, r.observed_until), r.observed_until)
                         - MAX(o.started_at, r.observed_from)) ELSE 0.0 END)
               / (r.observed_until - r.observed_from) AS m3_utilization
    FROM runs AS r
    LEFT JOIN operations AS o
      ON o.scenario = r.scenario AND o.seed = r.seed
    GROUP BY r.scenario, r.seed
)
SELECT r.scenario, r.seed, c.completed_jobs,
       c.completed_jobs * 60.0 / (r.observed_until - r.observed_from) AS throughput_per_hour,
       p.p90_flow_minutes,
       u.m1_utilization AS m1_processing_utilization,
       u.m2_utilization AS m2_processing_utilization,
       u.m3_utilization AS m3_processing_utilization
FROM runs AS r
JOIN run_counts AS c USING (scenario, seed)
JOIN utilization AS u USING (scenario, seed)
LEFT JOIN p90 AS p USING (scenario, seed)
ORDER BY r.scenario, r.seed;
