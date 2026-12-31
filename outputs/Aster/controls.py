"""Paired Aster controls. No device changes on startup."""
import select, json, re, subprocess, time, os

# Standard USB HID keyboard, relative mouse with wheel and consumer keys.
DESCRIPTOR=bytes.fromhex("""
05 01 09 06 a1 01 85 01 05 07 19 e0 29 e7 15 00 25 01
75 01 95 08 81 02 95 01 75 08 81 01 95 06 75 08 15 00 25 65 19 00 29 65 81 00 c0
05 01 09 02 a1 01 85 02 09 01 a1 00 05 09 19 01 29 03 15 00 25 01
95 03 75 01 81 02 95 01 75 05 81 01 05 01 09 30 09 31 09 38
15 81 25 7f 75 08 95 03 81 06 c0 c0
05 0c 09 01 a1 01 85 03 15 00 26 ff 03 19 00 2a ff 03 75 10 95 01 81 00 c0
""")
KEYS=dict(up=82,down=81,right=79,left=80,space=44,enter=40,erase=42)
MEDIA=dict(ok=65,back=548,home=547,menu=64,play=205,plus=233,minus=234)
def reports(cmd):
    if cmd in KEYS:return [[1,0,0,KEYS[cmd],0,0,0,0,0],[1]+[0]*8]
    if cmd in MEDIA:
        k=MEDIA[cmd];return [[3,k&255,k>>8],[3,0,0]]
    if cmd=='pad:click':return [[2,1,0,0,0],[2,0,0,0,0]]
    if re.fullmatch(r'pad:-?\d{1,3},-?\d{1,3},-?\d',cmd):
        vals=list(map(int,cmd[4:].split(',')))
        if all(abs(v)<=127 for v in vals):return [[2,0]+[v&255 for v in vals]]
    return []

class FastInput:
    def __init__(self,adb):
        self.adb=adb;self.proc=None;self.last=0;self.retry=0
    def close(self):
        p,self.proc=self.proc,None
        if p:
            try:p.stdin.close();p.wait(timeout=.35)
            except (OSError,subprocess.TimeoutExpired):
                p.kill();p.wait()
    def send(self,cmd):
        data=typing(cmd[5:]) if cmd.startswith('live:') else reports(cmd)
        if not data or time.monotonic()<self.retry:return False
        try:
            if not self.proc or self.proc.poll() is not None:
                self.close()
                self.proc=subprocess.Popen(self.adb+['shell','-T','hid','-'],stdin=subprocess.PIPE,
                    stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,bufsize=0)
                os.set_blocking(self.proc.stdin.fileno(),False)
                self.write([dict(id=1,command="register",name="Aster Remote",vid=6353,pid=20489,bus="bluetooth",descriptor=list(DESCRIPTOR))])
                time.sleep(.45)
                names=subprocess.check_output(self.adb+['shell','cat /proc/bus/input/devices'],timeout=1.5)
                if b'Aster Remote' not in names:raise OSError()
            self.write([dict(id=1,command="report",report=v) for v in data])
            self.last=time.monotonic()
            return True
        except (OSError,subprocess.SubprocessError):
            self.close();self.retry=time.monotonic()+20;return False
    def write(self,items):
        packet=''.join(json.dumps(item,separators=(',',':'))+'\n' for item in items).encode()
        pending=memoryview(packet)
        deadline=time.monotonic()+.6
        while pending:
            left=deadline-time.monotonic()
            if left<=0 or self.proc.poll() is not None:raise OSError()
            if not select.select([], [self.proc.stdin], [], left)[1]:raise TimeoutError()
            try:n=self.proc.stdin.write(pending)
            except BlockingIOError:continue
            if n is None:continue
            if n<=0:raise BrokenPipeError()
            pending=pending[n:]

def zoom(raw):
    m=re.fullmatch(r'(?:overscan\s+)?(\d{2,3})(?:,\s*\1){3}',raw.strip())
    return int(m[1]) if m and 80<=int(m[1])<=100 else None

class Picture:
    def __init__(self,sh):
        self.sh=sh
    def handle(self,cmd):
        if cmd=='picture:zoom':
            return dict(zoom=zoom(self.sh('getprop persist.vendor.overscan.main')))
        if cmd!='picture:read' and not re.fullmatch(r'picture:set:[1-6]:\d{1,3}:\d{1,3}',cmd):
            raise ValueError()
        args=''
        if cmd!='picture:read':
            ch,old,val=map(int,cmd.split(':')[2:])
            if not 0<=old<=100 or not (20 if ch==6 else 0)<=val<=100:raise ValueError()
            args=f' {ch} {old} {val}'
        paths=self.sh('pm path local.aster.tv; pm path com.htc.htcsettings').splitlines()
        app=next((p[8:] for p in paths if re.fullmatch(r'package:/data/app/[A-Za-z0-9_~=/.-]+/base\.apk',p) and 'local.aster.tv-' in p),None)
        if not app:
            app=next((p[8:] for p in paths if p in (
                'package:/product/app/AsterHome/AsterHome.apk',
                'package:/system/product/app/AsterHome/AsterHome.apk')),None)
        vendor=next((p[8:] for p in paths if re.fullmatch(r'package:/(?:system/)?product/app/HotackSettingsT08_QZ[\w.-]*/[\w.-]+\.apk',p)),None)
        if not app or not vendor:raise ValueError()
        result=self.sh(f'CLASSPATH={app}:{vendor} app_process /system/bin local.aster.tv.Picture'+args)
        line=next(x for x in result.splitlines() if x.startswith('ASTER_PQ '))
        values=json.loads(line[9:])
        if len(values)!=6 or any(type(v)!=int or not 0<=v<=100 for v in values):raise ValueError()
        return dict(values=values)

def typing(text):
    pairs={}
    for n,c in enumerate('abcdefghijklmnopqrstuvwxyz'):
        pairs[c]=(4+n,0);pairs[c.upper()]=(4+n,2)
    for k,plain,shift in [(30,'1234567890','!@#$%^&*()'),(45,'-=[]\\','_+{}|'),(51,";'\x60,./",':"~<>?')]:
        for i,(a,b) in enumerate(zip(plain,shift)):
            pairs[a]=(k+i,0);pairs[b]=(k+i,2)
    pairs[' ']=(44,0)
    if not 1<=len(text)<=16 or any(c not in pairs for c in text):return []
    out=[]
    for c in text:
        key,shift=pairs[c]
        out.extend([[1,shift,0,key,0,0,0,0,0],[1]+[0]*8])
    return out


class ProjectorPower:
    """One confirmed Android shutdown request. Never toggle or auto-retry."""
    def __init__(self,adb):
        self.adb=adb
        self.until=0

    def request(self):
        if time.monotonic()<self.until:return False
        try:
            model=subprocess.check_output(self.adb+['shell','getprop','ro.product.model'],timeout=2)
            if model.strip()!=b'HY300':return False
            self.until=time.monotonic()+15
            # svc waits for system shutdown. Allow the relay to report
            # dispatch before the projector drops its Wi-Fi connection.
            task=subprocess.Popen(self.adb+['shell','svc','power','shutdown'],
                                  stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            try:
                return task.wait(timeout=.35)==0
            except subprocess.TimeoutExpired:
                import threading
                threading.Thread(target=task.wait,daemon=True).start()
                return True
        except (OSError,subprocess.SubprocessError):
            return False
