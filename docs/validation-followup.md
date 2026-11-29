# Which uncertainties can public production data resolve?

The earlier study selected a bottleneck intervention under delayed information. Three questions matter before transferring it to a plant: what arrived before the decision, whether the operations belong to the same run, and whether faster service produced acceptable parts. Each data source below answers a different question. None is used to supply missing fields for another plant.

| Question | Directly observed evidence | Remaining boundary |
|---|---|---|
| When can a decision read the observation? | A collector made 24 requests to the public MTConnect Mazak agent. Median elapsed request time was 359 ms. The service's response clock was ahead of the client clock in every poll. | Receipt at this client is measured. Computing one-way factory latency also needs synchronized clocks at the actual source and plant receiver. [Timestamp audit](receipt-audit.md) |
| Can physical production operations be joined? | Nine chess-piece runs have nine distinct root process UUIDs and 56 exact links to child instances. Every run carried the same QR value. | The UUID supports run-level joining. QR alone would collapse nine real runs into one. A dispatch completion does not establish a physical machining finish. [Source-linked replay](keyed-replay.md) |
| Does turning up feed deliver useful output? | In 18 physical milling trials, 14 completed and 10 passed visual inspection. With a worn tool at 4 bar, the completed high-feed attempt had fewer recorded layer samples than the low-feed attempt and still failed inspection; another high-feed attempt stopped early. | Cells contain one or two attempts. The study gives observed outcomes and denominators; estimating plant-wide throughput or investment payback needs more runs and measured costs. [Matched CNC settings](cnc-outcomes.md) |
| Which stream deserves the more expensive connection? | A prespecified independent experiment compares the expected value of actions chosen from timely machine states versus timely station completions. Four updates are purchased either way. Dividing the paired utility difference by four gives the break-even premium per update. | The premium is expressed in finished-part equivalents. Actual equipment, integration and maintenance prices are local inputs. [Confirmatory design and results](channel-value.md) |

### Reproduce the evidence

From the repository root, with the locked environment installed:

```sh
uv run --locked python -m line_calibration.receipt_audit analyze --out results/receipts/summary.json
uv run --locked python -m line_calibration.keyed_replay --out results/keyed
uv run --locked python -m line_calibration.cnc_outcomes analyze --out results/cnc-outcomes.json
uv run --locked python -m line_calibration.channel_value --profile full --out results/channel-value
```

The first three commands replay archived evidence offline. The fourth uses the frozen independent seeds. The complete portfolio runner includes these commands. To inspect the operations case interactively, use the [offline dashboard](dashboard.md). The native Power BI verification record identifies the checks that have been exercised on the desktop host. [Native verification](native-powerbi-validation.md)
