"""Inkscape 1.4+ to Freecut Web ESP-01S over its authenticated TCP protocol."""
import hashlib
import hmac
import math
import os
from pathlib import Path
import re
import socket
import sys
import inkex

DPI = 400
WIDTH = 12 * DPI
LIMIT = 250000
DRAWABLE = {'path', 'line', 'rect', 'ellipse', 'circle', 'polyline', 'polygon'}
IGNORE = {'defs', 'metadata', 'style', 'title', 'desc', 'namedview', 'script',
          'marker', 'symbol', 'pattern', 'linearGradient', 'radialGradient', 'clipPath', 'mask'}

def require(ok, message):
    if not ok:
        raise ValueError(message)

def page_mapping(root):
    pages = root.xpath('//inkscape:page')
    require(len(pages) <= 1, 'Use a single page for this job.')
    require(not any('%' in root.get(k,'') for k in ('width','height')),
            'Set a physical page size in Document Properties.')
    w, h = root.viewport_width, root.viewport_height
    require(w > 0 and h > 0, 'The page needs a width and height.')
    x, y, vw, vh = root.get_viewbox() if root.get('viewBox') else (0,0,w,h)
    require(vw > 0 and vh > 0, 'Invalid SVG viewBox.')
    sx, sy = w/vw, h/vh
    ax = ay = 0
    ar = root.get('preserveAspectRatio','xMidYMid meet').replace('defer','').strip()
    if ar != 'none':
        scale = max(sx,sy) if 'slice' in ar else min(sx,sy)
        ax = (w - vw*scale) * (0 if 'xMin' in ar else 1 if 'xMax' in ar else .5)
        ay = (h - vh*scale) * (0 if 'YMin' in ar else 1 if 'YMax' in ar else .5)
        sx = sy = scale
    return lambda p: (((p[0]-x)*sx+ax)*DPI/96, ((p[1]-y)*sy+ay)*DPI/96)

def sample(segment, project, start, end, a=0., b=1., depth=0):
    # Check three points so inflections and reversing curves do not collapse.
    mid = (a+b)/2
    pts = [project(segment.point(t)) for t in ((a+mid)/2, mid, (mid+b)/2)]
    if all(math.dist(p, tuple(u+(v-u)*i/4 for u,v in zip(start,end))) <= 1.0
           for i,p in enumerate(pts,1)):
        yield end
        return
    require(depth < 17, 'Curve could not be resolved. Simplify the path.')
    yield from sample(segment, project, start, pts[1], a, mid, depth+1)
    yield from sample(segment, project, pts[1], end, mid, b, depth+1)

def outlines(root, scope, mat, mirror):
    mapping = page_mapping(root)
    selected = set(root.selection.values()) if scope=='selected' else set()
    require(scope=='all' or selected, 'Select artwork first or choose All visible artwork.')
    paths = []
    points = 0
    for node in root.iter():
        if not isinstance(node.tag,str) or node is root:
            continue
        ancestors = list(node.iterancestors())
        if scope=='selected' and node not in selected and not any(n in selected for n in ancestors):
            continue
        tag = node.tag.split('}')[-1]
        if tag in IGNORE or any(n.tag.split('}')[-1] in IGNORE for n in ancestors):
            continue
        if tag in ('g','a'):
            continue
        if not node.tag.startswith('{http://www.w3.org/2000/svg}'):
            continue
        if hasattr(node,'is_visible') and not node.is_visible():
            continue
        require(tag in DRAWABLE, 'Unsupported <'+tag+'>. Convert text to paths, unlink clones, or trace bitmaps first.')
        for n in [node]+ancestors:
            require(n is root or n.tag.split('}')[-1] in DRAWABLE|{'g','a'}, 'Nested SVG or switch detected. Flatten it first.')
            style=n.cascaded_style()
            for prop in ('clip-path','mask','filter','transform'):
                require(style.get(prop,'none') in ('none',None), 'Remove '+prop+' styling before cutting.')
        style=node.specified_style()
        if style.get('fill','black')=='none' and style.get('stroke','none')=='none':
            continue
        require(not any('%' in node.get(k,'') for k in ('x','y','cx','cy','width','height','x1','x2','y1','y2','r','rx','ry')),
                'Use absolute shape dimensions.')
        tr=node.composed_transform()
        def project(p):
            q=mapping(tr.apply_to_point(p))
            require(all(map(math.isfinite,q)), 'Non-finite drawing coordinate.')
            return q
        line=[]
        for seg in node.path.to_non_shorthand().proxy_iterator():
            end=project(seg.end_point)
            if seg.letter=='M':
                if len(line)>1: paths.append(line)
                line=[]
            curve = seg.letter in ('A','C','S','Q','T')
            if seg.letter=='A' and (seg.args[0]==0 or seg.args[1]==0 or seg.previous_end_point==seg.end_point):
                curve=False
            coords = sample(seg,project,project(seg.previous_end_point),end) if curve else (end,)
            for v in coords:
                p=tuple(round(q) for q in v)
                require(0<=p[0]<=WIDTH and 0<=p[1]<=mat*DPI,
                        f'Outside the 12 × {mat} in mat at {p[0]/DPI:.3f} in from left, {p[1]/DPI:.3f} in from top. Move or resize artwork.')
                if not line or line[-1]!=p:
                    line.append(p)
                    points+=1
                    require(points<=LIMIT,'Too many points. Simplify or split the job.')
        if len(line)>1:paths.append(line)
    require(paths,'No visible paths to plot. Select visible vector objects.')
    left=min(x for line in paths for x,y in line)
    right=max(x for line in paths for x,y in line)
    if mirror:
        paths=[[(left+right-x,y) for x,y in line] for line in paths]
    return paths

def commands(paths, speed, pressure, copies):
    require(1<=speed<=9 and 1<=pressure<=10 and 1<=copies<=10,'Check speed, pressure, and pass count.')
    yield 'IN;'
    yield f'VS{speed};'
    yield f'FS{pressure};'
    for _ in range(copies):
        for line in paths:
            for i,(across,down) in enumerate(line):
                yield ('PD' if i else 'PU') + f'{down},{WIDTH-across};'
    yield 'PU0,0;'

def blocks(lines):
    block = b''
    for cmd in lines:
        raw=cmd.encode('ascii')
        if len(block)+len(raw)+1>512:
            yield block
            block=b''
        block+=(b'\n' if block else b'')+raw
    if block:yield block

def exact(sock,n):
    data=b''
    while len(data)<n:
        chunk=sock.recv(n-len(data))
        if not chunk:
            if data==b'B':raise ValueError('Bridge busy. Finish the browser job first.')
            raise ValueError('Bridge closed connection. Check the address and serial bridge password or legacy key.')
        data+=chunk
    return data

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

def frame(sock,key,block):
    challenge=exact(sock,16)
    msg=len(block).to_bytes(2,'big')+block
    sock.sendall(msg+(b'OPEN'+bytes(28) if key is None else hmac.digest(key,challenge+msg,'sha256')))
    reply=exact(sock,1)
    require(reply!=b'F','ESP reported a fault. Inspect and reset the cutter and bridge.')
    require(reply in (b'K',b'P') and (not block or reply==b'K'),'Unexpected bridge reply.')
    return reply

def transfer(host,port,key,data=()):
    started=False
    try:
        with socket.create_connection((host,port),timeout=6) as sock:
            sock.settimeout(8)
            key=negotiate(sock,key)
            for block in data:
                started=True
                sock.settimeout(135)
                frame(sock,key,block)
            return frame(sock,key,b'')
    except (OSError, ValueError) as err:
        detail=' Transmission may be partial. Wait for motion to stop and inspect before retrying.' if started else ' No movement requested.'
        raise ValueError(str(err)+detail) from err

def key_from(path):
    filename=Path(os.path.expandvars(path.strip().strip('"'))).expanduser()
    require(filename.is_file(),'Cannot find bridge.key. Enter the full file path from the last flash.py installation.')
    require(filename.stat().st_size==32,'bridge.key must contain exactly 32 binary bytes. Do not enter the web password.')
    return filename.read_bytes()

def summary(paths,opt):
    xs=[x for line in paths for x,y in line]
    ys=[y for line in paths for x,y in line]
    return (f'{len(paths)} outline{"s" if len(paths)!=1 else ""} on a 12 × {opt.mat} in mat, {opt.copies} pass{"es" if opt.copies!=1 else ""}\n'
            f'Left {min(xs)/DPI:.3f} in    Top {min(ys)/DPI:.3f} in\n'
            f'Width {(max(xs)-min(xs))/DPI:.3f} in    Height {(max(ys)-min(ys))/DPI:.3f} in\n'
            f'Speed {opt.speed}    Pressure {opt.pressure}    Mirrored {"yes" if opt.mirror else "no"}')

def confirm(message):
    if sys.platform=='win32':
        import ctypes
        return ctypes.windll.user32.MessageBoxW(None,message,'Freecut • Confirm cut',0x124|0x10000)==6
    try:
        import tkinter as tk
        from tkinter import messagebox
        window=tk.Tk()
        window.withdraw()
        try:return messagebox.askyesno('Freecut • Confirm cut',message,default='no',parent=window)
        finally:window.destroy()
    except Exception as exc:
        raise ValueError('No confirmation window available. No commands sent.') from exc

class Freecut(inkex.EffectExtension):
    def add_arguments(self,p):
        p.add_argument('--action',choices=['gui','dry','check','cut'],default='gui')
        p.add_argument('--scope',choices=['selected','all'],default='selected')
        p.add_argument('--mat',type=int,choices=[12,24],default=12)
        p.add_argument('--speed',type=int,default=3)
        p.add_argument('--pressure',type=int,default=3)
        p.add_argument('--copies',type=int,default=1)
        p.add_argument('--mirror',type=inkex.Boolean,default=False)
        p.add_argument('--host',default='cricut-web.local')
        p.add_argument('--port',type=int,default=9100)
        p.add_argument('--keyfile',default='')

    def has_changed(self,ret):
        return False

    def effect(self):
        try:
            if self.options.action=='gui': panel(self)
            else: self.execute()
        except Exception as exc:
            raise inkex.AbortExtension('Freecut — '+str(exc)) from exc

    def execute(self,report=None,ask=None):
        report=report or inkex.errormsg
        o=self.options
        if o.action!='check':
            paths=outlines(self.svg,o.scope,o.mat,o.mirror)
            description=summary(paths,o)
            data=tuple(blocks(commands(paths,o.speed,o.pressure,o.copies)))
            if o.action=='dry':
                report('Freecut dry run • Nothing sent\n'+description+f'\nBlocks to send: {len(data)}')
                return
        host=o.host.strip()
        require(re.fullmatch(r'[a-zA-Z0-9.-]+',host) and 1<=o.port<=65535,'Enter the IP address or hostname without http:// and a valid port.')
        key=key_from(o.keyfile) if o.keyfile else getattr(o,'bridge_password','')
        ready=transfer(host,o.port,key)
        require(ready==b'K','Bridge authenticated but paused (XOFF). Wait for the cutter.')
        if o.action=='check':
            report(f'Freecut • {host}:{o.port} connected. No motion requested. This checks the ESP only.')
            return
        if not (ask or confirm)(description+f'\n\nStart cutting on {host}:{o.port}?\nCheck mat, origin, blade and clearance. Stay with the cutter.'):
            return
        result=transfer(host,o.port,key,data)
        report('Freecut • Job transmitted. Wait for motion to finish.'+(' Cutter requested a pause.' if result==b'P' else ''))

def panel(ext):
    from inkex.gui import Gtk, GLib
    import json, threading
    o=ext.options
    prefs=Path(os.environ.get('APPDATA',str(Path.home()/'.config')))/'Freecut'/'settings.json'
    legacy_requested=bool(o.keyfile)
    try:
        settings=json.loads(prefs.read_text(encoding='utf8'))
        if isinstance(settings,dict):
            for k in ('host','port','keyfile','mat','speed','pressure'):
                if type(settings.get(k)) is type(getattr(o,k)):
                    setattr(o,k,settings[k])
    except (OSError,ValueError): pass
    win=Gtk.Window(title='Freecut  •  Send to Cricut')
    win.set_position(Gtk.WindowPosition.CENTER)
    win.set_default_size(510,-1)
    win.set_border_width(18)
    box=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=12)
    win.add(box)
    def row(title,*widgets):
        line=Gtk.Box(spacing=10)
        label=Gtk.Label(label=title,xalign=0)
        label.set_width_chars(13)
        line.pack_start(label,False,False,0)
        for w in widgets:line.pack_start(w,True,True,0)
        box.pack_start(line,False,False,0)
    def combo(items,i):
        w=Gtk.ComboBoxText()
        for item in items:w.append_text(item)
        w.set_active(i)
        return w
    def spin(value,limit):
        w=Gtk.SpinButton.new_with_range(1,limit,1)
        w.set_value(value)
        w.set_numeric(True)
        return w
    scope=combo(['Selected objects only','All visible artwork'],0)
    mat=combo(['12 × 12 inches','12 × 24 inches'],int(o.mat==24))
    speed,pressure,copies=spin(o.speed,9),spin(o.pressure,10),spin(1,10)
    mirror=Gtk.CheckButton(label='Mirror horizontally')
    row('Artwork',scope)
    row('Mat size',mat)
    row('Speed',speed,Gtk.Label(label='Pressure'),pressure)
    row('Passes',copies,mirror)
    box.add(Gtk.Separator())
    host,key=Gtk.Entry(text=o.host),Gtk.Entry(text=o.keyfile)
    port=spin(o.port,65535)
    row('Bridge',host,Gtk.Label(label='Port'),port)
    password=Gtk.Entry(visibility=False)
    password.set_placeholder_text('Leave blank for No password')
    row('Bridge password',password)
    legacy=Gtk.CheckButton(label='Use original bridge.key file')
    key.set_no_show_all(True)
    key.set_placeholder_text('Full path to bridge.key')
    def toggle_legacy(widget):
        key.set_visible(widget.get_active())
        password.set_sensitive(not widget.get_active())
    legacy.connect('toggled',toggle_legacy)
    box.add(legacy)
    box.add(key)
    legacy.set_active(legacy_requested)
    status=Gtk.Label(label='Dry run checks size and placement without moving the cutter.',xalign=0,yalign=0)
    status.set_line_wrap(True)
    status.set_max_width_chars(59)
    status.set_size_request(-1,128)
    status.set_selectable(True)
    box.pack_start(status,True,True,2)
    buttons=Gtk.Box(spacing=8)
    box.add(buttons)
    busy=False
    def ask(message):
        dialog=Gtk.MessageDialog(transient_for=win,modal=True,message_type=Gtk.MessageType.QUESTION,
                                 text='Start cutting this job?')
        dialog.format_secondary_text(message)
        dialog.add_button('Cancel',Gtk.ResponseType.CANCEL)
        dialog.add_button('Start cutting',Gtk.ResponseType.YES)
        dialog.set_default_response(Gtk.ResponseType.CANCEL)
        try:return dialog.run()==Gtk.ResponseType.YES
        finally:dialog.destroy()
    def finish(message):
        nonlocal busy
        busy=False
        box.set_sensitive(True)
        status.set_text(message)
        return False
    def request(message):
        event=threading.Event()
        answer=[]
        def show():
            try:answer.append(ask(message))
            finally:event.set()
            return False
        GLib.idle_add(show)
        event.wait()
        return bool(answer and answer[0])
    def work():
        results=[]
        try:ext.execute(results.append,request)
        except Exception as exc:results.append(str(exc))
        GLib.idle_add(finish,results[-1] if results else 'Cancelled. No motion requested.')
    def clicked(button,action):
        nonlocal busy
        if busy:return
        busy=True
        o.action=action
        o.host=host.get_text().strip()
        o.keyfile=key.get_text().strip() if legacy.get_active() else ''
        if action!='dry' and legacy.get_active() and not o.keyfile:
            finish('Enter the full path to bridge.key or turn off legacy mode.')
            return
        o.bridge_password=password.get_text() if not legacy.get_active() else ''
        for w in (speed,pressure,copies,port):w.update()
        o.speed,o.pressure,o.copies,o.port=[w.get_value_as_int() for w in (speed,pressure,copies,port)]
        o.scope=['selected','all'][scope.get_active()]
        o.mat=[12,24][mat.get_active()]
        o.mirror=mirror.get_active()
        try:
            prefs.parent.mkdir(parents=True,exist_ok=True)
            values={k:getattr(o,k) for k in ('host','port','mat','speed','pressure')}
            values['keyfile']=key.get_text().strip()
            prefs.write_text(json.dumps(values),encoding='utf8')
        except OSError:pass
        status.set_text({'check':'Checking bridge access…','dry':'Checking artwork…','cut':'Preparing job. Stay with the cutter until motion stops.'}[action])
        box.set_sensitive(False)
        threading.Thread(target=work,daemon=True).start()
    for title,action in [('Check connection','check'),('Dry run','dry'),('Send cut job…','cut')]:
        b=Gtk.Button(label=title)
        b.connect('clicked',clicked,action)
        buttons.pack_start(b,True,True,0)
    b.get_style_context().add_class('suggested-action')
    win.connect('delete-event',lambda *_:busy)
    win.connect('destroy',lambda *_:Gtk.main_quit())
    win.show_all()
    win.present()
    Gtk.main()

if __name__=='__main__':
    Freecut().run()
