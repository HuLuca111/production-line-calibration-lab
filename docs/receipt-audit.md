# What time did a manufacturing observation reach the client?

The St.Gallen recordings provide sensor timestamps. To obtain an independent receipt clock, we polled the MTConnect Institute's public Mazak demonstration agent 24 times over 54.38 seconds. Each HTTP response was stamped locally as soon as its entire body was read, before parsing. The archived extract contains 360 numeric/status observations across 15 retained data items. It excludes program text. The collector made real requests to the public endpoint; the underlying shop-floor state and the operator's own MES receipt clock were not independently verified. [Operator's demonstration](https://www.mtconnect.org/playground.html) · [Public endpoint](https://demo.mtconnect.org/Mazak/current) · [Frozen capture](../data/mtconnect/capture.json)

| Clock or count | What the collected series shows |
|---|---|
| Local elapsed request time | Median 359 ms, P90 391 ms, over 24 responses. Both ends use one monotonic client clock. This includes the request, server work and download. |
| First-seen changes | After each item's initial reading, 189 different sequences appeared for the first time. Another 156 appearances repeated a sequence. Polling current values can skip intermediate changes; sequence gaps cannot count lost packets. |
| Apparent age of changed observations | Local receipt minus source event time was negative in 139/189 cases. The median was −0.237 s. These signed differences expose clock disagreement; they cannot measure one-way transport. |
| Response creation | All 24 agent creation stamps were ahead of local receipt. If each document was created between request and receipt, one constant agent-minus-client clock offset compatible with all polls lies between +0.608 and +0.941 s. This bound concerns the response agent. An individual device may have a third clock. |

A decision on the **collector's** time axis can read any payload already received, even if an unsynchronized device puts a later timestamp on it. The offline read picks the highest eligible agent sequence for each item within the currently known instance. A device-clock rollback therefore keeps the newer delivered report visible. An optional source-clock cutoff supports a separate retrospective question. A restarted agent starts a fresh sequence namespace. A duplicate carries no additional observation, and conflicting payloads for a previously visible identity raise an error.

```sh
uv run --locked python -m line_calibration.receipt_audit analyze --out results/receipts/summary.json
uv run --locked python -m line_calibration.receipt_audit analyze --as-of 2026-11-29T02:05:58.565597Z --out results/receipts/first-read.json
uv run --locked python -m line_calibration.receipt_audit capture --polls 24 --interval 2 --out results/receipts/new-capture.json
```

The first two commands use the committed capture offline. The third performs a new measurement and will produce different values. Each poll keeps its request and receipt clocks, the response creation and HTTP Date, body length and SHA-256 plus the selected observation facts. A plant deployment would place the same receipt boundary at its actual collector and document the synchronization of device and receiver clocks. Those data would be needed to estimate physical reporting delays. [Computed summary](evidence/receipts/summary.json) · [MTConnect observation and header definitions](https://docs.mtconnect.org/MBSD_MTConnect_Part_1_2-5-0.pdf)
