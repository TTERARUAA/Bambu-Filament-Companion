#define wmain bfc_bridge_original_main
#include "BambuNetworkBridge.cpp"
#undef wmain
#include <functional>
#include <vector>
#include <mutex>
using Callback=std::function<void(std::string,std::string)>;
using f_callback=int(*)(void*,Callback);
using f_sub=int(*)(void*,std::vector<std::string>);
using f_module=int(*)(void*,std::string);
using f_send=int(*)(void*,std::string,std::string,int,int);
int wmain(int argc,wchar_t**argv){
 if(argc!=2)return 64;Session s;if(!s.open(false))return 10;
 auto cb=s.sym<f_callback>("bambu_network_set_on_message_fn");
 auto conn=s.sym<f_start>("bambu_network_connect_server");auto sub=s.sym<f_sub>("bambu_network_add_subscribe");auto start=s.sym<f_module>("bambu_network_start_subscribe");auto stop=s.sym<f_module>("bambu_network_stop_subscribe");
 if(!cb||!conn||!sub||!start||!stop)return 11;
 std::mutex mu;std::string id=u8(argv[1]);
 cb(s.a,[&](std::string dev,std::string message){if(dev==id){std::lock_guard<std::mutex> guard(mu);std::cout<<message<<std::endl;}});
 if(conn(s.a)!=0)return 12;
 std::this_thread::sleep_for(std::chrono::seconds(3));
 if(sub(s.a,{id})!=0)return 13;
 if(start(s.a,"app")!=0)return 14;
 auto request=s.sym<f_send>("bambu_network_send_message");if(request)request(s.a,id,"{\"pushing\":{\"sequence_id\":\"0\",\"command\":\"pushall\"}}",0,0);
 std::this_thread::sleep_for(std::chrono::seconds(12));stop(s.a,"app");return 0;
}
