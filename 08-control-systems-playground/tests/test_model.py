import unittest, math
from controllab.model import Plant, rk4, smooth, lead_coeff, simulate, config
class PhysicsTests(unittest.TestCase):
    def test_equilibrium(self):
        p=Plant(); self.assertTrue(all(abs(v)<1e-10 for v in p.derivative((.15,0,p.flow_eq),p.bias)))
    def test_jacobian(self):
        p=Plant(); x=[.15,0,p.flow_eq]; eps=1e-5; A=p.matrices()['A']
        for j in range(3):
            a=x.copy(); b=x.copy(); a[j]+=eps;b[j]-=eps
            for i,(l,r) in enumerate(zip(p.derivative(a,p.bias),p.derivative(b,p.bias))): self.assertAlmostEqual((l-r)/(2*eps),A[i][j],places=6)
    def test_gravity(self):
        p=Plant(); self.assertLess(p.derivative((.1,0,0),0)[1],-9)
    def test_linear_realizations_agree(self):
        a=simulate({'model':'linear'}); b=simulate({'model':'transfer'}); self.assertLess(max(abs(x['height']-y['height']) for x,y in zip(a['samples'],b['samples'])),1e-7)
    def test_polynomial_endpoints(self):
        self.assertEqual(smooth(0,0,3,20,80),(20,0,0,0));self.assertEqual(smooth(3,0,3,20,80),(80,0,0,0)); self.assertAlmostEqual(smooth(1.5,0,3,20,80)[0],50)
    def test_feedforward_inverse(self):
        p=Plant(); t=1.2; r,r1,r2,r3=smooth(t,0,3,20,80); ff=(r3+(p.a+p.b)*r2+p.a*p.b*r1)/p.numerator
        self.assertAlmostEqual(p.numerator*ff-(p.a+p.b)*r2-p.a*p.b*r1,r3)
    def test_zoh_lead_dc_gain(self):
        v,w,ts=5,1.4,.025; d,z=lead_coeff(v,w,ts); self.assertAlmostEqual(v*(1-z)/(1-d),1)
    def test_lead_improvement(self):
        p=simulate({'controller':'p'}); l=simulate({'controller':'lead'});self.assertLess(l['metrics']['overshoot_pct'],p['metrics']['overshoot_pct']);self.assertLess(l['metrics']['settling_s'],p['metrics']['settling_s'])
    def test_challenge_feedforward(self):
        a=simulate({'scenario':'challenge','controller':'p'});b=simulate({'scenario':'challenge','controller':'feedforward'});self.assertLess(b['metrics']['collision_s'],a['metrics']['collision_s']);self.assertEqual(b['metrics']['collision_events'],0)
    def test_saturation_and_bounds(self):
        r=simulate({'controller':'open','manual':0,'duration':3});self.assertTrue(all(0<=s['height']<=100 and 0<=s['input']<=100 for s in r['samples']));self.assertGreater(r['metrics']['wall_contacts'],0)
    def test_seed(self):
        self.assertEqual(simulate({'noise':.2,'duration':2}),simulate({'noise':.2,'duration':2}))
    def test_noise_and_disturbance(self):
        a=simulate();b=simulate({'noise':.2,'disturbance':.5});self.assertNotEqual(a['samples'],b['samples'])
    def test_input_validation(self):
        for c in ({'ts':0},{'noise':float('nan')},{'model':'bad'},{'unexpected':1},{'seed':.5},{'kp':True},{'model':'transfer','disturbance':1}):
            with self.subTest(c=c),self.assertRaises(ValueError): simulate(c)
    def test_downward_step(self):
        r=simulate({'initial':65,'target':35});self.assertIsNotNone(r['metrics']['rise_s']);self.assertLess(abs(r['metrics']['final_error']),.01)
    def test_sample_time(self):
        r=simulate({'duration':2.03,'ts':.1});self.assertEqual(r['samples'][-1]['t'],2.03);self.assertAlmostEqual(r['samples'][1]['t'],.1)
    def test_analysis(self):
        a=simulate()['analysis'];self.assertEqual(a['matrices']['poles'][0],0);self.assertGreater(a['phase_margin'],0);self.assertGreater(a['p_gain_limit'],.07)
if __name__=='__main__':unittest.main()
