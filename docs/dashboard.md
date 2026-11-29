# Production shift review

Compare simulated layouts, identify the lowest-output hour and trace its events in the same shift. Download the self-contained [browser dashboard](evidence/dashboard/dashboard.html) and open it locally. In Power BI Desktop open [Operations.pbip](../powerbi/Operations.pbip) from a clone with both adjacent project folders, then select **Refresh** to load the embedded data. Select a shift, then an hourly bar. The event table contains the representative job path for that hour.

![Simulated shift 1000 with station states and job 428](figures/shift-dashboard.png)

### A shift you can audit

In baseline shift 1000 the line delivers 275 jobs in six hours (45.83/h). M2 spends 100% of the window processing, M1 is blocked 26.72% and M3 is starved 14.09%. The first minimum-output hour is [480, 540), with 45 departures. Job 428 starts on M1 at 479.3778, finishes at 480.1921 and transfers at 480.2908 after waiting for downstream space. Its final departure is at 486.4404. The paired M2 change adds 6.67 parts/h in this shift. The larger buffer adds 0.00 parts/h and increases shift P90 by 2.78 minutes. Run-to-run uncertainty is reported in the [paired engineering brief](operations-brief.md).

Across the 24 matched seeds per layout, the baseline averages 43.51 parts/h, 5.94 jobs of WIP and a shift P90 of 9.50 minutes. The larger buffer gives 43.51 parts/h, 7.94 jobs and 12.45 minutes. The M2 improvement gives 50.44 parts/h, 6.51 jobs and 9.15 minutes. Test a reduction in M2 cycle time first. Cycle-time measurements, floor space and implementation cost would be needed for a physical investment decision.

### Metric definitions

| Metric | Calculation in the shift window [360, 720) minutes |
|---|---|
| Throughput | Count final departures divided by six hours. Hourly bars count exits in disjoint one-hour bins. |
| P90 job flow | Nearest-rank 90th percentile of M3 departure time minus M1 start, among jobs departing inside the window. Earlier starts stay in the cohort. A window without departures has no percentile. |
| Mean WIP | Sum the overlap of every job's M1-start-to-M3-exit interval with the window; divide job-minutes by elapsed minutes. Include jobs already present and those still inside at the end. |
| Processing, blocked, starved | Divide actual processing minutes, time from processing completion to successful transfer, and remaining idle minutes by elapsed minutes per machine. All intervals are clipped to the window. Idle means starved in this infinite-input model with no failures, breaks or setups. |
| Simulated finish-log coverage | Number of station finishes in the window with finish time + imposed 30 minutes strictly before window end, divided by all in-window station finishes. Shift 1000 baseline gives 757/824 (91.87%). A zero denominator gives an undefined rate. |
| Physical hourly coverage | Separate external bottling replay, 209 recorded target hours / 3,192 chronological test hours. Its measured calendar coverage and the model's assumed log delay have different denominators. [External replay](empirical-validation.md) |

### From the chart to SQL

Generate the database with `uv run --locked python -m line_calibration operations --profile full --out results/operations`. Open `results/operations/operations.sqlite3` in SQLite. The two saved queries can be run independently. Join their results by scenario and seed; the station query has three rows per shift. The packaged browser example contains the complete trace of the lowest-numbered job that blocked in the selected hour, or a departing job if none blocked. The database preserves every raw event, including events outside the displayed hour needed to reconstruct that job's path. The sequence column breaks ties at the same simulated time. [Base KPI SQL](../src/line_calibration/operations_kpis.sql) · [WIP, station and log SQL](../src/line_calibration/dashboard_kpis.sql) · [All 72 shift rows](evidence/dashboard/shift-metrics.csv)

```sql
SELECT COUNT(*) AS final_departures
FROM events
WHERE scenario = 'baseline' AND seed = 1000 AND kind = 'departure'
  AND event_time >= 480 AND event_time < 540;

SELECT seq, event_time, station + 1 AS machine, job_id, kind
FROM events
WHERE scenario = 'baseline' AND seed = 1000 AND job_id = 428
ORDER BY seq;
```

### Rebuild the Power BI project

```sh
uv run --locked python scripts/build_powerbi.py --database results/operations/operations.sqlite3 --out powerbi
```

The native project contains one PBIR page and an import-mode semantic model. Refresh reads the embedded snapshot. Regenerate the project after changing the SQL or simulation. Microsoft's Tabular Object Model loaded the three tables, the output measure and the Shift → Hour → Trace relationships. The report files passed Microsoft's JSON schemas, and the embedded data reconciled with the exported SQL and browser tables. [Microsoft PBIR format](https://learn.microsoft.com/en-us/power-bi/developer/projects/projects-report)

In the installed 64-bit Power BI Desktop 2.160.1151.0, **Refresh** loaded all 72 shifts, 432 hourly counts and 4,335 trace rows. Selecting baseline shift 1000 displayed 45.83 parts/hour. Selecting the bar starting at minute 480 displayed the ten events for job 428. The browser dashboard was also tested in Edge. [Native refresh and interaction evidence](native-powerbi-validation.md)

If a manually extracted Desktop runtime reports that `Microsoft.PowerBI.OleDb` is unregistered, open the project with an officially installed copy of Power BI Desktop. In this validation the signed installer registered the missing provider; the same project then refreshed successfully. [Microsoft installation instructions](https://learn.microsoft.com/en-us/power-bi/fundamentals/desktop-get-the-desktop)
