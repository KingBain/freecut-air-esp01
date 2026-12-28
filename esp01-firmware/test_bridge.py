import hashlib, hmac, json, socket, unittest
import send, flash

def fixture(body):
    m=dict(speed=4,pressure=6,body_bytes=len(body),body_sha256=hashlib.sha256(body).hexdigest())
    return b'FCJ1 '+json.dumps(m).encode()+b';\r\n'+body

class Bridge(unittest.TestCase):
    def test_layout(self):
        b=flash.config('wifi','password',bytes(range(32)))
        self.assertEqual((len(b),b[:9],b[37:46],b[101:133]),(136,b'FC01wifi\0',b'password\0',bytes(range(32))))
    def test_frames(self):
        raw=fixture(b'IN;\r\nVS4;\r\nFS6;\r\n'+b'PU30,40;\r\nPD32000,4800;\r\n'*100+b'PU0,0;\r\n')
        _,blocks=send.job(raw)
        self.assertGreater(len(blocks),1)
        self.assertTrue(all(0<len(b)<=512 and b.endswith(b';') for b in blocks))
        self.assertEqual(b'\n'.join(blocks),raw.partition(b'\n')[2].replace(b'\r',b'').strip())
    def test_invalid(self):
        raw=fixture(b'IN;\nVS4;\nFS6;\nPU0,0;')
        for bad in [raw[:-1],raw.replace(b'VS4',b'VS5'),fixture(b'IN;\nVS4;\nFS6;\nPD0,4801;\nPU0,0;'),fixture(b'IN;\nVS4;\nFS6;\nPD2,3;')]:
            with self.assertRaises(ValueError):
                send.job(bad)
    def test_access_modes(self):
        a,b=socket.socketpair()
        with a,b:
            salt=bytes(range(12))
            b.sendall(b'FCB2'+salt)
            self.assertEqual(send.negotiate(a,'bridge-test'),hashlib.pbkdf2_hmac('sha256',b'bridge-test',salt,100000))
            b.sendall(b'FREECUT-OPEN-v01'+bytes(16)+b'K')
            self.assertEqual(send.frame(a,send.negotiate(a,''),b''),b'K')
            self.assertEqual(send.exact(b,34),bytes(2)+b'OPEN'+bytes(28))
            b.sendall(b'FCB2'+salt)
            with self.assertRaises(ValueError):send.negotiate(a,'')
    def test_socket(self):
        a,b=socket.socketpair()
        with a,b:
            for data,status in [(b'IN;',b'K'),(b' ',b'L'),(b'',b'P')]:
                b.sendall(b'N'*16+status)
                self.assertEqual(send.frame(a,b'k'*32,data),status)
                msg=len(data).to_bytes(2,'big')+data
                self.assertEqual(send.exact(b,len(msg)+32),msg+hmac.new(b'k'*32,b'N'*16+msg,'sha256').digest())
            b.sendall(b'N'*16+b'F')
            with self.assertRaises(ValueError):
                send.frame(a,b'k'*32,b'')
if __name__=='__main__':
    unittest.main()
