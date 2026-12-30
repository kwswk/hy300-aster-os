"""Offline geometry and compatibility checks. Never connects to ADB."""
import sys, tempfile, threading
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,'outputs/Aster')
import optics, projection
props='''[persist.vendor.overscan.main]: [overscan 90,90,90,90]
[ro.build.display.id]: [fixture]
[persist.sys.panelvalue]: [0]
aspect=0
auto=0
'''
values=''.join(f'[persist.display.keystone_{key}]: [{i}]\n' for i,key in enumerate(['ltx','lty','rtx','rty','rbx','rby','lbx','lby']))
frame=props+values+'0,0,-1000\n'
ctx=projection.context(props)
assert ctx==dict(zoom=90,aspect='16:9',auto=False,panel=0,build='fixture')
assert all(x is None for x in projection.context('aspect=null\nauto=null').values())
assert projection.inspect(lambda cmd:props+values if cmd==projection.PROBE else 'kernel=test')['cornerProperties']==8
with tempfile.TemporaryDirectory() as tmp,patch.object(optics,'sh',return_value=frame) as sh,patch.object(optics,'DATA',Path(tmp)/'profiles.json'),patch.object(optics,'worker') as worker:
 def run(key):return optics.handle(key,threading.Lock())
 a=run('read')
 assert a['values']==list(range(8))
 run('save:426564:536f6661')
 db=optics.load()
 key=next(k for k in db if len(k)==12)
 assert db[key]['seat']=='Sofa' and db[key]['display']==ctx
 assert run('restore:'+key)['busy']==False
 for src,dst in [('90,90,90,90','95,95,95,95'),('auto=0','auto=1'),('aspect=0','aspect=2'),('[0]\naspect','[1]\naspect'),('fixture','alternate')]:
  sh.return_value=frame.replace(src,dst)
  for cmd in ['restore:'+key,'apply:0,1,2,3,4,5,6,7:1,1,2,3,4,5,6,7:0,0:'+a['stamp']]:
   try:run(cmd);assert False,cmd
   except ValueError as e:assert any(s in str(e) for s in ('before restoring','Display settings changed','auto keystone off'))
 worker.assert_not_called()
 assert 'undo' not in optics.load()
 assert not projection.conflict({'name':'legacy'},ctx)
print('Passed corner ordering, profile storage, missing fields, legacy and stale calibration checks.')

for sample,expected in [('vendor=0xc8a1\ndevice=0x0082',False),('vendor=5449\ndevice=0145',True),('',None)]:
 report=projection.inspect(lambda cmd:props+values if cmd==projection.PROBE else sample)
 assert report['linuxProfileWifi']['matches'] is expected
print('Wi-Fi ID comparison passed, including unavailable data.')

def status_fixture(command):
    if command == projection.PROBE:
        return props
    for prop in ('ro.boot.flash.locked','ro.boot.verifiedbootstate','ro.boot.vbmeta.device_state','init.svc.qw','init.svc.dbgserver'):
        assert prop in command
    return 'ro.boot.flash.locked=1\ninit.svc.qw=stopped\ninit.svc.dbgserver=\n'
hw=projection.inspect(status_fixture)['hardware']
assert hw['init.svc.qw']=='stopped' and hw['init.svc.dbgserver'] is None
assert hw['ro.boot.flash.locked']=='1'
print('Read-only boot and service status checks passed.')
