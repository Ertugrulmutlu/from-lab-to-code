# Network Simulation Playground

**From Lab to Code · Project 07**

An independent, local-first network engineering laboratory covering wired congestion, wireless channel contention, routing recovery, mobility and voice quality. Explore reproducible packet-level experiments in a browser without external services or dependencies.

![Local dashboard](docs/dashboard.png)

**Technical article:** [Read on DEV.to](https://dev.to/ertugrulmutlu/from-lab-to-code-07-building-an-interactive-network-simulation-playground-2h31)

## Quick start (Windows / Linux / macOS)

Requires Python 3.10+; no pip packages, Docker, Node.js or cloud account needed.

```powershell
python -m networklab --serve
```

Open <http://127.0.0.1:8000>. On Windows, `start.bat` or `powershell -ExecutionPolicy Bypass -File .\start.ps1` also starts the server. Stop with Ctrl+C. Use `--port 8001` if needed.

## Experiments

| Lab | What to vary | What to inspect |
|---|---|---|
| TCP / UDP Bottleneck | Bottleneck rate, access rate, delay, queue, protocol mix | Goodput, packet loss, TCP window, Jain fairness |
| Wireless Channels | One, two or three independent channels | Shared airtime contention and end-to-end goodput |
| Routing & Failover | Failure interval, recovery strategy | Outage, backup route, flow recovery |
| Mobile Network | Node count (16–100), speed, radio range | Dynamic connectivity, shortest-hop path, delivery |
| VoIP & QoS | Background flow count/rate, priority, queue | Voice delay, jitter, loss and illustrative MOS |

Select a scenario, edit parameters, run, pin a baseline, change a parameter and compare. All five labs automatically replay after calculation. Play/pause, restart, scrub the timeline, and change playback speed. The animated topology uses sampled packet paths and outcomes from the educational event engine (at most four samples per flow per simulation second), with intentionally stretched packet travel time for visibility. Mobility positions interpolate between one-second snapshots; link connectivity updates at the recorded snapshot. Cumulative packet counts and queue occupancy come from recorded snapshots, not the animation. The full-run statistics remain separate from the replay counters. Export flow statistics as CSV or the complete trace summary as JSON.

## Two separate engines

**Default dashboard:** a small Python discrete-event teaching model, not ns-3. A priority/FIFO server represents each shared medium. TCP uses simplified AIMD, pacing and abstract ACKs; losses are packet attempts, not application-level data loss. No actual TCP retransmission/ACK traffic, PHY, CSMA/CA, radio interference power or routing control packets are modeled. The AODV and periodic-distance-vector choices represent recovery-delay assumptions, not protocol implementations. The mobility scenario uses range connectivity and shortest-hop routing. Voice MOS uses an illustrative E-model-like mapping, not a validated codec or listening score. Jitter is mean absolute inter-arrival delay variation; throughput is received payload bits divided by total simulation duration. Packets still queued/in flight at the cutoff are counted separately as pending. Per-window MOS treats undelivered attempts within the completed window set as impairment. Jain fairness is over all flow goodputs (not a universal measure of QoS fairness).

**Optional native ns-3:** independent C++ scratch scenario covering the same five concepts using actual ns-3 protocol models. It is not wired into the local dashboard. The native source targets modern ns-3 (3.44+); it has not been compiled or run in the packaging environment because ns-3 was unavailable. See [ns3/README.md](ns3/README.md) for setup, parameters and limitations. No native results are claimed here.

## CLI and reproducibility

```powershell
python -m networklab --scenario bottleneck --output experiment.json --csv experiment.csv
python -m examples.compare
python -m unittest discover -s tests -v
```

In PowerShell, JSON quoting can vary by version; use a JSON object in `--params` (e.g. on Bash: `--params '{"capacity":2,"mode":"UDP/UDP"}'`). The CLI and web server use the same validated scenario schema. Equal seeds and parameters produce identical results. Fixed-topology deterministic scenarios do not use random numbers; the seed affects mobility. `examples.compare` writes a comparative CSV using the teaching model.

## Layout

```text
networklab/    event engine, CLI, localhost HTTP API
web/           HTML/CSS/JavaScript dashboard (no CDN)
ns3/           optional C++ scratch simulation and runner
examples/      repeatable experiment suite
tests/         automated model tests
docs/          actual local dashboard screenshot
```

## Scope and attribution

Inspired by university-level computer engineering laboratory topics on network simulation: TCP/UDP contention, Wi-Fi channel reuse, routing recovery, mobile networks and VoIP prioritization. All implementation is independently written; no university handout, provided lab source, logos or measured lab results are included. See the [ns-3 project documentation](https://www.nsnam.org/documentation/) for native model details. This is an educational portfolio project, not a validated network planning tool.

License: GPL-2.0-only (including the independent ns-3 scratch example). See LICENSE.
