from test_extension import Esp, f, ROOT, tempfile, Path, io, os
from inkex.gui import Gtk,GLib
import json
steps=[]
errors=[]
def tick():
    try:
        windows=[w for w in Gtk.Window.list_toplevels() if w.get_visible()]
        win=next(w for w in windows if w.get_title()=='Freecut  •  Send to Cricut')
        box=win.get_child()
        status,buttons=box.get_children()[-2:]
        check,dry,cut=buttons.get_children()
        n=len(steps)
        if n==0:
            entry=next(w for line in box.get_children() if isinstance(line,Gtk.Box)
                       for w in line.get_children() if isinstance(w,Gtk.Entry) and not w.get_visibility())
            entry.set_text('correct-test')
        if n in (3,5):
            d=next((w for w in windows if isinstance(w,Gtk.MessageDialog)),None)
            if not d:return True
            assert d.get_default_widget().get_label()=='Cancel'
            d.response(Gtk.ResponseType.CANCEL if n==3 else Gtk.ResponseType.YES)
        elif not box.get_sensitive():return True
        else:
            print(status.get_text())
            assert ['Dry run','Left 1.000','connected.',None,'Cancelled',None,'Job transmitted'][n] in status.get_text()
            if n<6:
                assert not esp.data
                [dry,check,cut,None,cut][n].clicked()
            else:
                assert esp.data
                win.destroy()
                steps.append(n)
                return False
        steps.append(n)
        return True
    except Exception as exc:
        errors.append(exc)
        Gtk.main_quit()
        return False
with tempfile.TemporaryDirectory() as td, Esp(4,mode="password") as esp:
    os.environ['APPDATA']=td
    GLib.timeout_add(100,tick)
    f.Freecut().run(['--id=square','--host=127.0.0.1','--port='+str(esp.port),str(ROOT/'Test-square.svg')],output=io.BytesIO())
    if errors:raise errors[0]
    assert len(steps)==7
    assert json.loads((Path(td)/'Freecut/settings.json').read_text())['port']==esp.port
    assert 'correct-test' not in (Path(td)/'Freecut/settings.json').read_text()
    print('Panel passed')
