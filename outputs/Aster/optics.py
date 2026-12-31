"""Bounded keystone changes for this HY300, using vendor UI and read-back."""
import projection
import json, math, os, pathlib, re, subprocess, threading, time
HERE = pathlib.Path(__file__).resolve().parent
DATA = HERE.parent.parent/'work'/'optical-profiles.json'
BASE = [59,130,63,130,0,96,0,77]
ADB = ['/opt/homebrew/bin/adb','-s','192.168.1.212:5555']
guard=threading.RLock()
message='Ready'
running=False
last=None
motion_until=0
def sh(cmd):
    return subprocess.check_output(ADB+['shell',cmd],timeout=5).decode().strip()
def read(display=False):
    global last,motion_until
    raw=sh((projection.PROBE if display else 'getprop | grep persist.display.keystone_')+'; cat /sys/class/input/input*/stk83xx/value')
    k=dict(re.findall(r'keystone_(..[xy])\]: \[(\d+)\]',raw))
    values=[int(k[p+d]) for p in projection.ORDER for d in 'xy']
    x,y,z=map(int,raw.splitlines()[-1].split(','))
    if not 750<math.hypot(x,y,z)<1350:
        time.sleep(.18)
        x,y,z=map(int,sh('cat /sys/class/input/input*/stk83xx/value').split(','))
        if not 750<math.hypot(x,y,z)<1350: raise ValueError('Accelerometer is unsettled')
    angles=[round(math.degrees(math.atan2(-x,math.hypot(y,z))),1),round(math.degrees(math.atan2(-y,-z)),1)]
    if last and distance(last,angles)>0.65:motion_until=time.monotonic()+3
    last=angles
    if display:return values,angles,projection.context(raw)
    return values,angles
def distance(a,b):
    return math.hypot(*(x-y for x,y in zip(a,b)))
def load():
    if DATA.exists():return json.loads(DATA.read_text())
    return {'original':dict(name='Mac calibration',values=BASE,tilt=None)}
def store(db):
    tmp=DATA.with_suffix('.tmp')
    tmp.write_text(json.dumps(db,ensure_ascii=False))
    os.replace(tmp,DATA)
def bound(v):
    # T08 manual editor caps opposing offsets at 500 thousandths.
    # Retain at least 55% of each edge and cap each single inset at 30%.
    return (len(v)==8 and all(type(i)==int and 0<=i<=300 for i in v)
            and all(v[a]+v[b]<=450 for a,b in [(0,2),(4,6),(1,7),(3,5)]))

def compose(base,frame):
    """Compose the native panel homography with Aster's 1280x720 frame."""
    if not bound(base) or len(frame)!=8 or any(type(n)!=int or not 0<=n<=(720 if i%2 else 1280) for i,n in enumerate(frame)):
        raise ValueError('Invalid seat frame')
    a,b,c,d,e,f,g,h=base
    c,e,f,h=1000-c,1000-e,1000-f,1000-h
    dx,dy=c-e,d-f
    ex,ey=g-e,h-f
    det=dx*ey-dy*ex
    if abs(det)<1:raise ValueError('Invalid base corners')
    j=((a-c+e-g)*ey-(b-d+f-h)*ex)/det
    k=((b-d+f-h)*dx-(a-c+e-g)*dy)/det
    out=[]
    for i in range(4):
        x,y=frame[2*i]/1280,frame[2*i+1]/720
        z=1+j*x+k*y
        if z<.01:raise ValueError('Invalid seat perspective')
        u=round((a+x*(c-a+c*j)+y*(g-a+g*k))/z)
        v=round((b+x*(d-b+d*j)+y*(h-b+h*k))/z)
        out.extend((1000-u if i in (1,2) else u,1000-v if i>=2 else v))
    if not bound(out):raise ValueError('Outside projector travel. Reduce the offset.')
    return out
def handle(key,lock):
    global message,running
    key,_,detail=key.partition(';')
    visual=key.startswith('visual:')
    if visual:key='apply:'+key[7:]
    if not re.fullmatch('[0-9]{144}|',detail):raise ValueError('Invalid detail map')
    with guard:
        db=load()
        if running:return dict(busy=True,message=message)
        v,t,ctx=read(True)
        stamp=projection.signature(ctx)
        moving=motion_until>time.monotonic()
        if 'baseline' not in db:
            db['baseline']=dict(name='Before phone calibration',values=v,tilt=t,display=ctx)
            store(db)
        if key=='read':
            return dict(busy=False,message=message,values=v,tilt=t,moving=moving,profiles=db,display=ctx,stamp=stamp)
        if key.startswith('save:'):
            encoded,_,seat=key[5:].partition(':')
            name=bytes.fromhex(encoded).decode().strip()
            seat=bytes.fromhex(seat).decode().strip()
            if seat and (len(seat)>24 or not seat.isprintable()):raise ValueError('Use a shorter seat label')
            if not name.isprintable() or not 1<=len(name)<=30:raise ValueError('Use 1–30 printable characters')
            if len(db)>=24:raise ValueError('Remove a saved profile first')
            if moving:raise ValueError('Wait for the sensor to settle')
            db[os.urandom(6).hex()]=dict(name=name,seat=seat,values=v,tilt=t,detail=detail,display=ctx)
            store(db);message='Profile saved'
        elif key.startswith('del:') and re.fullmatch('[a-f0-9]{12}',key[4:]):
            db.pop(key[4:],None);store(db);message='Profile removed'
        elif key.startswith(('apply:','restore:','system:')):
            updated=None
            if ctx['auto'] is True:raise ValueError('Switch auto keystone off before applying corners.')
            if moving:raise ValueError('Projector moved. Hold it still and check the scan.')
            if key.startswith('system:'):
                _,snap,coords,model,tag=key.split(':')
                before=db.get('beforeapps')
                if not before or tag!=stamp or snap!=','.join(map(str,v)) or projection.conflict(before,ctx):
                    raise ValueError('Display changed. Check your saved position.')
                if distance(t,before['tilt'])>.8 or v not in [before['values'],db.get('allapps',{}).get('values')]:
                    raise ValueError('Restore the original seat position first.')
                if not re.fullmatch('[0-9.,-]{1,340}',model) or len(model.split(','))!=23:
                    raise ValueError('Invalid seat measurements')
                target=compose(before['values'],list(map(int,coords.split(','))))
                updated=dict(name='All apps · Side seat',model=model,values=target,display=ctx,tilt=t)
            elif key.startswith('apply:'):
                _,snap,proposal,tilt,*tags=key.split(':')
                if tags and tags!=[stamp]:raise ValueError('Display settings changed. Scan again.')
                if not re.fullmatch(r'-?[0-9]{1,3}(?:[.][0-9]+)?,-?[0-9]{1,3}(?:[.][0-9]+)?',tilt):
                    raise ValueError('Invalid tilt reading')
                if list(map(int,snap.split(',')))!=v or distance(t,list(map(float,tilt.split(','))))>0.8:
                    raise ValueError('Settings or tilt changed. Scan again.')
                target=list(map(int,proposal.split(',')))
                if len(target)!=8 or max(abs(a-b) for a,b in zip(target,v))>28:raise ValueError('Step exceeds scan limits')
            else:
                profile=db[key[8:]]
                mismatch=projection.conflict(profile,ctx)
                if mismatch:raise ValueError('Check '+', '.join(mismatch)+' before restoring this position.')
                target=profile['values']
            if not bound(target) or not bound(v):raise ValueError('Offsets outside supported range')
            tuning=detail if updated or key.startswith('apply:') else db[key[8:]].get('detail','')
            if not re.fullmatch('[0-9]{144}|',tuning):raise ValueError('Invalid profile')
            if target==v and tuning==detail:return dict(message='Already aligned to these values',busy=False)
            db['undo']=dict(name="Undo last adjustment",values=v,tilt=t,detail=detail,display=ctx)
            if v==db.get('allapps',{}).get('values'):
                db['undo']['model']=db['allapps'].get('model')
            if key=='restore:undo' and profile.get('model'):
                updated=dict(profile,name='All apps · Side seat')
            store(db)
            running=True;message='Opening manual correction…'
            threading.Thread(target=worker,args=(v,target,lock,tuning,visual,ctx,t,updated),daemon=True).start()
        else:raise ValueError('Invalid operation')
        return dict(message=message,busy=running)
def worker(old,target,lock,tuning,visual,ctx,tilt,updated=None):
    global running,message
    try:
        with lock:
            now,angles,current=read(True)
            if now!=old or ctx!=current or distance(tilt,angles)>.8 or time.monotonic()<motion_until:
                raise RuntimeError('Display or tilt changed. Rescan.')
            if old!=target:apply(old,target,ctx)
            db=load()
            if updated:
                db['allapps']=updated
                store(db)
            hardware=target==db.get('allapps',{}).get('values')
            page='--ez grid true' if visual or hardware else '--ei panel 7'
            page+=' --ez hardwareSeat '+('true' if hardware else 'false')
            sh('am start -a android.intent.action.MAIN -c android.intent.category.HOME -n local.aster.tv/.Home '+page+' --es tune '+(tuning or 'off'))
            message='All apps adjusted. Check the grid, then open an app.' if hardware else 'Offsets verified. Check the grid from your seat.' if visual else 'Offsets verified. Take another photo to check the result.'
    except Exception as e:
        message='Stopped. '+(str(e) if isinstance(e,RuntimeError) else 'Check connection and manual mode. Undo is available.')
    finally:running=False

def panel():
    raw=sh('dumpsys window | grep mCurrentFocus')
    return raw.split('com.htc.htcsettings/com.htc.activity.')[-1].split('}')[0]
def require(name):
    if panel()!=name:raise RuntimeError('Open Projection → Keystone Correction → Manual Down Keystonecorrection and retry.')
def key(*keys):
    sh('input keyevent '+' '.join(map(str,keys)))
def frame():
    data=subprocess.check_output(ADB+['exec-out','screencap'],timeout=8)
    if len(data)!=3686416 or data[8]!=1:raise RuntimeError('Unsupported display.')
    def pixel(x,y):
        k=16+(y*1280+x)*4
        return data[k:k+3]
    return pixel
def manual():
    if panel()=='CorrectionActivity':return
    sh('am start -n com.htc.htcsettings/com.htc.activity.ProjectionActivity')
    time.sleep(1.3);require('ProjectionActivity')
    key(22,22,23);time.sleep(1.2);require('CorrectionIndexActivity')
    pixel=frame()
    if min(pixel(1154,284))<155 or pixel(1103,284)[2]<155:
        raise RuntimeError('Check Auto is off and open Manual Down Keystonecorrection.')
    key(20,23);time.sleep(1.3);require('CorrectionActivity')
def active():
    require('CorrectionActivity')
    pixel=frame()
    hits=[i for i,(x,y) in enumerate([(96,96),(1184,96),(1184,624),(96,624)]) if pixel(x,y)[0]<150 and pixel(x,y)[2]>100]
    if len(hits)!=1:raise RuntimeError('Cannot confirm highlighted corner.')
    return hits[0]
def apply(old,target,ctx):
    global message
    if not bound(old) or not bound(target):raise RuntimeError('Invalid offsets')
    if read()[0]!=old:raise RuntimeError('Settings changed. Rescan.')
    manual()
    curr,base,current=read(True)
    if current!=ctx:raise RuntimeError("Display settings changed. Check manual mode.")
    if curr!=old:raise RuntimeError('Correction changed on entering manual mode. Rescan.')
    start=active()
    for j in range(4):
        i=(start+j)%4
        if curr==target:break
        message='Adjusting '+['top left','top right','bottom right','bottom left'][i]+'…'
        if j and active()!=i:raise RuntimeError('Corner changed. Check the projector.')
        for axis,positive in enumerate([(22,20),(21,20),(21,19),(22,19)][i]):
            idx=2*i+axis
            while curr[idx]!=target[idx]:
                step=max(-12,min(12,target[idx]-curr[idx]))
                require('CorrectionActivity')
                direction=positive if step>0 else (39 if axis else 43)-positive
                key(*[direction]*abs(step))
                time.sleep(.3)
                curr[idx]+=step
                actual,t=read()
                if distance(t,base)>.9:
                    # Stop sending keys. Only resume after consecutive stable readings.
                    for _ in range(3):
                        time.sleep(.4)
                        actual,t=read()
                        if actual!=curr or distance(t,base)>.65:
                            raise RuntimeError('Movement detected. Check offsets or use Undo.')
                if actual!=curr:raise RuntimeError('Firmware limited a move. Check values or use Undo.')
        if j<3 and curr!=target:
            require('CorrectionActivity')
            key(23);time.sleep(.4)
    require('CorrectionActivity')
    key(4);time.sleep(.85)
    if read()[0]!=target:raise RuntimeError('The projector did not retain the correction')
