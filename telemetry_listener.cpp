#define wmain bfc_bridge_original_main
#include "BambuNetworkBridge.cpp"
#undef wmain
#include <functional>
#include <vector>
#include <mutex>
#include <memory>
#include <atomic>
using Callback=std::function<void(std::string,std::string)>;
using f_callback=int(*)(void*,Callback);
using f_sub=int(*)(void*,std::vector<std::string>);
using f_module=int(*)(void*,std::string);
using f_send=int(*)(void*,std::string,std::string,int,int);
int wmain(int argc,wchar_t**argv){
 if(argc!=3)return 64;
 HANDLE parent=OpenProcess(SYNCHRONIZE,FALSE,(DWORD)_wtoi(argv[2]));if(!parent)return 65;
 Session s;if(!s.open(false)){CloseHandle(parent);return 10;}
 auto cb=s.sym<f_callback>("bambu_network_set_on_message_fn");auto conn=s.sym<f_start>("bambu_network_connect_server");
 auto sub=s.sym<f_sub>("bambu_network_add_subscribe");auto start=s.sym<f_module>("bambu_network_start_subscribe");auto stop=s.sym<f_module>("bambu_network_stop_subscribe");
 if(!cb||!conn||!sub||!start||!stop){CloseHandle(parent);return 11;}
 auto mu=std::make_shared<std::mutex>();auto last=std::make_shared<std::atomic<ULONGLONG>>(GetTickCount64());std::string id=u8(argv[1]);
 cb(s.a,[id,mu,last](std::string dev,std::string message){if(dev==id&&message.size()<1048576){last->store(GetTickCount64());std::lock_guard<std::mutex> guard(*mu);std::cout<<message<<std::endl;}});
 if(conn(s.a)!=0){CloseHandle(parent);return 12;}
 std::this_thread::sleep_for(std::chrono::seconds(3));
 if(sub(s.a,{id})!=0){CloseHandle(parent);return 13;}
 if(start(s.a,"app")!=0){CloseHandle(parent);return 14;}
 auto request=s.sym<f_send>("bambu_network_send_message");
 if(request)request(s.a,id,"{\"pushing\":{\"sequence_id\":\"0\",\"command\":\"pushall\"}}",0,0);
 ULONGLONG last_request=GetTickCount64();
 while(WaitForSingleObject(parent,1000)==WAIT_TIMEOUT){
  auto now=GetTickCount64();
  if(now-last->load()>300000)break;
  if(request&&now-last_request>120000){request(s.a,id,"{\"pushing\":{\"sequence_id\":\"0\",\"command\":\"pushall\"}}",0,0);last_request=now;}
 }
 stop(s.a,"app");CloseHandle(parent);return 0;
}
