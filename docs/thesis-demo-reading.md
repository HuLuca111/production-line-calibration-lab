# Reading notes for a TU/e supervisor discussion

## Wang, Winter, Dang, and Dijkman (2026)

The authors propose a classifier to detect temporal deviations between a business process simulation and reality and relate them to input drivers such as arrival times, processing times, and resources. These notes use the abstract. TU/e marks the full text embargoed until 7 December 2026. [TU/e paper record](https://research.tue.nl/en/publications/detecting-andexplaining-temporal-behavioral-deviations-inbusiness/) · [DOI](https://doi.org/10.1007/978-3-032-27997-2_10)

The synthetic DES demo varies operation-log latency while supplying live line snapshots. It can help discuss how delayed processing-time evidence affects parameter calibration and forecast accuracy when the current line state is available. The paper's focus on diagnosing temporal deviations and their input drivers is relevant to interpreting such forecast differences.

**Which deviation measure would help distinguish stale processing-time estimates from state or resource effects when operation logs arrive late?**

## Herps, Dang, Martagan, and Adan (2022)

The authors use industry-partner data to compare parallel-buffer, shared-buffer, and hybrid automation concepts in high-mix, low-volume production. They use simulation optimization to choose equipment and buffer capacities and show that automated guided vehicle travel time affects the hybrid concept's performance. [TU/e paper record](https://research.tue.nl/en/publications/a-simulation-based-approach-to-design-an-automated-high-mix-low-v/) · [DOI](https://doi.org/10.1016/j.jmsy.2022.05.013)

The demo estimates the gain from a prospective M2 speed-up using the same starting state across options and delays. The industry case identifies factors a follow-up study could add, including product mix and the cost and timing of material handling.

**Which buffer or material-handling constraints would make a forecasted output gain operationally plausible?**

## Tan and Matta (2023)

The authors model synchronization as a trade-off between the cost of updating a digital twin and prediction bias from stale information. They analyze state-independent, state-dependent, and full-information policies for an unreliable production system and propose an approximate periodic policy that uses system state. [DOI](https://doi.org/10.1080/24725854.2023.2253869) · [Open article PDF](https://re.public.polimi.it/retrieve/2c5e6b95-da73-455c-90af-d9c3a264c0f2/The%20digital%20twin%20synchronization%20problem%20Framework%2C%20formulations%2C%20and%20analysis.pdf)

The demo varies operation-log latency to examine how information delay affects calibration and forecasts, while live snapshots provide the current simulated state. Its fixed-cutoff comparison of forecast performance and prospective M2 speed-up can support a discussion of how to define synchronization costs, prediction bias, and decision timing in a controlled DES study.

**What would an update cost measure when snapshots stay current and parameter evidence arrives late?**
