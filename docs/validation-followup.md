# Which uncertainties can public production data resolve?

The earlier study selected a bottleneck intervention under delayed information. Three questions matter before transferring it to a plant: what arrived before the decision, whether the operations belong to the same run, and whether faster service produced acceptable parts. Each data source below answers a different question. None is used to supply missing fields for another plant.

| Question | Directly observed evidence | Remaining boundary |
|---|---|---|
| When can a decision read the observation? | A collector made 24 requests to the public MTConnect Mazak agent. Median elapsed request time was 359 ms. The service's response clock was ahead of the client clock in every poll. | Receipt at this client is measured. Computing one-way factory latency also needs synchronized clocks at the actual source and plant receiver. [Timestamp audit](receipt-audit.md) |
| Can physical production operations be joined? | Nine chess-piece runs have nine distinct root process UUIDs and 56 exact links to child instances. Every run carried the same QR value. | The UUID supports run-level joining. QR alone would collapse nine real runs into one. A dispatch completion does not establish a physical machining finish. [Source-linked replay](keyed-replay.md) |
| Can a controller follow a numbered item across stations? | In one NIST baseline, each of 60 pre-numbered cards has one PLC row linking 14 ordered events from addition to removal. | The part number is unique within this capture. The completion flag records process completion. Cross-run serial identity and inspection outcomes are unobserved. [Numbered-card audit](part-serials.md) |
| Does turning up feed deliver useful output? | In 18 physical milling trials, 14 completed and 10 passed visual inspection. With a worn tool at 4 bar, the completed high-feed attempt had fewer recorded layer samples than the low-feed attempt and still failed inspection; another high-feed attempt stopped early. | Cells contain one or two attempts. The study gives observed outcomes and denominators; estimating plant-wide throughput or investment payback needs more runs and measured costs. [Matched CNC settings](cnc-outcomes.md) |
| Which stream deserves the more expensive connection? | A prespecified independent experiment compares the expected value of actions chosen from timely machine states versus timely station completions. Four updates are purchased either way. Dividing the paired utility difference by four gives the break-even premium per update. | The premium is expressed in finished-part equivalents. Actual equipment, integration and maintenance prices are local inputs. [Confirmatory design and results](channel-value.md) |
| Does final output suffice to choose an action? | Training the same ridge recipe on earlier simulated futures improves the sink policy's utility by 2.77 part-equivalents under gradual drift and reduces it by 1.60 on a stable line. Learned station policies still outperform learned sink policies in the four tested scenarios. | The holdout has 32 histories per scenario. The training labels come from the same simulator families, and the history available to the learned estimator differs from the original latest-packet fit. [Estimator comparison](estimator-check.md) |

### Reproduce the evidence

From the repository root, with the locked environment installed:

```sh
uv run --locked python -m line_calibration.receipt_audit analyze --out results/receipts/summary.json
uv run --locked python -m line_calibration.keyed_replay --out results/keyed
uv run --locked python -m line_calibration.cnc_outcomes analyze --out results/cnc-outcomes.json
uv run --locked python scripts/verify_part_serials.py --output results/numbered-card-audit.json
uv run --locked python -m line_calibration.channel_value --profile full --out results/channel-value
uv run --locked python -m line_calibration.estimator_check --profile full --out results/estimator-check
```

The first four commands replay archived evidence offline. The last two use frozen seeds. The complete portfolio runner includes all six. The installed Power BI Desktop refreshed the 72 shifts, 432 hourly counts and 4,335 event rows. Filtering baseline / 1000 to the hour starting at minute 480 exposed the ten source events for job 428. [Dashboard](dashboard.md) · [Native verification](native-powerbi-validation.md)

A separate checkout with its own locked Python environment reproduced all eight full channel-value artifacts and all twelve full estimator-check artifacts, including the per-action draws, choices and numerical intervals. The comparison normalized line endings and excluded execution timestamps and elapsed runtime. The quick portfolio command completed twice using the same output folder. Re-extracting the 18 CNC trials from the pinned archive produced the committed run table byte for byte.
