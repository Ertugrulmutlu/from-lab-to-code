// SPDX-License-Identifier: GPL-2.0-only
// Independent ns-3 scratch scenario, designed for ns-3.44+.
#include "ns3/core-module.h"
#include "ns3/network-module.h"
#include "ns3/internet-module.h"
#include "ns3/point-to-point-module.h"
#include "ns3/wifi-module.h"
#include "ns3/mobility-module.h"
#include "ns3/applications-module.h"
#include "ns3/flow-monitor-module.h"
#include "ns3/aodv-module.h"
#include "ns3/dsdv-module.h"
#include <iostream>
#include <iomanip>
#include <string>
using namespace ns3;

static NetDeviceContainer Wired(Ptr<Node> a, Ptr<Node> b, const std::string& rate) {
    PointToPointHelper p; p.SetDeviceAttribute("DataRate", StringValue(rate));
    p.SetChannelAttribute("Delay", StringValue("5ms")); return p.Install(a,b);
}
static Ipv4InterfaceContainer Address(NetDeviceContainer d, unsigned subnet) {
    Ipv4AddressHelper h; std::string base="10.1."+std::to_string(subnet)+".0";
    h.SetBase(base.c_str(), "255.255.255.0"); return h.Assign(d);
}
static NetDeviceContainer Radio(NodeContainer nodes, Ptr<YansWifiChannel> channel, bool qos=false) {
    WifiHelper wifi; wifi.SetStandard(WIFI_STANDARD_80211a);
    wifi.SetRemoteStationManager("ns3::ConstantRateWifiManager", "DataMode", StringValue("OfdmRate6Mbps"), "ControlMode", StringValue("OfdmRate6Mbps"));
    YansWifiPhyHelper phy; phy.SetChannel(channel); WifiMacHelper mac;
    mac.SetType("ns3::AdhocWifiMac", "QosSupported", BooleanValue(qos));
    return wifi.Install(phy,mac,nodes);
}
static void Positions(NodeContainer nodes, double spacing, unsigned width, bool moving=false) {
    MobilityHelper m; m.SetPositionAllocator("ns3::GridPositionAllocator", "MinX",DoubleValue(0),"MinY",DoubleValue(0),"DeltaX",DoubleValue(spacing),"DeltaY",DoubleValue(spacing),"GridWidth",UintegerValue(width),"LayoutType",StringValue("RowFirst"));
    if(moving) m.SetMobilityModel("ns3::RandomWalk2dMobilityModel", "Bounds",RectangleValue(Rectangle(-10,spacing*width+10,-10,spacing*width+10)), "Speed",StringValue("ns3::UniformRandomVariable[Min=2.0|Max=12.0]"));
    else m.SetMobilityModel("ns3::ConstantPositionMobilityModel");
    m.Install(nodes);
}
static void Traffic(Ptr<Node> src, Ptr<Node> dst, Ipv4Address ip, uint16_t port, bool tcp, const std::string& rate, uint32_t size, double duration, uint8_t tos=0) {
    std::string type=tcp?"ns3::TcpSocketFactory":"ns3::UdpSocketFactory";
    PacketSinkHelper sink(type, InetSocketAddress(Ipv4Address::GetAny(),port));
    auto receiver=sink.Install(dst); receiver.Start(Seconds(0)); receiver.Stop(Seconds(duration));
    if(tcp){ BulkSendHelper send(type,InetSocketAddress(ip,port)); send.SetAttribute("MaxBytes",UintegerValue(0)); auto app=send.Install(src); app.Start(Seconds(1)); app.Stop(Seconds(duration-1)); }
    else { OnOffHelper send(type,InetSocketAddress(ip,port)); send.SetAttribute("DataRate",DataRateValue(DataRate(rate))); send.SetAttribute("PacketSize",UintegerValue(size)); send.SetAttribute("OnTime",StringValue("ns3::ConstantRandomVariable[Constant=1]")); send.SetAttribute("OffTime",StringValue("ns3::ConstantRandomVariable[Constant=0]")); send.SetAttribute("Tos",UintegerValue(tos)); auto app=send.Install(src); app.Start(Seconds(1)); app.Stop(Seconds(duration-1)); }
}
static void Interface(Ptr<Ipv4> ip, uint32_t i, bool up){if(up)ip->SetUp(i);else ip->SetDown(i);}
int main(int argc,char** argv){
    std::string scenario="bottleneck",mode="TCP/TCP",capacity="5Mbps",routing="aodv",output="flow-monitor.xml";
    unsigned channels=3,seed=42,background=3; bool mobile=true,priority=false; double duration=30,failStart=6,failEnd=22;
    CommandLine cmd(__FILE__); cmd.AddValue("scenario","bottleneck, wireless, routing, mobility, voip",scenario);cmd.AddValue("mode","TCP/TCP, UDP/TCP, UDP/UDP",mode);cmd.AddValue("capacity","Central wired capacity",capacity);cmd.AddValue("channels","Independent radio channels (1-3)",channels);cmd.AddValue("routing","aodv or dsdv",routing);cmd.AddValue("mobile","Enable random walk",mobile);cmd.AddValue("priority","Mark voice traffic with IP precedence 6",priority);cmd.AddValue("background","Background voice competitors (0-3)",background);cmd.AddValue("duration","Seconds",duration);cmd.AddValue("failStart","Wireless interface failure time",failStart);cmd.AddValue("failEnd","Wireless interface restoration time",failEnd);cmd.AddValue("seed","Positive RNG seed",seed);cmd.AddValue("output","FlowMonitor XML path",output);cmd.Parse(argc,argv);
    NS_ABORT_MSG_IF(duration<=3||channels<1||channels>3||background>3||seed==0,"Invalid parameters"); RngSeedManager::SetSeed(seed);
    NodeContainer n; InternetStackHelper stack;
    if(scenario=="bottleneck"){
        NS_ABORT_MSG_IF(mode!="TCP/TCP"&&mode!="UDP/TCP"&&mode!="UDP/UDP","Invalid mode");n.Create(6);stack.Install(n);
        Address(Wired(n.Get(0),n.Get(2),"15Mbps"),1);Address(Wired(n.Get(1),n.Get(2),"15Mbps"),2);Address(Wired(n.Get(2),n.Get(3),capacity),3);auto right1=Address(Wired(n.Get(3),n.Get(4),"15Mbps"),4);auto right2=Address(Wired(n.Get(3),n.Get(5),"15Mbps"),5);
        Ipv4GlobalRoutingHelper::PopulateRoutingTables(); Traffic(n.Get(0),n.Get(4),right1.GetAddress(1),9001,mode=="TCP/TCP","5Mbps",1200,duration);Traffic(n.Get(1),n.Get(5),right2.GetAddress(1),9002,mode!="UDP/UDP","5Mbps",1200,duration);
    }else if(scenario=="wireless"){
        n.Create(6);Positions(n,15,3);stack.Install(n);auto c=YansWifiChannelHelper::Default();auto a=c.Create();auto b=channels>=2?c.Create():a;auto d=channels==3?c.Create():channels==2?b:a;
        // Two-channel case: first and middle subnet share airtime.
        if(channels==2){d=b;b=a;}
        NodeContainer left,mid,right; for(unsigned i: {0u,1u,2u}) left.Add(n.Get(i)); for(unsigned i: {2u,3u}) mid.Add(n.Get(i)); for(unsigned i: {3u,4u,5u}) right.Add(n.Get(i));
        auto l=Address(Radio(left,a),1);Address(Radio(mid,b),2);Address(Radio(right,d),3);Ipv4GlobalRoutingHelper::PopulateRoutingTables();Traffic(n.Get(4),n.Get(0),l.GetAddress(0),9001,true,"5Mbps",1200,duration);Traffic(n.Get(5),n.Get(1),l.GetAddress(1),9002,true,"5Mbps",1200,duration);
    }else if(scenario=="routing"||scenario=="mobility"){
        bool m=scenario=="mobility"; n.Create(m?100:7);Positions(n,m?65:15,m?10:4,m&&mobile); AodvHelper aodv; DsdvHelper dsdv;NS_ABORT_MSG_IF(routing!="aodv"&&routing!="dsdv","Invalid routing");if(routing=="dsdv")stack.SetRoutingHelper(dsdv);else stack.SetRoutingHelper(aodv);stack.Install(n);
        YansWifiChannelHelper c; c.SetPropagationDelay("ns3::ConstantSpeedPropagationDelayModel");c.AddPropagationLoss("ns3::RangePropagationLossModel","MaxRange",DoubleValue(m?100:200));auto dev=Radio(n,c.Create());auto ips=Address(dev,1);
        if(!m){NS_ABORT_MSG_IF(!(1<failStart&&failStart<failEnd&&failEnd<duration),"Invalid failure interval");Address(Wired(n.Get(0),n.Get(3),"20Mbps"),2);auto ip=n.Get(0)->GetObject<Ipv4>();int32_t i=ip->GetInterfaceForDevice(dev.Get(0));NS_ABORT_MSG_IF(i<0,"Wireless interface missing");Simulator::Schedule(Seconds(failStart),&Interface,ip,static_cast<uint32_t>(i),false);Simulator::Schedule(Seconds(failEnd),&Interface,ip,static_cast<uint32_t>(i),true);Traffic(n.Get(0),n.Get(2),ips.GetAddress(2),9001,false,"2Mbps",1200,duration);Traffic(n.Get(3),n.Get(4),ips.GetAddress(4),9002,true,"5Mbps",1200,duration);}
        else Traffic(n.Get(89),n.Get(79),ips.GetAddress(79),9001,true,"1Mbps",1200,duration);
    }else if(scenario=="voip"){
        n.Create(11);Positions(n,5,4);stack.Install(n);WifiHelper wifi;wifi.SetStandard(WIFI_STANDARD_80211a);wifi.SetRemoteStationManager("ns3::ConstantRateWifiManager","DataMode",StringValue("OfdmRate6Mbps"),"ControlMode",StringValue("OfdmRate6Mbps"));YansWifiPhyHelper phy;phy.SetChannel(YansWifiChannelHelper::Default().Create());WifiMacHelper mac;Ssid ssid("network-playground");NodeContainer stations;for(unsigned i=1;i<=10;i++)stations.Add(n.Get(i));mac.SetType("ns3::StaWifiMac","Ssid",SsidValue(ssid),"QosSupported",BooleanValue(true),"ActiveProbing",BooleanValue(false));auto dev=wifi.Install(phy,mac,stations);mac.SetType("ns3::ApWifiMac","Ssid",SsidValue(ssid),"QosSupported",BooleanValue(true));dev.Add(wifi.Install(phy,mac,n.Get(0)));auto ips=Address(dev,1);
        Traffic(n.Get(2),n.Get(6),ips.GetAddress(5),9001,false,"64kbps",160,duration,priority?0xc0:0);unsigned src[]={3,5,4},dst[]={9,8,10};for(unsigned i=0;i<background;i++)Traffic(n.Get(src[i]),n.Get(dst[i]),ips.GetAddress(dst[i]-1),9002+i,false,"403200bps",1512,duration);
    }else{NS_FATAL_ERROR("Unknown scenario");}
    FlowMonitorHelper helper;auto monitor=helper.InstallAll();Simulator::Stop(Seconds(duration));Simulator::Run();monitor->CheckForLostPackets();auto classifier=DynamicCast<Ipv4FlowClassifier>(helper.GetClassifier());std::cout<<"flow,source,destination,protocol,tx,rx,lost,ip_rx_mbps,mean_delay_ms\n";
    for(auto const& entry:monitor->GetFlowStats()){auto id=entry.first;auto s=entry.second;auto tuple=classifier->FindFlow(id);if(tuple.destinationPort<9001||tuple.destinationPort>9010)continue;std::cout<<id<<","<<tuple.sourceAddress<<","<<tuple.destinationAddress<<","<<unsigned(tuple.protocol)<<","<<s.txPackets<<","<<s.rxPackets<<","<<s.lostPackets<<","<<8.0*s.rxBytes/duration/1e6<<","<<(s.rxPackets?1000*s.delaySum.GetSeconds()/double(s.rxPackets):0)<<"\n";}
    monitor->SerializeToXmlFile(output,true,true);Simulator::Destroy();return 0;
}
