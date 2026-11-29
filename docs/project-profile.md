# Manufacturing simulation and production analytics

**Portfolio summary.** A reproducible Python project that uses a three-station
production model, SQL KPIs and timestamped data to study how late records
affect forecasts and capacity decisions. [Working paper](working-paper.pdf)

## CV entry in English

**Manufacturing Simulation and Decision Analytics** | Python, SimPy, SQL, SQLite, Power BI, SciPy, GitHub Actions

- Built a finite-buffer production simulation and SQLite event pipeline to compare throughput, P90 part flow time and station utilization. In 24 paired simulated shifts, shortening bottleneck processing increased throughput by 6.93 parts/hour.
- Designed and replicated an experiment on delayed operation logs. Across 32 independent holdout shifts, a 30-minute delay increased early forecast MAE by 0.88 parts per forecast (95% CI 0.70 to 1.06).
- Evaluated simple hourly forecasting baselines on a public bottling production series, preserving missing hours and using a chronological split with 209 observed test targets.

For a research application, lead with the subsequent decision experiment. Compared three telemetry streams and three capacity actions over 320 simulated histories, evaluating each action against 128 matched future draws per history. With gradual drift, timely station completions reduced mean decision loss by 3.85 part-equivalents versus timely sink counts (paired 95% CI 3.45–4.25). For an operations application, lead with the shift dashboard, drill from the six-hour output to a blocked job, then explain the matched layout comparison. [Decision results](evidence/decision-full/report.md) · [Power BI and SQL case](dashboard.md) · [Physical station replay](physical-replay.md)

## Interview example

In the follow-up, a learned final-output estimator gained 2.77 part-equivalents over its original rule under gradual drift but lost 1.60 on a stable line. Timely station observations still improved decisions under the same learned recipe. For an interview, show one held-out shift, the packets that reached each estimator by minute 160 and the realized utility of its chosen action. The accompanying public-data audits trace separate questions about client receipt clocks, numbered items and inspected output. [Estimator study](estimator-check.md) · [Source audits](validation-followup.md)

An upstream buffer addition left throughput unchanged in all 24 simulation
pairs and increased mean shift P90 flow time by 2.95 minutes. M2 was already
processing for 99.9% of the observation window. Shortening M2 processing
increased simulated throughput. There was a second question for the engineer:
would a forecast using late records recognize the value of that improvement?
At minute 390 its predicted half-hour gain fell from 2.80 parts with immediate
records to 0.47 with delayed records. The realized average in paired simulated
futures was 2.71 parts. [Operations brief](operations-brief.md) ·
[Paired intervention results](evidence/action-validation/summary.json)

## 中文项目表述

用 Python、SimPy 和 SQLite 建立有限缓冲产线和可复跑的 KPI 分析流程，比较缓冲扩容与瓶颈提速。通过独立模拟班次和配对置信区间，量化完工记录晚到对短期产量预测与改善收益估计的影响，并用公开灌装线数据检验简单预测基线。产量改善数字来自模拟，工业数据结果按实际记录覆盖范围报告。
