import unittest
from types import SimpleNamespace
from direct_telemetry import DirectTelemetry

class Client:
 def __init__(self,**kw):self.kw=kw;self.sub=[];self.published=[]
 def username_pw_set(self,*a):self.auth=a
 def tls_set(self,**kw):self.tls=kw
 def reconnect_delay_set(self,**kw):pass
 def connect_async(self,*a,**kw):self.address=a
 def loop_start(self):pass
 def loop_stop(self):pass
 def disconnect(self):pass
 def subscribe(self,*args,**kw):self.sub.append(args[0])
class MQTT:
 CallbackAPIVersion=SimpleNamespace(VERSION2=2)
 Client=Client
class Tests(unittest.TestCase):
 def test_only_own_topic_and_no_commands(self):
  session=SimpleNamespace(token=lambda:'synthetic',client=SimpleNamespace(get=lambda *a:{'uid':123}));packets=[]
  t=DirectTelemetry(session,'DEVICE123',packets.append,MQTT);t.start();c=t.client
  c.on_connect(c,None,None,SimpleNamespace(is_failure=False),None)
  self.assertEqual(c.sub,['device/DEVICE123/report']);self.assertEqual(c.auth,('u_123','synthetic'))
  for topic,payload in [('device/other/report',b'{"print":{}}'),('device/DEVICE123/report',b'{"print":{"mc_percent":5}}')]:c.on_message(c,None,SimpleNamespace(topic=topic,payload=payload))
  self.assertEqual(len(packets),1);self.assertEqual(c.published,[]);t.stop()
 def test_invalid_topic_cannot_subscribe(self):
  with self.assertRaises(ValueError):DirectTelemetry(None,'+/report',lambda _:None,MQTT)
