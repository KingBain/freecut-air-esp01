"""Transfer Freecut Air FCJ1 files to your ESP-01S. Python 3.9+."""
import argparse, hashlib, hmac, json, re, socket, sys
from pathlib import Path

def job(raw):
    head, sep, body = raw.partition(b'\n')
    head = head.removesuffix(b'\r')
    if not sep or not head.startswith(b'FCJ1 ') or not head.endswith(b';'):
        raise ValueError('Expected an FCJ1 header.')
    m = json.loads(head[5:-1])
    if not isinstance(m,dict) or m.get('body_bytes') != len(body):
        raise ValueError('Body length mismatch.')
    if 'body_sha256' in m and hashlib.sha256(body).hexdigest()!=m['body_sha256']:
        raise ValueError('Checksum mismatch.')
    lines = [line.strip() for line in body.splitlines() if line.strip()]
    if len(lines)<4 or lines[0]!=b'IN;' or lines[-1]!=b'PU0,0;':
        raise ValueError('Missing initialization or final parking command.')
    if lines[1:3]!=[f"VS{m.get('speed')};".encode(),f"FS{m.get('pressure')};".encode()]:
        raise ValueError('Settings mismatch.')
    blocks, buf = [], b''
    for i,line in enumerate(lines):
        if i and not re.fullmatch(rb'VS[1-9];|FS(?:10|[1-9]);',line):
            pos = re.fullmatch(rb'P[UD]([0-9]{1,5}),([0-9]{1,4});',line)
            if not pos or int(pos[1])>32000 or int(pos[2])>4800:
                raise ValueError(f'Invalid command or coordinates on body line {i+1}.')
        if len(buf)+len(line)+1>512:
            blocks.append(buf)
            buf=b''
        buf += (b'\n' if buf else b'') + line
    blocks.append(buf)
    return m,blocks

def exact(s,n):
    buf=b''
    while len(buf)<n:
        part=s.recv(n-len(buf))
        if not part:
            raise ConnectionError('Bridge closed connection. Check the bridge password or key and status.')
        buf+=part
    return buf

def negotiate(sock,secret):
    # Byte keys are for legacy firmware. Only an explicit blank string opts in to open mode.
    if isinstance(secret,bytes):
        return secret
    hello=exact(sock,16)
    if hello==b'FREECUT-OPEN-v01':
        if secret:raise ValueError('Bridge has no password. Clear the field or enable a password in web Settings.')
        return None
    if not hello.startswith(b'FCB2'):
        raise ValueError('Select a serial bridge mode in web Settings or use the original key file.')
    if not re.fullmatch(r'[ -~]{8,63}',secret):
        raise ValueError('Enter the bridge password set in web Settings (8–63 printable ASCII characters).')
    return hashlib.pbkdf2_hmac('sha256',secret.encode('ascii'),hello[4:],100000)

def frame(s,key,data):
    challenge=exact(s,16)
    msg=len(data).to_bytes(2,'big')+data
    s.sendall(msg+(b'OPEN'+bytes(28) if key is None else hmac.digest(key,challenge+msg,'sha256')))
    ack=exact(s,1)
    if ack==b'F':
        raise ValueError('Fault latched. Inspect and reset both devices.')
    if ack==b'E':
        raise ValueError('Loopback failed. Check GPIO2 to RX jumper.')
    if ack not in (b'K',b'L',b'P'):
        raise ValueError('Unknown reply.')
    return ack

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--host',default='cricut-web.local')
    access=ap.add_mutually_exclusive_group()
    access.add_argument('--password',action='store_true',help='Prompt for the serial bridge password')
    access.add_argument('--open',action='store_true',help='Use a bridge explicitly set to No password')
    g=ap.add_mutually_exclusive_group(required=True)
    g.add_argument('--check',action='store_true',help='Check connection without movement')
    g.add_argument('--loopback',action='store_true',help='Detached ESP with GPIO2 linked to RX')
    g.add_argument('--validate',type=Path)
    g.add_argument('--send',type=Path)
    a=ap.parse_args()
    path=a.send or a.validate
    if path:
        m,blocks=job(path.read_bytes())
        print(f"Speed {m['speed']}, pressure {m['pressure']}, {len(blocks)} blocks. Bounds (steps): {m.get('bounds')}")
        if a.validate:
            return
        if input('Confirm mat, origin, clearance and supervision. Type CUT: ')!='CUT':
            sys.exit('Cancelled.')
    if a.password:
        import getpass
        key=getpass.getpass('Serial bridge password: ')
        if not key:raise ValueError('Password required. Use --open for No password.')
    elif a.open:key=''
    else:
        key=Path(__file__).with_name('bridge.key').read_bytes()
        if len(key)!=32:raise ValueError('Invalid key.')
    with socket.create_connection((a.host,9100),timeout=6) as s:
        key=negotiate(s,key)
        s.settimeout(135)
        if a.loopback:
            if frame(s,key,b' ')!=b'L':
                raise ValueError('Loopback failed.')
            print('Serial loopback passed.')
            return
        if a.send:
            for i,b in enumerate(blocks,1):
                if frame(s,key,b)!=b'K':
                    raise ValueError('Block rejected.')
                print(f'\rSent {i}/{len(blocks)}',end='',flush=True)
        state=frame(s,key,b'')
        if state not in (b'K',b'P'):
            raise ValueError('Unexpected status.')
        print('\nTransfer finished. Watch the machine until motion stops.' if a.send else 'Bridge reachable. Cutter connection unverified.')
        if state==b'P':
            print('Cutter flow control paused.')
if __name__=='__main__':
    try:
        main()
    except (OSError,ValueError,KeyboardInterrupt) as e:
        sys.exit(f'Stopped. {e} If cutting, buffered motion may continue. Inspect before retrying.')
