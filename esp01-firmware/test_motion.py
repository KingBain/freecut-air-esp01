"""Compile the real streaming loop with a RAM file and virtual UART (g++)."""
import subprocess, tempfile
from pathlib import Path
src=Path(__file__).with_name('src').joinpath('main.cpp').read_text()
stub=r'''
#include <cstdint>
#include <cctype>
#include <string>
#include <cassert>
using std::size_t;
using std::operator+;
struct String:std::string {
 using std::string::string;
 using std::string::operator=;
 String(std::string a):std::string(a){}
 String(int a):std::string(std::to_string(a)){}
 bool startsWith(String p)const{return find(p)==0;}
 bool endsWith(String p)const{return size()>=p.size()&&substr(size()-p.size())==p;}
 int indexOf(char c)const{return (int)find(c);}
 String substring(int start)const{return substr(start);}
 String substring(int start,int end)const{return substr(start,end-start);}
 int toInt()const{return atoi(c_str());}
};
bool isDigit(char c){return isdigit(c);}
struct File{
 std::string data;
 size_t pos=0;
 size_t position(){return pos;}
 int read(){return data[pos++];}
 bool available(){return pos<data.size();}
 void close(){}
};
struct Wire{
 std::string buf;
 size_t write(const uint8_t* p,size_t n){assert(n<=8);buf.append((const char*)p,n);return n;}
 void flush(){}
}Serial;
uint32_t now=0,lastMove=0;
uint32_t millis(){return now;}
bool fault=false,paused=false;
void drain(){}
'''
test=r'''
int main(){
 assert(!valid("PD32001,4800;")&&!valid("PU0,4801;")&&!valid("FS0;"));
 assert(valid("PD32000,4800;"));
 job.data="IN;VS1;FS1;PU200,200;PD600,200;PU0,0;";
 state=RUN;paused=true;tick();assert(Serial.buf.empty());paused=false;
 for(int i=0;i<5;i++)tick();
 assert(Serial.buf=="IN;VS1;FS1;PU200,200;");
 tick();assert(offset==8);
 stopWeb();paused=true;tick();assert(offset==8);
 paused=false;for(int i=0;i<5;i++)tick();
 assert(state==HELD && Serial.buf=="IN;VS1;FS1;PU200,200;PD600,200;PU600,200;");
 assert(countBytes==job.data.find("PU0,0;"));
 state=RUN;for(int i=0;i<3;i++)tick();
 assert(state==DONE && Serial.buf=="IN;VS1;FS1;PU200,200;PD600,200;PU600,200;PU0,0;");
 assert(countBytes==job.data.size());
 manual="VS1;PU200,200;";Serial.buf.clear();assert(busy());
 paused=true;pumpManual();assert(Serial.buf.empty());paused=false;
 pumpManual();assert(manualPos==8);pumpManual();assert(!busy() && Serial.buf=="VS1;PU200,200;");
 state=RUN;paused=true;now=120001;tick();assert(fault);
}
'''
with tempfile.TemporaryDirectory() as tmp:
    exe=Path(tmp)/'motion'
    code=stub+src[src.index('enum State'):src.index('bool checkFile')]+src[src.index('String out;'):src.index('String browserToken;')]+src[src.index('String manual;\nsize_t'):src.index('void consoleCommand')]+test
    subprocess.run(['g++','-std=c++17','-x','c++','-o',exe,'-'],input=code,text=True,check=True)
    subprocess.run([exe],check=True)
print('Streaming loop passed')
