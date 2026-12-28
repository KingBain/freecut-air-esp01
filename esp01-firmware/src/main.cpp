// Freecut Web for ESP-01S 1 MiB. Arduino core 3.1.2.
#include <Arduino.h>
#include <ESP8266WiFi.h>
#include <ESP8266mDNS.h>
#include <bearssl/bearssl.h>
extern "C" {
#include <user_interface.h>
#include <osapi.h>
}

struct Config {
  char magic[4], ssid[33], pass[64];
  uint8_t key[32], pad[3];
};
static_assert(sizeof(Config)==136,"flash layout");
alignas(4) Config cfg;
WiFiServer server(9100);
bool paused=false, fault=false;
uint32_t received=0;
int lastByte=-1;
char rxLog[768];
unsigned logPos=0,logUsed=0;
void drain() {
  while(Serial.available()) {
    int c=Serial.read();
    if(c==19) paused=true;
    if(c==17) paused=false;
    if((c>=32 && c<=126)||c=='\n'||c=='\r'||c=='\t'){
      rxLog[logPos]=char(c);logPos=(logPos+1)%sizeof rxLog;
      if(logUsed<sizeof rxLog)++logUsed;
    }
    lastByte=c;
    ++received;
  }
  if(Serial.hasOverrun() || Serial.hasRxError()) fault=true;
}
bool readAll(WiFiClient &s,uint8_t *p,size_t n) {
  uint32_t start=millis();
  while(n) {
    drain();
    if(!s.connected() || millis()-start>10000) return false;
    int k=s.read(p,n);
    if(k>0) { p+=k; n-=k; }
    else delay(1);
  }
  return true;
}
// Legacy clients receive the original challenge immediately. New modes
// advertise a 16-byte greeting once, before the first frame.
enum TcpMode { TCP_LEGACY, TCP_PASSWORD, TCP_OPEN, TCP_DISABLED };
TcpMode tcpMode=TCP_LEGACY;
uint8_t tcpKey[32],tcpSalt[12];
const char *tcpName(){
  switch(tcpMode){
    case TCP_OPEN:return "open";
    case TCP_PASSWORD:return "password";
    case TCP_LEGACY:return "legacy";
    default:return "disabled";
  }
}
bool frame(WiFiClient &s,uint8_t *data,uint16_t &n) {
  uint8_t challenge[16],header[2],tag[32],expected[32];
  if(os_get_random(challenge,sizeof challenge)!=0 ||
     s.write(challenge,16)!=16 || !readAll(s,header,2)) return false;
  n=(header[0]<<8)|header[1];
  if(n>512 || !readAll(s,data,n) || !readAll(s,tag,32)) return false;
  if(tcpMode==TCP_OPEN){
    // Require an explicit open-mode client, never accept a failed password.
    const uint8_t openTag[32]={'O','P','E','N'};
    return !memcmp(tag,openTag,sizeof openTag);
  }
  br_hmac_key_context key;
  br_hmac_context h;
  br_hmac_key_init(&key,&br_sha256_vtable,tcpMode==TCP_PASSWORD?tcpKey:cfg.key,32);
  br_hmac_init(&h,&key,32);
  br_hmac_update(&h,challenge,16);
  br_hmac_update(&h,header,2);
  br_hmac_update(&h,data,n);
  br_hmac_out(&h,expected);
  volatile uint8_t diff=0;
  for(int i=0;i<32;i++) diff |= tag[i]^expected[i];
  return !diff;
}
bool forwardBlock(WiFiClient &s,uint8_t *p,size_t n) {
  while(n) {
    uint32_t start=millis();
    drain();
    while(paused && !fault && s.connected() && millis()-start<120000) {
      delay(1); drain();
    }
    if(fault || paused || !s.connected()) return false;
    size_t k=n>8?8:n;
    if(Serial.write(p,k)!=k) return false;
    Serial.flush(); // bound bytes already in flight when XOFF arrives
    p+=k; n-=k; yield();
  }
  drain();
  return !fault;
}
void session(WiFiClient &s) {
  static uint8_t data[512];
  uint16_t n;
  bool started=false;
  s.setNoDelay(true);
  if(tcpMode==TCP_DISABLED)return;
  if(tcpMode==TCP_PASSWORD){
    if(s.write((const uint8_t*)"FCB2",4)!=4 || s.write(tcpSalt,12)!=12)return;
  }else if(tcpMode==TCP_OPEN){
    if(s.write((const uint8_t*)"FREECUT-OPEN-v01",16)!=16)return;
  }
  while(s.connected()) {
    if(!frame(s,data,n)) break;
    if(fault) { s.write('F'); return; }
    if(!n) { s.write(paused?'P':'K'); return; } // probe or end
    if(n==1 && data[0]==' ' && !started) {
      drain();
      uint32_t before=received;
      Serial.write(' '); Serial.flush(); delay(25); drain();
      s.write(received==before+1 && lastByte==' '?'L':'E');
      return;
    }
    if((!started && (n<3 || memcmp(data,"IN;",3))) || data[n-1]!=';') break;
    started=true;
    if(!forwardBlock(s,data,n) || s.write('K')!=1) break;
  }
  if(started) fault=true; // never replay an interrupted job
}
#include <ESP8266WebServer.h>
#include <LittleFS.h>
#include "page.h"
ESP8266WebServer http(80);
bool online=false, portal=false, pending=false, mounted=false;
uint32_t offlineAt=0, tryingAt=0, lastMove=0;
String webKey,apKey,nonce,jobId,trialName,trialPass;
String hexstr(const uint8_t *p,int n){
  String s; s.reserve(2*n);
  while(n--){const char *digits="0123456789abcdef";s+=digits[*p>>4];s+=digits[*p++&15];}
  return s;
}
String mac(const uint8_t *k,int n,const String &data){
  br_hmac_key_context key; br_hmac_context h; uint8_t hash[32];
  br_hmac_key_init(&key,&br_sha256_vtable,k,n);
  br_hmac_init(&h,&key,32);br_hmac_update(&h,data.c_str(),data.length());br_hmac_out(&h,hash);
  return hexstr(hash,32);
}
void rotate(){
  uint8_t bytes[16];
  if(os_get_random(bytes,sizeof bytes)) { fault=true; nonce=""; }
  else nonce=hexstr(bytes,16);
}
void reply(int code,const String &msg){
  http.sendHeader("Cache-Control","no-store");
  http.send(code,"text/plain",msg);
}
const char setupPage[] PROGMEM=R"HTML(<!doctype html><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Freecut setup</title><style>body{font:17px system-ui;background:#edf4f0;color:#123630;max-width:400px;margin:8vh auto;padding:22px}input,button{box-sizing:border-box;width:100%;padding:13px;border:1px solid #819d96;border-radius:10px;margin:7px 0 20px;font:inherit}button{background:#13594e;color:white}</style>
<b>FREECUT / WI-FI</b><h1>Connect the cutter</h1><p>Use a 2.4 GHz network. Cutting is disabled during setup.</p>
<form><label>Network name<input name="ssid" required maxlength="32"></label><label>Wi-Fi password<input name="pass" type="password" required minlength="8" maxlength="63"></label><button>Connect</button></form><p id="msg">After connection, rejoin your home network and open http://cricut-web.local.</p>
<script>document.querySelector('form').onsubmit=async e=>{e.preventDefault();let m=document.querySelector('#msg');m.textContent='Trying network. If this hotspot closes, rejoin home Wi-Fi and open http://cricut-web.local. Otherwise retry in 30 seconds.';try{let r=await fetch('/wifi',{method:'POST',headers:{'X-Setup':'1'},body:new URLSearchParams(new FormData(e.target))});if(!r.ok)m.textContent=await r.text()}catch{}};</script>)HTML";
// Only complete commands enter the UART. The next file offset survives a soft stop.
enum State {IDLE, UPLOAD, READY, RUN, STOPPING, HELD, DONE};
State state=IDLE;
const char *names[]={"idle","upload","ready","running","stopping","stopped","sent"};
File job;
size_t countBytes=0,total=0;
int x=0,y=0;
extern String manual;
bool busy(){return manual.length() || state==RUN || state==STOPPING || state==HELD;}
bool valid(const String &line){
  if(line=="IN;") return true;
  if(line.length()==4 && line.startsWith("VS") && line[2]>='1'&&line[2]<='9' && line.endsWith(";"))return true;
  if(line=="FS10;" || (line.length()==4 && line.startsWith("FS") && line[2]>='1'&&line[2]<='9' && line.endsWith(";")))return true;
  if(!(line.startsWith("PU")||line.startsWith("PD")) || !line.endsWith(";"))return false;
  int i=line.indexOf(',');
  if(i<3 || i>7 || int(line.length())-i<3 || int(line.length())-i>6)return false;
  for(int j=2;j<int(line.length())-1;j++) if(j!=i && !isDigit(line[j])) return false;
  return line.substring(2,i).toInt()<=32000 && line.substring(i+1).toInt()<=4800;
}
String readLine(){
  String line;
  while(job.available() && line.length()<18){
    int c=job.read(); if(c<0) return "";
    line+=char(c); if(c==';')return line;
  }
  return "";
}
bool checkFile(){
  job=LittleFS.open("/cut","r");
  if(!job||job.size()!=total)return false;
  br_sha256_context h; br_sha256_init(&h); uint8_t digest[32];
  int i=0;String line;
  while(job.available()){
    line=readLine();
    if(!valid(line) || ((i==0)!=(line=="IN;")) || (i==1&&!line.startsWith("VS")) || (i==2&&!line.startsWith("FS")))return false;
    br_sha256_update(&h,line.c_str(),line.length());
    if((++i%64)==0){drain();yield();}
  }
  br_sha256_out(&h,digest);
  return i>=4 && line=="PU0,0;" && jobId==hexstr(digest,32) && job.seek(0);
}
String out;
unsigned offset=0;
void tick(){
  if(fault || (state!=RUN && state!=STOPPING))return;
  if(paused){ if(millis()-lastMove>120000)fault=true;return; }
  lastMove=millis();
  if(!out.length()){
    if(!job.available()){state=DONE;job.close();return;}
    if(state==STOPPING)out="PU"+String(x)+","+String(y)+";";
    else{
      out=readLine();
      if(!valid(out)){fault=true;return;}
      if(out.startsWith("P")){x=out.substring(2).toInt();y=out.substring(out.indexOf(',')+1).toInt();}
    }
  }
  size_t k=std::min(size_t(8),out.length()-size_t(offset));
  if(Serial.write((const uint8_t*)out.c_str()+offset,k)!=k){fault=true;return;}
  Serial.flush();offset+=k;drain();
  if(offset==out.length()){
    if(state==STOPPING && countBytes==job.position())state=HELD;
    else countBytes=job.position();
    out="";offset=0;
  }
}
void stopWeb(){
  if(state==RUN)state=STOPPING;
}
String browserToken;
uint32_t loginTime=0;
bool triedLogin=false;
const char defaultWeb[]="freecut123";
const char defaultAP[]="setup1234";
String hashText(const String &value){
  br_sha256_context h; br_sha256_init(&h);uint8_t d[32];
  br_sha256_update(&h,value.c_str(),value.length());br_sha256_out(&h,d);
  return hexstr(d,32);
}
bool same(const String &a,const String &b){
  if(a.length()!=b.length())return false;
  volatile uint8_t diff=0;
  for(unsigned i=0;i<a.length();++i)diff|=a[i]^b[i];
  return !diff;
}
bool printable(const String &s,int minLen,int maxLen){
  if(int(s.length())<minLen || int(s.length())>maxLen)return false;
  for(unsigned i=0;i<s.length();i++)if(s[i]<32 || s[i]>126)return false;
  return true;
}
void usePasswords(String w,String a,String salt){
  webKey=w;apKey=a;
  browserToken=mac(cfg.key,32,"browser:"+w+":"+salt);
}
String revision;
// A separate signed record keeps FC01, Wi-Fi and web credentials intact.
bool validTcp(const String &v){
  if(v=="open" || v=="legacy")return true;
  if(v.length()!=88)return false;
  for(unsigned i=0;i<v.length();++i)if(!isxdigit(v[i]))return false;
  return true;
}
void applyTcp(const String &v){
  if(v=="open"){tcpMode=TCP_OPEN;return;}
  if(v=="legacy"){tcpMode=TCP_LEGACY;return;}
  for(unsigned i=0;i<44;i++){
    uint8_t b=strtoul(v.substring(2*i,2*i+2).c_str(),nullptr,16);
    if(i<12)tcpSalt[i]=b;else tcpKey[i-12]=b;
  }
  tcpMode=TCP_PASSWORD;
}
void loadTcp(){
  if(!mounted){tcpMode=TCP_DISABLED;return;}
  if(!LittleFS.exists("/tcp"))return;
  tcpMode=TCP_DISABLED;
  File f=LittleFS.open("/tcp","r");
  if(!f || f.size()>154)return;
  String v=f.readStringUntil('\n'),tag=f.readStringUntil('\n');
  if(validTcp(v) && tag.length()==64 && same(tag,mac(cfg.key,32,"tcp:"+v)))applyTcp(v);
}
bool saveTcp(const String &v){
  if(!mounted || !validTcp(v))return false;
  String tag=mac(cfg.key,32,"tcp:"+v);
  String body=v+"\n"+tag+"\n";
  if(tag.length()!=64 || body.length()!=v.length()+66)return false;
  File f=LittleFS.open("/tcp.tmp","w");
  if(!f)return false;
  bool ok=f.print(body)==body.length();
  f.close();
  if(!ok || !LittleFS.rename("/tcp.tmp","/tcp"))return false;
  applyTcp(v);
  return true;
}
void readPasswords(){
  revision="initial";
  usePasswords(hashText(String("freecut:")+defaultWeb),defaultAP,revision);
  if(!mounted||!LittleFS.exists("/access"))return;
  File f=LittleFS.open("/access","r");
  if(!f){fault=true;return;}
  String w=f.readStringUntil('\n'),a=f.readStringUntil('\n'),r=f.readStringUntil('\n'),tag=f.readStringUntil('\n');
  f.close();
  if(w.length()!=64||!printable(a,8,63)||!r.length()||!same(tag,mac(cfg.key,32,w+"\n"+a+"\n"+r))){fault=true;return;}
  revision=r;usePasswords(w,a,r);
}
bool savePasswords(const String &w,const String &a,const String &r){
  if(!mounted)return false;
  String s=w+"\n"+a+"\n"+r;
  s+="\n"+mac(cfg.key,32,s)+"\n";
  File f=LittleFS.open("/access.tmp","w");
  if(!f)return false;
  bool ok=f.print(s)==s.length();f.close();
  if(!ok||!LittleFS.rename("/access.tmp","/access"))return false;
  revision=r;usePasswords(w,a,r);return true;
}
String signWith(const String &key,const String &body){
  return mac((const uint8_t*)key.c_str(),key.length(),nonce+":"+body);
}
bool authorized(const String &body){
  return online&&!portal&&nonce.length()&&same(http.header("X-Sign"),signWith(browserToken,body));
}
void login(){
  if(!online||portal||!nonce.length()){reply(503,"Offline");return;}
  if(triedLogin && millis()-loginTime<800){reply(429,"Wait a second and try again.");return;}
  triedLogin=true;loginTime=millis();
  if(!same(http.header("X-Sign"),signWith(webKey,"login"))){reply(403,"Incorrect web password.");return;}
  rotate();reply(200,browserToken);
}
void monitor(){
  if(!authorized("monitor")){reply(403,"Sign in again.");return;}
  String tail;tail.reserve(logUsed);
  for(unsigned i=0;i<logUsed;i++)tail+=rxLog[(logPos+sizeof rxLog-logUsed+i)%sizeof rxLog];
  reply(200,tail);
}
void info(){
  if(!authorized("info")){reply(403,"Sign in again.");return;}
  String ss=WiFi.SSID();
  FSInfo fs{};
  unsigned freeKiB=mounted && LittleFS.info(fs)?(fs.totalBytes-fs.usedBytes)/1024:0;
  String diag=String(millis()/1000)+","+String(freeKiB)+","+String(ESP.getFlashChipRealSize()/1024)+","+String(received)+","+(fault?"Fault":paused?"XOFF":"Ready");
  String data=WiFi.localIP().toString()+"\n"+WiFi.macAddress()+"\n"+String(WiFi.RSSI())+"\n"+String(ESP.getFreeHeap())+"\n"+String(ESP.getChipId(),HEX)+"\n"+tcpName()+"\n"+diag+"\n"+ss;
  reply(200,data);
}
void connectTo(const String&,const String&);
void change(){
  String b=http.arg("plain");
  if(b.length()>180||!authorized(b)){reply(403,"Sign in again.");return;}
  if(busy()||pending){reply(409,"Finish or discard the current job first.");return;}
  rotate();
  if(!nonce.length()){reply(500,"Restart the bridge.");return;}
  if(b=="reboot"){
    reply(200,"Restarting the bridge.");delay(300);ESP.restart();return;
  }
  if(b.startsWith("tcp:")){
    String value=b.substring(4);
    if(!validTcp(value)){reply(400,"Invalid serial bridge setting.");return;}
    if(!saveTcp(value)){reply(500,"Cannot save bridge setting.");return;}
    reply(200,tcpName());return;
  }
  if(b.startsWith("wifi:")){
    int mid=b.indexOf('\n',5);
    if(mid<=5||mid>37||!mounted){reply(400,"Check the network name and storage.");return;}
    String s=b.substring(5,mid),p=b.substring(mid+1);
    if(p.length()<8||p.length()>63){reply(400,"Use an 8–63 byte Wi-Fi password.");return;}
    trialName=s;trialPass=p;
    reply(200,"Connecting. If it fails, the previous network will be tried in 30 seconds.");
    delay(350);pending=true;tryingAt=millis();
    server.stop();MDNS.close();online=false;offlineAt=millis();
    connectTo(s,p);return;
  }
  bool ok=false;
  if(b.startsWith("web:") && b.length()==68){
    for(int i=4;i<68;i++)if(!isxdigit(b[i])){reply(400,"Invalid password data.");return;}
    ok=savePasswords(b.substring(4),apKey,nonce);
  }else if(b.startsWith("hotspot:") && printable(b.substring(8),8,63)){
    ok=savePasswords(webKey,b.substring(8),revision);
  }else{reply(400,"Invalid setting.");return;}
  reply(ok?200:500,ok?"Saved.":"Cannot save settings. Check storage.");
}
String manual;
size_t manualPos=0;
void pumpManual(){
  if(!manual.length()||fault)return;
  if(paused){if(millis()-lastMove>120000)fault=true;return;}
  lastMove=millis();
  size_t k=std::min(size_t(8),size_t(manual.length())-manualPos);
  if(Serial.write((const uint8_t*)manual.c_str()+manualPos,k)!=k){fault=true;return;}
  Serial.flush();drain();manualPos+=k;
  if(manualPos==manual.length()){manual="";manualPos=0;}
}
void consoleCommand(){
  String b=http.arg("plain");
  if(!authorized("console:"+b)){reply(403,"Sign in again.");return;}
  if(busy()||state==UPLOAD||state==READY||fault||pending||paused){
    reply(409,"Bridge unavailable or job queued.");return;
  }
  if(!printable(b,1,1024)||!b.endsWith(";")){
    reply(400,"Use up to 1024 printable ASCII characters ending in ;");return;
  }
  rotate();if(!nonce.length()){reply(500,"Restart bridge.");return;}
  manual=b;manualPos=0;lastMove=millis();
  reply(200,"Queued");
}

void statusPage(){
  if(!online){reply(503,"Offline");return;}
  String info=String(fault?"fault":manual.length()?"console":names[state])+" "+String(countBytes)+" "+String(total)+" "+nonce+" "+String(WiFi.RSSI())+" "+String(paused?1:0)+" "+jobId;
  reply(200,info);
}
void control(){
  if(!online||portal||fault||!nonce.length()){reply(409,"Unavailable. Inspect the machine.");return;}
  String body=http.arg("plain");
  if(body.length()>1200){reply(413,"Chunk too large");return;}
  if(!authorized(body)){reply(403,"Check the web password or refresh status.");return;}
  rotate();
  if(fault){reply(500,"Random source failed");return;}
  if(body=="stop" && state==RUN)stopWeb();
  else if(body=="resume:"+jobId && state==HELD){state=RUN;lastMove=millis();}
  else if(body=="discard" && state==HELD){job.close();state=IDLE;jobId="";countBytes=total=0;}
  else if(busy()){reply(409,"Job active");return;}
  else if(body.startsWith("begin:") && body.length()==70 && mounted){
    job.close();job=LittleFS.open("/cut","w");
    if(!job){reply(500,"Storage unavailable");return;}
    jobId=body.substring(6);state=UPLOAD;countBytes=total=0;
  }else if(state==UPLOAD && body.startsWith("data:"+String(total)+":")){
    int start=body.indexOf(':',5)+1;
    size_t len=body.length()-start;
    if(!len||total+len>163840||job.write((const uint8_t*)body.c_str()+start,len)!=len){
      state=IDLE;job.close();reply(413,"Job too large or storage full");return;
    }
    total+=len;
  }else if(state==UPLOAD && body=="finish"){
    job.close();
    if(!checkFile()){job.close();state=IDLE;reply(400,"Command or checksum error");return;}
    state=READY;
  }else if(state==READY && body=="start:"+jobId){
    x=y=0;state=RUN;lastMove=millis();
  }else {reply(409,"Unexpected operation. Check job and storage.");return;}
  statusPage();
}
void connectTo(const String &ssid,const String &pass){
  WiFi.disconnect(false);
  if(ssid.length()) WiFi.begin(ssid.c_str(),pass.c_str());
}
void wifiForm(){
  if(busy() && state!=HELD){reply(409,"Busy");return;}
  if(!portal || http.client().localIP()!=WiFi.softAPIP() || http.header("X-Setup")!="1" || pending){
    reply(403,"Wait until setup is available.");return;
  }
  String s=http.arg("ssid"),p=http.arg("pass");
  if(!s.length() || s.length()>32 || p.length()<8 || p.length()>63){
    reply(400,"Use a 1-32 byte name and an 8-63 byte password.");return;
  }
  trialName=s;trialPass=p;pending=true;
  reply(200,"Trying network");delay(80);tryingAt=millis();
  connectTo(s,p);
}
void setup(){
  Serial.begin(9600,SERIAL_8N1,SERIAL_FULL,2);
  Serial.setDebugOutput(false);WiFi.persistent(false);
  if(!ESP.flashRead(0xFB000,reinterpret_cast<uint32_t*>(&cfg),sizeof cfg) ||
     memcmp(cfg.magic,"FC01",4) || cfg.ssid[32] || cfg.pass[63]){
    WiFi.mode(WIFI_OFF);while(true) delay(1000);
  }

  mounted=LittleFS.begin();
  if(mounted){
    File f=LittleFS.open("/wifi","r");
    Config alt;
    if(f && f.read((uint8_t*)&alt,sizeof alt)==sizeof alt && !memcmp(alt.key,cfg.key,32)
       && !alt.ssid[32] && !alt.pass[63])cfg=alt;
    f.close();LittleFS.remove("/cut");
  }
  readPasswords();
  loadTcp();
  http.on("/login",HTTP_POST,login);
  http.on("/monitor",HTTP_POST,monitor);
  http.on("/info",HTTP_POST,info);
  http.on("/settings",HTTP_POST,change);
  http.on("/console",HTTP_POST,consoleCommand);
  http.collectHeaders("X-Setup","X-Sign");
  http.on("/",HTTP_GET,[](){
    http.sendHeader("Cache-Control","no-store");
    http.sendHeader("X-Frame-Options","DENY");
    if(portal){http.send_P(200,"text/html",setupPage);return;}
    http.sendHeader("Content-Encoding","gzip");
    http.send_P(200,"text/html; charset=utf-8",(const char*)page,sizeof page);
  });
  http.on("/wifi",HTTP_POST,wifiForm);
  http.on("/status",HTTP_GET,statusPage);
  http.on("/control",HTTP_POST,control);
  WiFi.mode(WIFI_STA);WiFi.hostname("cricut-web");WiFi.setAutoReconnect(true);
  connectTo(cfg.ssid,cfg.pass);offlineAt=millis();
}
void loop(){
  drain();tick();pumpManual();
  if(WiFi.status()!=WL_CONNECTED || (pending && WiFi.SSID()!=trialName)){
    if(online){
      stopWeb();server.stop();MDNS.close();http.stop();online=false;offlineAt=millis();
    }
    if(pending && millis()-tryingAt>30000){
      pending=false;trialPass="";connectTo(cfg.ssid,cfg.pass);
    }
    if(!portal && !pending && (!cfg.ssid[0] || millis()-offlineAt>=45000)){
      WiFi.mode(WIFI_AP_STA);
      String ssid="Freecut-Setup-"+String(ESP.getChipId(),HEX);
      portal=WiFi.softAP(ssid.c_str(),apKey.c_str(),1,false,1);
      if(portal)http.begin();
    }
    if(portal)http.handleClient();
    delay(1);return;
  }
  if(!online){
    http.stop();
    if(pending){
      trialName.toCharArray(cfg.ssid,sizeof cfg.ssid);
      trialPass.toCharArray(cfg.pass,sizeof cfg.pass);
      File f=LittleFS.open("/new","w");
      bool ok=f && f.write((const uint8_t*)&cfg,sizeof cfg)==sizeof cfg;
      f.close();if(!ok||!LittleFS.rename("/new","/wifi"))fault=true;
      trialPass="";pending=false;
    }
    if(portal){http.stop();WiFi.softAPdisconnect(true);portal=false;}
    rotate();http.begin();server.begin();MDNS.begin("cricut-web");online=true;
  }
  MDNS.update();http.handleClient();
  if(!online)return;
  WiFiClient s=server.accept();
  if(s){
    if(!busy() && state!=UPLOAD && state!=READY)session(s);
    else s.write('B');
    s.stop();
  }
  delay(1);
}
