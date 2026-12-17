#pragma once
#include <math.h>
// Portable sampled P / lead feedback. Model units, no hardware I/O.
struct SampledController {
    float kp, v, w, ts, bias, state, d;
    SampledController(float gain=.07f, float ratio=5.f, float zero=1.4f,
                      float sample=.025f, float equilibrium=67.4712055f)
        : kp(gain), v(ratio), w(zero), ts(sample), bias(equilibrium), state(0.f), d(expf(-ratio*zero*sample)) {}
    void reset() { state=0.f; }
    float tick(float error, float feedforward=0.f) {
        const float fb=kp*(state+v*error);
        state=d*state+(1.f-v)*(1.f-d)*error;
        float u=bias+fb+feedforward;
        return u<0.f?0.f:(u>100.f?100.f:u);
    }
};
