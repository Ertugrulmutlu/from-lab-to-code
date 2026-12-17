# Control Systems Playground — From Lab to Code #08

An interactive, local-first control engineering laboratory inspired by an air-levitation controller-design experiment. Explore mathematical modeling, continuous-time frequency analysis, sampled feedback, trajectory planning and embedded control without dedicated hardware.

![Local dashboard](docs/dashboard.png)

**Technical article:** [Read on DEV.to](https://dev.to/ertugrulmutlu/from-lab-to-code-08-exploring-control-systems-physics-simulation-and-arduino-12mk)

## Quick start

Python 3.10+; no third-party packages, Docker, Node.js or MATLAB required.

```sh
python -m controllab --serve
```

Open http://127.0.0.1:8000. If the port is occupied, use `--port 8008`.

```sh
python -m unittest discover -s tests -v
python -m examples.compare
```

## Experiments

- **Step response:** compare P, P + lead and a 2-DOF controller with a smooth reference.
- **Open-loop fan experiment:** adjust constant fan command and observe the plant drift or contact the tube boundaries.
- **Control challenge:** a 40-second original moving-height corridor. Compare tracking, corridor violations and recovery; it is a simulation, not the physical lab's game.
- **System analysis:** nominal state-space matrices, transfer function, poles, Bode magnitude and phase, crossover and phase margin.
- **Digital control:** inspect/export the sampled P or lead controller core, with a portable C++ example in `arduino/`.

The browser replays recorded simulation samples with interpolated plant motion. Play/pause, restart, speed and scrubbing are supported. Charts show actual computed results; CSV and JSON exports include sampled signals. The compare feature runs all three controllers independently. The 2-DOF run plans a smooth reference rather than a discontinuous step: error and rise/settling metrics must be interpreted accordingly.

## Mathematical model

State `x = [h, vb, vf]` (m, m/s, m/s); output `y = 100 h / 0.30` in percent. With `A = pi r²`, `V = 4 pi r³ / 3`, `beta = cw rho A/(2m)`, and `g_eff = g(1-rho V/m)`:

```text
h'  = vb
vb' = beta (vf-vb) |vf-vb| - g_eff + disturbance
vf' = (K u - vf)/T
```

Nominal parameters: rho=1.2041 kg/m³, g=9.81 m/s², radius=0.015 m, mass=0.00272 kg, cw=0.74, T=0.14 s, K=0.136 (m/s per model input unit). We explicitly assume a 0–100 model command range; it is not a voltage calibration. The equilibrium flow is `sqrt(g_eff/beta)` and the corresponding input is `vf_eq/K`. The height equilibrium is arbitrary inside the tube. No hardware parameter identification has been performed.

For `a=2 beta vf_eq`, `b=1/T`, `alpha=100/length`, the linearized transfer function is

```text
G(s) = N / (s(s+a)(s+b)), N = alpha*a*b*K
```

An integrator makes the open-loop plant non-BIBO-stable. For pure continuous-time proportional feedback, the cubic Routh–Hurwitz condition gives `0 < kp < (a+b)*a*b/N`. The Bode analysis is continuous-time and nominal, not a certificate for sampled nonlinear feedback. The linear state-space and transfer-function companion realizations are both implemented and tested for matching responses. Linear models do not have wall contact constraints. The transfer realization does not expose airflow and rejects acceleration disturbances.

### Sampled feedback and feedforward

Sampling defaults to 25 ms. P + lead uses `K(s)=kp*v*(s+w)/(s+v*w)`. With `d=exp(-v*w*Ts)`, the exact ZOH controller is:

```text
feedback = kp*(state + v*error)
state_next = d*state + (1-v)*(1-d)*error
u = clamp(u_eq + feedback + feedforward, 0, 100)
```

For 2-DOF tracking, a seventh-degree polynomial connects reference heights with zero derivatives through order three at endpoints. The inverse nominal linear plant gives `feedforward = (r''' + (a+b)r'' + ab*r')/N`. This feedforward acts on a smooth reference, not a discontinuous step. Plant integration uses RK4 with at most 5 ms substeps; the command is held between controller samples. In the nonlinear model, tube contact is an idealized inelastic stop (height clamped, velocity reset), not a detailed collision model. Optional Gaussian measurement noise is seeded. A user-selected acceleration disturbance acts from 4 to 5 s; mass mismatch tests robustness against nominal design assumptions.

### Metrics

RMSE and MAE are time-weighted against each run's own reference. Step overshoot is relative to requested height change, and rise time is measured from first 10% to first 90% crossing. Settling time is measured from the reference onset to the first recorded sample after the last excursion outside ±2% of the requested step size; if the run has not settled it is null. For smooth trajectories, the step metrics are descriptive only. Challenge violations are sampled time outside the moving corridor, not a physical collision calculation. Wall contacts count numerical contact substeps.

## Structure

```text
controllab/   Python physics, controller and local HTTP API
web/          HTML/CSS/JavaScript dashboard and Canvas animation
arduino/      Portable C++ sampled controller (no hardware I/O)
examples/     Reproducible CSV comparison
tests/       Model/API tests and C++ smoke test
```

## Scope and credits

Independent educational implementation inspired by *Controller Design with Arduino*, Computer Engineering laboratory, Chair of Intelligent Control Systems, RWTH Aachen University, course instructions v2026.1.1 (Marc Weber), and the air-levitation concept of FloatShield, a subproject of [AutomationShield](https://github.com/gergelytakacs/AutomationShield). The original university handout, provided MATLAB/Arduino source, images, and exact game course are not redistributed. All code and UI here are independently written. The project is not affiliated with or endorsed by the university. Results are numerical simulations, not physical measurements. Do not flash the controller core onto actual hardware without validated integration and supervised testing.


License: GPL-2.0-only. See [LICENSE](LICENSE).
