import optics, json, controls, atexit
import base64, shlex, socketserver, time, http.server, secrets, subprocess, pathlib, os, threading, socket, ipaddress
root=pathlib.Path(__file__).resolve().parent
private=root.parent.parent/'work'
private.mkdir(exist_ok=True)
os.umask(0o077)
key=private/'remote.token'
if not key.exists(): key.write_text(secrets.token_urlsafe(24))
secret=key.read_text().strip()
target='192.168.1.212'
with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as s:
    s.connect((target,5555))
    ip=s.getsockname()[0]
network=ipaddress.ip_network(target+'/24',strict=False)
if ipaddress.ip_address(ip) not in network: raise SystemExit("Join the projector Wi-Fi")
host=ip+':8787'
adb=['/opt/homebrew/bin/adb','-s',target+':5555']
keys=dict(up=19,down=20,left=21,right=22,ok=23,back=4,home=3,menu=82,minus=25,plus=24,play=85)
commands={k:['input','keyevent',str(v)] for k,v in keys.items()}
commands.update(grid=['am','start','-a','android.intent.action.MAIN','-c','android.intent.category.HOME','-n','local.aster.tv/.Home','--ez','grid','true'],project=['am','start','-n','com.htc.htcsettings/com.htc.activity.ProjectionActivity'],status=['getprop','ro.product.model'])
commands.update(airplay=['am','start','-n','com.weenas.castbay/.MainActivity'],audio=['am','start','-a','android.intent.action.MAIN','-c','android.intent.category.HOME','-n','local.aster.tv/.Home','--ei','panel','4'],hdmi=['am','start','-n','com.softwinner.awlivetv/.MainActivity'],quick=['am','start','-a','android.intent.action.MAIN','-c','android.intent.category.HOME','-n','local.aster.tv/.Home','--ei','panel','3'])
for button in ['test']+[prefix+str(i) for prefix in ('fav','edit') for i in range(5)]:
    commands[button]=commands['grid'][:-3]+['--es','shortcut',button]
commands.update(enter=['input','keyevent','66'],erase=['input','keyevent','67'],space=['input','keyevent','62'])
commands["chart"]=commands["grid"][:-3]+["--ei","panel","7"]
commands["project"]=commands["grid"][:-3]+["--ei","panel","8"]
commands["standby"]=["input","keyevent","223"]
# Only if the owner enables recovery on this Mac. Never change the HOME role.
recovery=private/'aster-recovery.enabled'
vendor_allowed=False
vendor_seen=False
def recover_home():
    global vendor_allowed,vendor_seen
    last_attempt=0
    while True:
        time.sleep(7)
        if not recovery.exists() or optics.running:continue
        try:
            focus=optics.panel()
            if 'com.htc.htclauncherhighenglishd08/' not in focus:
                if 'local.aster.tv/local.aster.tv.Home' in focus:vendor_allowed=False
                vendor_seen=False
                continue
            if vendor_allowed or time.monotonic()-last_attempt<60:continue
            if not vendor_seen:
                vendor_seen=True
                continue
            home=optics.sh("cmd package resolve-activity --brief -a android.intent.action.MAIN -c android.intent.category.HOME")
            if home.splitlines()[-1]!='local.aster.tv/.Home':continue
            with lock:
                if not optics.running and not vendor_allowed and recovery.exists() and focus==optics.panel():
                    last_attempt=time.monotonic()
                    optics.sh("am start -a android.intent.action.MAIN -c android.intent.category.HOME -n local.aster.tv/.Home")
        except (OSError,subprocess.SubprocessError,IndexError):pass

lock=threading.Lock()
bridgekey=secrets.token_hex(32)
fast=controls.FastInput(adb)
picture=controls.Picture(optics.sh)
atexit.register(fast.close)
def idle_input():
    while True:
        time.sleep(5)
        with lock:
            if fast.proc and time.monotonic()-fast.last>90:fast.close()
threading.Thread(target=idle_input,daemon=True).start()
power=controls.ProjectorPower(adb)
class Relay(socketserver.StreamRequestHandler):
    def handle(self):
        self.connection.settimeout(3)
        tag,_,button=self.rfile.readline(720).strip().partition(b' ')
        if not secrets.compare_digest(tag,bridgekey.encode()):return
        global vendor_allowed
        name=button.decode('ascii','ignore')
        if name=='allowvendor':
            vendor_allowed=True
            self.wfile.write(b'1')
            return
        if name=='recovery':
            with lock:
                if recovery.exists():
                    recovery.unlink()
                    self.wfile.write(b'Recovery off')
                else:
                    recovery.touch()
                    self.wfile.write(b'Recovery on while the Mac is awake')
            return
        if name=="poweroff":
            # Never queue power-off behind calibration or a busy remote.
            if not lock.acquire(blocking=False):return
            try:
                if optics.running:return
                self.wfile.write(b'1' if power.request() else b'0')
            finally:lock.release()
            return
        if name.startswith("cal:"):
            try:result=optics.handle(name[4:],lock)
            except ValueError as e:result=dict(error=str(e)[:150])
            except Exception:result=dict(error="Check the projector connection and sensor.")
            self.wfile.write((json.dumps(result)+chr(10)).encode())
            return
        if optics.running and name!='status':return
        if name.startswith('picture:'):
            try:
                # Two ADB calls of up to 5s each must fit inside the 12s bridge deadline.
                if not lock.acquire(timeout=.5):raise ValueError()
                try:
                    if optics.running:raise ValueError()
                    result=picture.handle(name)
                finally:lock.release()
            except (ValueError,StopIteration,TypeError,OSError,subprocess.SubprocessError):
                result=dict(error="Picture service unavailable or settings changed. Recheck the projector.")
            self.wfile.write((json.dumps(result)+chr(10)).encode())
            return
        if name.startswith(('pad:','live:','fast:')):
            with lock:
                if optics.running:return
                cmd=name
                if name.startswith('live:'):
                    try:cmd='live:'+base64.b64decode(name[5:],validate=True).decode('ascii')
                    except ValueError:return
                if name=='fast:off':
                    fast.close();ok=True
                elif name.startswith('fast:'):
                    button=name[5:]
                    if button not in keys and button not in ('space','erase','enter'):return
                    ok=fast.send(button)
                    if not ok:
                        ok=subprocess.run(adb+['shell']+commands[button],capture_output=True,timeout=4).returncode==0
                else:ok=fast.send(cmd)
            self.wfile.write(b'1' if ok else b'0')
            return
        if name.startswith('text:'):
            try: value=base64.b64decode(name[5:],validate=True).decode('ascii')
            except (ValueError,UnicodeError):return
            if not 1<=len(value)<=120 or not value.isprintable():return
            # Quote data for Android's shell. Split literal percent signs to avoid input's %s conversion.
            parts=value.split('%')
            lines=[]
            for i,part in enumerate(parts):
                if i: lines.append("input text '%'")
                if part: lines.append("input text "+shlex.quote(part.replace(' ','%s')))
            if len(lines)>15:return
            with lock:
                res=subprocess.run(adb+['shell','-T'],input=(' && '.join(lines)+chr(10)).encode(),capture_output=True,timeout=4)
            self.wfile.write(b'1' if res.returncode==0 and not res.stderr else b'0')
            return
        if name not in commands:return
        if name=='status':
            self.wfile.write(b'1')
            return
        with lock:
            res=subprocess.run(adb+['shell']+commands[name],capture_output=True,timeout=4)
        self.wfile.write(b'1' if res.returncode==0 and b'Error:' not in res.stdout+res.stderr else b'0')
class Local(socketserver.ThreadingTCPServer):
    allow_reuse_address=True
    daemon_threads=True
def link():
    ready=False
    while True:
        try:
            if not ready or b'tcp:8790 tcp:8790' not in subprocess.check_output(adb+['reverse','--list'],timeout=5):
                ready=False
                if subprocess.check_output(adb+['shell','getprop','ro.product.model'],timeout=5).strip()==b'HY300':
                    subprocess.run(adb+['reverse','tcp:8790','tcp:8790'],check=True,timeout=5)
                    subprocess.run(adb+['shell'],input=('am broadcast -n local.aster.tv/.Bridge --es key '+bridgekey+chr(10)).encode(),timeout=6,check=True,capture_output=True)
                    ready=True
        except (OSError,subprocess.SubprocessError):ready=False
        time.sleep(25 if ready else 10)

class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def setup(self):
        super().setup()
        self.connection.settimeout(5)
    def allowed(self):
        return self.headers.get('Host')==host and ipaddress.ip_address(self.client_address[0]) in network
    def reply(self,code,body=b''):
        self.send_response(code)
        self.send_header('Content-Type','text/html; charset=utf-8')
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Frame-Options','DENY')
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('Content-Length',str(len(body)))
        self.end_headers()
        self.wfile.write(body)
    def do_GET(self):
        if not self.allowed() or self.path!='/':return self.reply(404)
        self.reply(200,(root/'remote.html').read_bytes())
    def do_POST(self):
        if (not self.allowed() or self.path!='/key' or self.headers.get('Origin')!='http://'+host or
            not secrets.compare_digest(self.headers.get('X-Remote','').encode(),secret.encode())):return self.reply(403)
        length=self.headers.get('Content-Length','')
        if length not in [str(i) for i in range(1,10)]:return self.reply(400)
        name=self.rfile.read(int(length)).decode('ascii','replace')
        if optics.running:return self.reply(409)
        if name=="standby" or name not in commands:return self.reply(400)
        try:
            with lock:
                result=subprocess.run(adb+['shell']+commands[name],capture_output=True,timeout=5)
            ok=result.returncode==0 and (name!='status' or b'HY300' in result.stdout)
            self.reply(204 if ok else 503)
        except subprocess.SubprocessError:self.reply(503)
server=http.server.ThreadingHTTPServer((ip,8787),Handler)
relay=Local(('127.0.0.1',8790),Relay)
threading.Thread(target=recover_home,daemon=True).start()
threading.Thread(target=relay.serve_forever,daemon=True).start()
threading.Thread(target=link,daemon=True).start()
url='http://'+host+'/#'+secret
(private/'url').write_text(url)
subprocess.run(['/usr/bin/swift',str(root/'qr.swift'),str(private/'url'),str(root.parent/'Phone.png')],check=True)
server.serve_forever()
