import sys
sys.path.insert(0,'outputs/Aster')
from controls import *
assert zoom('overscan 90,90,90,90')==90 and zoom('90,90,91,90') is None
assert all(len(typing(chr(i)))==2 for i in range(32,127))
assert not typing('⚡') and not reports('pad:128,0,0') and reports('pad:-1,0,0')[0][2]==255
p=Picture(lambda s:'package:/data/app/~~az/local.aster.tv-aaa/base.apk\npackage:/product/app/HotackSettingsT08_QZ-V1/test.apk' if s.startswith('pm') else 'ASTER_PQ [50,51,52,53,54,55]')
assert p.handle('picture:read')['values'][0]==50
for cmd in ['picture:set:6:50:0','picture:set:0:50:50','picture:set:1:10:101']:
 try:p.handle(cmd);assert False
 except ValueError:pass
print('Mac checks passed')
from unittest.mock import patch
class Pipe:
 def __init__(self): self.sent=bytearray();self.calls=0
 def write(self,data):
  self.calls+=1
  if self.calls==1:return None
  if self.calls==2:raise BlockingIOError()
  self.sent.extend(data[:3]);return len(data[:3])
f=FastInput([])
class Proc:
 stdin=Pipe()
 def poll(self):return None
f.proc=Proc()
with patch('select.select',return_value=([],[1],[])):
 f.write([{'id':1}])
 assert f.proc.stdin.sent==b'{"id":1}\n'
with patch('select.select',return_value=([],[],[])):
 try:f.write([{'id':1}]);assert False
 except TimeoutError:pass
print("Partial write and timeout passed")
for root in ('/product','/system/product'):
 def product_shell(cmd):
  apk=root+'/app/AsterHome/AsterHome.apk'
  if cmd.startswith('pm path'):return 'package:'+apk+'\npackage:/product/app/HotackSettingsT08_QZ-V1/test.apk'
  assert cmd.startswith('CLASSPATH='+apk+':')
  return 'ASTER_PQ [50,51,52,53,54,55]'
 assert Picture(product_shell).handle('picture:read')['values'][5]==55
print('AOSP product paths passed')
