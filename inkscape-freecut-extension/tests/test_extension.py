"""Run using Python with inkex 1.4+ on PYTHONPATH. All network tests are loopback only."""
import hashlib, hmac, io, os, socket, sys, tempfile, threading, unittest
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import freecut_wifi as f
from lxml import etree

def doc(content, view='0 0 12 12',height=12):
    return f.inkex.load_svg((f'<svg xmlns="http://www.w3.org/2000/svg" width="12in" height="{height}in" viewBox="{view}">'+content+'</svg>').encode()).getroot()

def paths(content):
    return f.outlines(doc(content),'all',12,False)

def receive(conn,n):
    buf=b''
    while len(buf)<n:
        part=conn.recv(n-len(buf))
        if not part: raise EOFError()
        buf+=part
    return buf

class Esp:
    def __init__(self,sessions,answer=b'K',mode='legacy'):
        self.mode=mode
        self.key=os.urandom(32)
        self.data=[]
        self.error=None
        self.count=sessions
        self.answer=answer
    def __enter__(self):
        self.sock=socket.socket()
        self.sock.bind(('127.0.0.1',0))
        self.sock.listen()
        self.sock.settimeout(3)
        self.port=self.sock.getsockname()[1]
        self.thread=threading.Thread(target=self.run,daemon=True)
        self.thread.start()
        return self
    def run(self):
        try:
            for _ in range(self.count):
                c,_=self.sock.accept()
                with c:
                    c.settimeout(3)
                    if self.mode=='password':
                        salt=os.urandom(12)
                        c.sendall(b'FCB2'+salt)
                        self.key=hashlib.pbkdf2_hmac('sha256',b'correct-test',salt,100000)
                    elif self.mode=='open':c.sendall(b'FREECUT-OPEN-v01')
                    while True:
                        challenge=os.urandom(16)
                        c.sendall(challenge[:6]);c.sendall(challenge[6:])
                        head=receive(c,2)
                        length=int.from_bytes(head,'big')
                        assert length<=512
                        block=receive(c,length)
                        sig=receive(c,32)
                        expected=b'OPEN'+bytes(28) if self.mode=='open' else hmac.digest(self.key,challenge+head+block,'sha256')
                        if not hmac.compare_digest(expected,sig):
                            break
                        assert not block or block.endswith(b';')
                        if block:
                            assert self.data or block.startswith(b'IN;')
                            self.data.append(block)
                        c.sendall(self.answer)
                        if not block:break
        except Exception as e:self.error=e
    def __exit__(self,*args):
        self.thread.join(4);self.sock.close()
        if self.error:raise self.error

class Tests(unittest.TestCase):
    def test_descriptor(self):
        rng=Path(f.inkex.__file__).parent/'tester'/'inkscape.extension.rng'
        if not rng.exists():self.skipTest('Inkscape schema unavailable')
        etree.RelaxNG(etree.parse(str(rng))).assertValid(etree.parse(str(ROOT/'freecut_wifi.inx')))
    def test_mm_page(self):
        d=f.inkex.load_svg(str(ROOT/'Test-square.svg')).getroot()
        self.assertEqual(f.outlines(d,'all',12,False)[0],[(400,400),(800,400),(800,800),(400,800),(400,400)])
    def test_star_shape(self):
        d=doc('<polygon points="100,0 127,66 200,73 145,120 162,190 100,152 38,190 55,120 0,73 73,66"/>','0 0 1200 1200')
        line=f.outlines(d,'all',12,False)[0]
        self.assertEqual((len(line),max(x for x,y in line),line[0],line[-1]),(11,800,(400,0),(400,0)))
    def test_transform_selection(self):
        d=doc('<g id="grp" transform="translate(11 21)"><path id="one" transform="scale(2)" d="M0 0L1 2"/></g><line x1="10" y1="20" x2="11" y2="22" stroke="red"/>','10 20 12 12')
        d.selection.set('grp','one')
        self.assertEqual(f.outlines(d,'selected',12,False),[[(400,400),(1200,2000)]])
        self.assertEqual(f.outlines(d,'selected',12,True),[[(1200,400),(400,2000)]])
    def test_compound(self):
        p=paths('<path d="M1,1 h1 v1 z M3,4 v1"/>')
        cmds=list(f.commands(p,3,6,2))
        self.assertEqual(cmds[:5],['IN;','VS3;','FS6;','PU400,4400;','PD400,4000;'])
        self.assertEqual(cmds.count('PU1600,3600;'),2)
        self.assertEqual(cmds[-1],'PU0,0;')
    def test_curves_hidden(self):
        p=paths('<g style="display:none"><rect width="15" height="42"/></g><ellipse cx="4" cy="3" rx="1" ry="1"/><path d="M2,2 C3 2 1 4 3 2 Q2 1 1 3"/>')
        self.assertEqual(len(p),2)
        self.assertGreater(len(p[0]),32)
        self.assertEqual(p[0][0],p[0][-1])
    def test_mat_limits(self):
        d=doc('<path d="M1,2L1,20"/>','0 0 12 24',24)
        self.assertRaises(ValueError,f.outlines,d,'all',12,False)
        self.assertEqual(f.outlines(d,'all',24,False)[0][-1],(400,8000))
    def test_rejections(self):
        self.assertRaises(ValueError,f.outlines,doc('<path d="M1 1L2 2"/>'),'selected',12,False)
        for element in ['<text x="1" y="2">test</text>','<path d="M1 1L-1 2"/>','<path d="M1 1L2 2" clip-path="url(#clip)"/>','<use href="#abc"/>']:
            self.assertRaises(ValueError,paths,element)
    def test_no_connect(self):
        with patch.object(f.socket,'create_connection',side_effect=AssertionError),patch.object(f.inkex,'errormsg') as message:
            output=io.BytesIO()
            f.Freecut().run(['--action=dry','--id=square',str(ROOT/'Test-square.svg')],output=output)
            self.assertIn('Left 1.000',message.call_args.args[0])
            self.assertEqual(output.getvalue(),b'')
    def run_action(self,esp,action,approve):
        with tempfile.TemporaryDirectory() as td:
            key=Path(td)/'bridge.key'
            key.write_bytes(esp.key)
            svg=Path(td)/'drawing.svg'
            svg.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="12in" height="12in" viewBox="0 0 12 12"><circle id="a" cx="6" cy="6" r="4"/></svg>')
            with patch.object(f,'confirm',return_value=approve) as dialog,patch.object(f.inkex,'errormsg'):
                output=io.BytesIO()
                f.Freecut().run(['--action='+action,'--id=a','--host=127.0.0.1','--port='+str(esp.port),'--keyfile='+str(key),str(svg)],output=output)
                self.assertEqual(output.getvalue(),b'')
                self.assertEqual(dialog.called,action=='cut')
    def test_check(self):
        with Esp(1) as esp:self.run_action(esp,'check',False)
        self.assertFalse(esp.data)
    def test_cancel(self):
        with Esp(1) as esp:self.run_action(esp,'cut',False)
        self.assertFalse(esp.data)
    def test_send(self):
        with Esp(2) as esp:self.run_action(esp,'cut',True)
        stream=b'\n'.join(esp.data)
        self.assertTrue(stream.startswith(b'IN;\nVS3;\nFS3;'))
        self.assertGreater(len(esp.data),1)
        self.assertTrue(stream.endswith(b'PU0,0;'))
    def test_new_modes(self):
        for mode,secret in [('password','correct-test'),('open','')]:
            with Esp(2,mode=mode) as esp:
                self.assertEqual(f.transfer('127.0.0.1',esp.port,secret),b'K')
                f.transfer('127.0.0.1',esp.port,secret,[b'IN;',b'PU0,0;'])
            self.assertEqual(esp.data,[b'IN;',b'PU0,0;'])
    def test_wrong_password(self):
        with Esp(1,mode='password') as esp:
            self.assertRaises(ValueError,f.transfer,'127.0.0.1',esp.port,'wrong-test')
        self.assertFalse(esp.data)
    def test_no_fallback(self):
        for greeting,secret in [(b'FCB2'+bytes(12),''),(b'FREECUT-OPEN-v01','correct-test'),(bytes(16),'')]:
            with patch.object(f,'exact',return_value=greeting):
                self.assertRaises(ValueError,f.negotiate,None,secret)
    def test_bad_key(self):
        with Esp(1) as esp:
            self.assertRaises(ValueError,f.transfer,'127.0.0.1',esp.port,b'0'*32)
        self.assertFalse(esp.data)
    def test_fault(self):
        with Esp(1,b'F') as esp:
            self.assertRaisesRegex(ValueError,'fault',f.transfer,'127.0.0.1',esp.port,esp.key)

if __name__=='__main__':unittest.main(verbosity=2)
