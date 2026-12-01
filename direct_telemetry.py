"""Read-only MQTT telemetry over Bambu Cloud, independent of Studio."""
import json, re, ssl, uuid

HOST='us.mqtt.bambulab.com'

class DirectTelemetry:
 def __init__(self,session,device,handle,mqtt=None):
  if not re.fullmatch(r'[A-Za-z0-9_-]{1,80}',str(device)):raise ValueError('Некорректный идентификатор принтера')
  self.session=session;self.device=str(device);self.handle=handle;self.mqtt=mqtt;self.client=None
 def start(self):
  if self.client:raise RuntimeError('Телеметрия уже запущена')
  mqtt=self.mqtt
  if mqtt is None:
   import paho.mqtt.client as mqtt
  token=self.session.token();profile=self.session.client.get('/v1/user-service/my/profile',token)
  uid=profile.get('uid') if isinstance(profile,dict) else None
  if not str(uid).isdigit() or int(uid)<=0:raise ValueError('Профиль Bambu не подтверждён')
  client=mqtt.Client(callback_api_version=mqtt.CallbackAPIVersion.VERSION2,client_id='bfc_'+uuid.uuid4().hex)
  client.username_pw_set('u_'+str(uid),token);client.tls_set(cert_reqs=ssl.CERT_REQUIRED,tls_version=ssl.PROTOCOL_TLS_CLIENT)
  topic='device/'+self.device+'/report'
  def connected(c,userdata,flags,reason,properties):
   if not reason.is_failure:c.subscribe(topic,qos=0)
  def received(c,userdata,message):
   if message.topic!=topic or len(message.payload)>1048576:return
   try:
    packet=json.loads(message.payload)
    if isinstance(packet,dict) and isinstance(packet.get('print'),dict):self.handle(packet)
   except (ValueError,TypeError,UnicodeDecodeError):pass
  client.on_connect=connected;client.on_message=received
  client.reconnect_delay_set(min_delay=2,max_delay=120)
  client.connect_async(HOST,8883,keepalive=60);client.loop_start();self.client=client
 def stop(self):
  client=self.client;self.client=None
  if client:
   try:client.disconnect()
   finally:client.loop_stop()
