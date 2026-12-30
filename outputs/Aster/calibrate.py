import cv2 as cv,numpy as np,sys
def border(path):
 im=cv.imread(path).astype('int16')
 b,g,r=cv.split(im)
 mask=((b-r>88)&(b-g>25)&(b>132)).astype('uint8')
 c=max(cv.findContours(mask,cv.RETR_EXTERNAL,cv.CHAIN_APPROX_NONE)[0],key=cv.contourArea)
 pts=c.reshape(-1,2)
 q=cv.approxPolyDP(cv.convexHull(c),.02*cv.arcLength(c,True),True).reshape(-1,2)
 assert len(q)==4 and cv.contourArea(c)>70000
 q=np.roll(q,-np.argmin(q.sum(axis=1)),axis=0)
 lines=[]
 for i in range(4):
  a,z=q[i],q[(i+1)%4]
  v=z-a; t=(pts-a)@v/(v@v)
  x=pts[(t>.06)&(t<.94)&(np.linalg.norm(pts-a-t[:,None]*v,axis=1)<10)]
  if len(x)<50:raise ValueError("Edge not clearly visible")
  vx,vy,cx,cy=cv.fitLine(x,cv.DIST_HUBER,0,.01,.01).ravel()
  lines.append([vy,-vx,vx*cy-vy*cx])
 p=np.array([np.cross(lines[i-1],lines[i]) for i in range(4)])
 return p[:,:2]/p[:,2:]
import pathlib,subprocess,time,tempfile,re,os
root=pathlib.Path(__file__).resolve().parent
def adb(*args):
 return subprocess.check_output(['/opt/homebrew/bin/adb','-s','192.168.1.212:5555',*args],timeout=35)
def shell(*a):return adb('shell',*map(str,a)).decode()
def focus():
 return next(x for x in shell('dumpsys','window').splitlines() if 'mCurrentFocus=' in x)
def require(name):
 if 'com.htc.htcsettings/com.htc.activity.'+name+'}' not in focus():raise RuntimeError('Unexpected panel. Open Manual Down Keystonecorrection and retry.')
def screen():return cv.imdecode(np.frombuffer(adb('exec-out','screencap','-p'),np.uint8),1)
def manual():
 if 'CorrectionActivity}' in focus():return
 shell('am','start','-n','com.htc.htcsettings/com.htc.activity.ProjectionActivity')
 time.sleep(1.4);require('ProjectionActivity')
 shell('input','tap',985,380);time.sleep(1.4);require('CorrectionIndexActivity')
 img=screen()
 if img.shape[:2]!=(720,1280) or img[284,1154,:].min()<155:
  raise RuntimeError('Switch Auto off and open Manual Down Keystonecorrection first.')
 shell('input','tap',412,363);time.sleep(1.3);require('CorrectionActivity')
def offsets():
 pairs=dict(re.findall(r'keystone_(..[xy])\]: \[(\d+)\]',shell('getprop')))
 return np.array([[int(pairs[k+a]) for a in 'xy'] for k in ['lt','rt','rb','lb']])
def active():
 require('CorrectionActivity')
 im=screen()
 pts=[(96,96),(1184,96),(1184,624),(96,624)]
 selected=[i for i,(x,y) in enumerate(pts) if im[y,x,2]<150 and im[y,x,0]>100]
 if len(selected)!=1:raise RuntimeError('Cannot verify highlighted corner')
 return selected[0]
def plan(p,old):
 edges=np.linalg.norm(p-np.roll(p,-1,axis=0),axis=1)
 width,height=(edges[:2]+edges[2:])/2
 if not (1.3<width/height<2.15 and min(p.min(),1280-p[:,0].max(),720-p[:,1].max())>8 and max(abs(edges[:2]/edges[2:]-1))<.20):raise ValueError('Centre all corners with a margin.')
 w=min(max(edges[0],edges[2]),height*16/9)
 h=w*9/16
 center=p.mean(axis=0)
 left,right=center[0]-w/2,center[0]+w/2
 top,bottom=center[1]-h/2,center[1]+h/2
 goal=np.array([[left,top],[right,top],[right,bottom],[left,bottom]])
 diff=goal-p
 scale=np.array([[.00115,.00138],[-.00115,.00138],[-.001,-.00112],[.001,-.00112]])*[width,height]
 steps=np.rint(.84*diff/scale).astype(int).clip(-28,28)
 result=np.maximum(-old,np.minimum(steps, np.maximum(0,165-old)))
 return result,float(np.max(abs(diff))/height)
def adjust(change):
 start=active()
 for j in range(4):
  i=(start+j)%4
  if active()!=i:raise RuntimeError('Corner changed unexpectedly')
  x,y=change[i]
  hx,hy=[(22,20),(21,20),(21,19),(22,19)][i]
  keys=[hx if x>0 else 43-hx]*abs(x)+[hy if y>0 else 39-hy]*abs(y)
  if j<3:keys+=[23]
  if keys:shell('input','keyevent',*keys)
  time.sleep(.35)
def run():
 dry='--check' in sys.argv
 manual()
 with tempfile.TemporaryDirectory() as folder:
  tmp=pathlib.Path(folder)
  if not dry:subprocess.run(['swiftc',str(root/'camera.swift'),'-o',str(tmp/'cam')],check=True)
  old=offsets()
  print('Starting offsets TL TR BR BL',old.tolist(),flush=True)
  if not dry:(root/'last-offsets.txt').write_text(str(old.tolist()))
  previous=None;previousError=9
  for iteration in range(5):
   if dry:frame=sys.argv[-1]
   else:
    frame=str(tmp/'frame.png')
    subprocess.run([str(tmp/'cam'),frame],check=True,timeout=65)
   p=border(frame);current=offsets();delta,err=plan(p,current)
   print('Corner',active()+1,'Maximum error relative to height',round(err*100,2),'%',flush=True)
   if dry:return
   if previous is not None and np.max(abs(previous-p.mean(axis=0)))>18:raise RuntimeError('Camera moved. Check the grid.')
   if err>previousError+.012:
    correction=prior-current
    if np.max(abs(correction))<=30:adjust(correction)
    print('Stopped after error increased. Check alignment.');break
   if err<.009 or iteration==4 or not delta.any():break
   previous=p.mean(axis=0);previousError=err;prior=current
   adjust(delta)
   if not np.array_equal(offsets(),current+delta):raise RuntimeError('Firmware limited the move. Inspect current settings.')
  require('CorrectionActivity');shell('input','keyevent',4);time.sleep(.8)
  shell('am','start','-a','android.intent.action.MAIN','-c','android.intent.category.HOME','-n','local.aster.tv/.Home','--ez','grid','true')
  print('Check the grid from your viewing position. Final offsets',offsets().tolist())
if __name__=='__main__':run()
