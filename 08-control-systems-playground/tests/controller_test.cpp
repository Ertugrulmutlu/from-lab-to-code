#include "../arduino/controller.h"
#include <cassert>
#include <cmath>
int main(){
 SampledController p(.07f,1.f,1.4f,.025f,67.f);
 assert(std::fabs(p.tick(10)-67.7f)<1e-4f);
 SampledController c(.07f,5.f,1.4f,.025f,67.f);
 assert(std::fabs(c.tick(10)-70.5f)<1e-4f);
 for(int i=0;i<1000;++i)c.tick(10);
 assert(std::fabs(c.tick(10)-67.7f)<1e-4f);
 assert(c.tick(100000.f)==100.f);
 c.reset(); assert(c.tick(-100000.f)==0.f);
}
