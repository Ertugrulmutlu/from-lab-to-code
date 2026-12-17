# Portable sampled controller

`controller.h` implements the exact zero-order-hold lead recurrence used by the Python model. Set `v=1` for pure proportional feedback. Call `tick` once per sample interval with height error in percentage points; optionally pass a model-derived feedforward command. The returned value is in abstract model input units, not a hardware voltage or a PWM register value.

This is a portable mathematical controller core, **not a FloatShield firmware**. No real sensor or actuator integration is included. Hardware use requires validated calibration, actual device limits, sampling timing, noise handling, watchdog and shutdown behavior, and supervised testing. The nominal equilibrium is not a measured hardware calibration. Do not connect outputs directly to a fan. The header has a host-side C++ smoke test in `tests/controller_test.cpp`.
