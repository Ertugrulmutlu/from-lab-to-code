# Native ns-3 experiments (optional)

Requires a Linux/WSL installation of ns-3, configured with its normal build dependencies. See https://www.nsnam.org/documentation/. Designed for 3.44+; compilation and execution remain unverified in the distribution environment.

From the project directory in WSL/Linux (for Windows, `cd /mnt/d/DEV/Projects/00_ACTIVE/from-lab-to-code/07-network-simulation-playground`):

```bash
bash ns3/run.sh ~/ns-3-dev --scenario=bottleneck --capacity=5Mbps --mode=TCP/TCP
bash ns3/run.sh ~/ns-3-dev --scenario=bottleneck --mode=UDP/TCP
bash ns3/run.sh ~/ns-3-dev --scenario=wireless --channels=1
bash ns3/run.sh ~/ns-3-dev --scenario=wireless --channels=3
bash ns3/run.sh ~/ns-3-dev --scenario=routing --routing=aodv
bash ns3/run.sh ~/ns-3-dev --scenario=routing --routing=dsdv
bash ns3/run.sh ~/ns-3-dev --scenario=mobility --mobile=0
bash ns3/run.sh ~/ns-3-dev --scenario=mobility --mobile=1
bash ns3/run.sh ~/ns-3-dev --scenario=voip --background=3 --priority=1
```

If ns-3 has not yet been configured, run `./ns3 configure` and `./ns3 build` in the ns-3 root first. The script copies the independent source to `scratch/fltc-network-playground.cc` and runs it. It refuses to overwrite a different file of that name. `--output=/absolute/path.xml` sets the FlowMonitor XML file; default is `flow-monitor.xml` in the ns-3 root. The console reports application-destination-port-filtered IP flow metrics, including IP-layer bytes (not payload goodput). FlowMonitor loss accounting differs from the Python model, including its timeout rules.

The native example uses AODV and DSDV, a proactive distance-vector protocol, rather than claiming exact equivalence with the lab's unspecified Bellman-Ford implementation. Wi-Fi channel reuse is represented by distinct or shared Yans channel objects, not adjacent-channel spectral overlap. Voice traffic is generated as UDP CBR (not encoded audio), with optional IP precedence marking and QoS MAC. Native MOS is not implemented; analyze delay/loss separately. Native scenarios are independent demonstrations rather than reconstructions of the university's supplied code. Native outputs are not loaded by the dashboard.
