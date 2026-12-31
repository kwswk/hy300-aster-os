"""Read-only display context. Unreported settings are unknown, never inferred from the model."""
import argparse, json, re, subprocess
from controls import zoom

ORDER = ('lt','rt','rb','lb')
FIELDS = {'zoom':'factory zoom','aspect':'aspect ratio','panel':'projection mode',
          'auto':'auto keystone','build':'firmware'}
# These Settings.System entries are optional vendor hints. Some builds expose
# neither. Never treat absence as evidence that a feature is switched off.
PROBE = """getprop | grep -E '^\\[(persist\\.display\\.keystone_[a-z]{3}|persist\\.vendor\\.overscan\\.main|persist\\.sys\\.panelvalue|ro\\.build\\.display\\.id)\\]'
echo "aspect=$(settings get system zoom_scale 2>/dev/null)"
echo "auto=$(settings get system auto_keystone_on 2>/dev/null)" """

def props(raw):
    return dict(re.findall(r'^\[([^\]]+)\]: \[([^\]]*)\]$',raw,re.M))

def context(raw):
    p=props(raw)
    hints=dict(re.findall(r'^(aspect|auto)=([0-9])$',raw,re.M))
    panel=p.get('persist.sys.panelvalue')
    return dict(zoom=zoom(p.get('persist.vendor.overscan.main','')),
                aspect={'0':'16:9','1':'16:10','2':'4:3'}.get(hints.get('aspect')),
                panel=int(panel) if panel in ('0','1','2','3') else None,
                auto={'0':False,'1':True}.get(hints.get('auto')),
                build=p.get('ro.build.display.id') or None)

def signature(ctx):
    # A version tag for stale UI detection, not an authentication token.
    import hashlib
    return hashlib.sha256(json.dumps(ctx,sort_keys=True).encode()).hexdigest()[:16]

def conflict(profile,current):
    before=profile.get('display') or {}
    return [label for field,label in FIELDS.items()
            if before.get(field) is not None and before[field]!=current.get(field)]

def inspect(sh):
    raw=sh(PROBE)
    meta=sh("""for k in ro.product.model ro.product.device ro.product.board ro.board.platform ro.hardware ro.build.version.release ro.product.cpu.abilist ro.vendor.build.date.utc ro.boot.flash.locked ro.boot.verifiedbootstate ro.boot.vbmeta.device_state init.svc.qw init.svc.dbgserver; do echo "$k=$(getprop "$k")"; done
echo "kernel=$(uname -r)"
echo "soc=$(cat /proc/device-tree/model 2>/dev/null | tr -d '\\000')"
echo "emmcSectors=$(cat /sys/block/mmcblk0/size 2>/dev/null)"
for field in vendor device; do echo "$field=$(cat /sys/class/net/wlan0/device/$field 2>/dev/null)"; done
echo "wifiDriver=$(readlink /sys/class/net/wlan0/device/driver 2>/dev/null)"
echo "logicalDisplay=$(wm size | head -1)"
echo "hotack=$(pm path com.htc.htcsettings | head -1)"
echo "keystoneLibrary=$(ls /vendor/lib/libkeystone.so /vendor/lib64/libkeystone.so /system/lib/libkeystone.so /system/lib64/libkeystone.so 2>/dev/null | head -1)" """)
    data={k:v or None for k,v in re.findall(r'^([a-zA-Z0-9_.]+)=(.*)$',meta,re.M)}
    ids=[data.get(key) or '' for key in ('vendor','device')]
    wifi=None
    if all(re.fullmatch('(?:0[xX])?[0-9A-Fa-f]{4}',i) for i in ids):
        wifi=':'.join(i[-4:].upper() for i in ids)
    return dict(hardware=data,display=context(raw),wifiId=wifi,
                linuxProfileWifi={'expected':'5449:0145','matches':None if not wifi else wifi=='5449:0145'},
                cornerProperties=sum('persist.display.keystone_'+p+d in props(raw) for p in ORDER for d in 'xy'),
                note='Android display size is not a panel ID. Board revision and firmware compatibility remain unverified.')

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('serial',help='Already authorized ADB serial or host:port')
    args=parser.parse_args()
    def shell(command):
        return subprocess.check_output(['adb','-s',args.serial,'shell',command],text=True,timeout=12)
    print(json.dumps(inspect(shell),indent=2))
