import unittest, math
from networklab.simulator import run, validate, SCENARIOS, mos

class SimulatorTests(unittest.TestCase):
    def test_all_scenarios_accounting(self):
        for name in SCENARIOS:
            with self.subTest(name=name):
                r=run(name)
                self.assertEqual(r['engine'],'educational-des')
                self.assertTrue(r['flows'])
                for f in r['flows']:
                    self.assertEqual(f['sent'],f['received']+f['dropped']+f['pending'])
                    self.assertGreaterEqual(f['pending'],0)
                    self.assertGreaterEqual(f['throughput_mbps'],0)
                    self.assertTrue(0<=f['loss_pct']<=100)
                self.assertTrue(r['fairness'] is None or 0<r['fairness']<=1)
    def test_trace_matches_simulation(self):
        for name in SCENARIOS:
            with self.subTest(name=name):
                r=run(name)
                self.assertTrue(r['packet_trace'])
                self.assertEqual(r['timeline'][0]['t'],0)
                final=r['timeline'][-1]
                self.assertEqual(final['t'],r['params']['duration'])
                for snapshot,flow in zip(final['flows'],r['flows']):
                    for key in ('sent','received','dropped'):
                        self.assertEqual(snapshot[key],flow[key])
                slots=set()
                for sample in r['packet_trace']:
                    slot=(sample['flow'],int(sample['born']*4))
                    self.assertNotIn(slot,slots); slots.add(slot)
                    self.assertLessEqual(len(sample['hops']),len(sample['path'])-1)
                    self.assertEqual(sample['hops'],sorted(sample['hops']))
                    self.assertTrue(all(sample['born']<=t<r['params']['duration'] for t in sample['hops']))
                    if sample['outcome']=='received':
                        self.assertEqual(len(sample['hops']),len(sample['path'])-1)
                        self.assertEqual(sample['end'],sample['hops'][-1])
                    elif sample['outcome']=='dropped':
                        self.assertEqual(sample['drop_hop'],len(sample['hops']))
                        self.assertGreaterEqual(sample['end'],sample['born'])
                    else: self.assertIsNone(sample['end'])
    def test_trace_outage(self):
        r=run('routing',{'protocol':'Periodic distance vector'})
        self.assertTrue(any(p['flow']=='CBR' and p['path']==[1] and p['outcome']=='dropped' for p in r['packet_trace']))
        self.assertTrue(any(p['flow']=='CBR' and p['path']==[1,4,3] and p['outcome']=='received' for p in r['packet_trace']))
    def test_reproducibility(self):
        self.assertEqual(run('mobility',{'duration':5}),run('mobility',{'duration':5}))
    def test_bottleneck_capacity(self):
        r=run('bottleneck',{'capacity':2,'mode':'UDP/UDP'})
        self.assertLessEqual(sum(f['throughput_mbps'] for f in r['flows']),2.001)
        self.assertGreater(sum(f['dropped'] for f in r['flows']),0)
    def test_wireless_channel_reuse(self):
        throughput=lambda n:sum(f['throughput_mbps'] for f in run('wireless',{'channels':n})['flows'])
        self.assertGreater(throughput(3),throughput(1))
    def test_failover(self):
        a=run('routing',{'protocol':'AODV'}); b=run('routing',{'protocol':'Periodic distance vector'})
        self.assertLess(a['flows'][0]['dropped'],b['flows'][0]['dropped'])
        self.assertIn('backup',[f['state'] for f in a['frames']])
    def test_mobility(self):
        static=run('mobility',{'mobile':'Off','duration':5}); moving=run('mobility',{'mobile':'On','duration':5})
        self.assertEqual(static['frames'][0]['nodes'],static['frames'][-1]['nodes'])
        self.assertNotEqual(moving['frames'][0]['nodes'],moving['frames'][-1]['nodes'])
    def test_voice_qos(self):
        off=run('voip',{'priority':'Off'}); on=run('voip',{'priority':'On'})
        self.assertGreater(on['flows'][0]['mos_estimate'],off['flows'][0]['mos_estimate'])
        self.assertTrue(1<=on['flows'][0]['mos_estimate']<=4.5)
    def test_invalid_parameters(self):
        for s,p in [('bottleneck',{'capacity':0}),('mobility',{'nodes':16.5}),('routing',{'failure_end':31}),('voip',{'bogus':1}),('wireless',{'rate':math.nan})]:
            with self.subTest(s=s,p=p),self.assertRaises(ValueError):validate(s,p)
    def test_mos(self):
        self.assertGreater(mos(30,0),mos(300,10)); self.assertEqual(mos(None,100),1)
if __name__=='__main__':unittest.main()
