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

# Simulate the projector and run each worker synchronously without contacting ADB.
with tempfile.TemporaryDirectory() as tmp, patch.object(optics,'DATA',Path(tmp)/'profiles.json'), \
     patch.object(optics,'read') as read, patch.object(optics,'apply') as apply, \
     patch.object(optics,'sh') as shell, patch.object(threading,'Thread') as job:
    job.side_effect=lambda target,args,daemon: type('Immediate',(),{'start':lambda self: target(*args)})()
    old=[157,234,119,201,10,195,147,144]
    tilt=[26.9,3.2]
    read.return_value=old,tilt,ctx
    stamp=run('read')['stamp']
    coords=[-9,-5,1289,-5,1289,725,-9,725]
    expected=[152,231,115,197,3,190,141,139]
    csv=lambda v:','.join(map(str,v))
    plan=f'plan:536f6661:{csv(old)}:{csv(coords)}:{csv(tilt)}:{stamp}'
    for bad in [plan+'x',plan.replace('26.9','40.0'),plan.replace('157,','159,'),plan.replace('1289,-5','-9,-5')]:
        try:run(bad);assert False,bad
        except ValueError:pass
    ident=run(plan)['saved']
    assert optics.load()[ident]['values']==expected!=old
    apply.assert_not_called()
    shell.assert_not_called()
    read.return_value=old,[40,6],ctx
    try:run('restore:'+ident);assert False
    except ValueError:pass
    read.return_value=old,tilt,ctx
    run('restore:'+ident)
    apply.assert_called_once_with(old,expected,ctx)
    assert optics.load()['allapps']['source']==ident
    assert 'hardwareSeat true' in shell.call_args.args[0]
    read.return_value=expected,tilt,ctx
    run('restore:undo')
    apply.assert_called_with(expected,old,ctx)
print('Guided save, movement guard, hardware selection and undo passed.')
assert optics.fit_plan([1,104,89,165,0,165,47,42],[267,164,1101,10,1048,574,225,675])==([171,245,135,95,91,249,174,30],23)
assert optics.bound([0,250,0,0,0,0,0,0]) and not optics.bound([0,251,0,0,0,0,0,0])

from controls import ProjectorPower
import subprocess
with patch('subprocess.check_output',return_value=b'Other') as model, patch('subprocess.Popen') as launch:
    power=ProjectorPower(['adb','-s','fixture'])
    assert not power.request()
    launch.assert_not_called()
    model.return_value=b'HY300\n'
    launch.return_value.wait.side_effect=[subprocess.TimeoutExpired('svc',.35),0]
    assert power.request() and not power.request()
    assert launch.call_count==1
    assert launch.call_args.args[0]==['adb','-s','fixture','shell','svc','power','shutdown']
print('Power request passed with mocked device, model guard and duplicate protection.')
