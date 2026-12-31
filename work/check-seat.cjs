'use strict';
// Exercise the real inline script without a browser, saved pairing or network.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const file = path.join(__dirname, '../outputs/Aster/assets/direct.html');
const script = fs.readFileSync(file, 'utf8').match(/<script>([\s\S]*?)<\/script>/)[1];
const element = () => ({getContext: () => ({}), addEventListener() {}});
const ctx = {
  document: {getElementById: element, querySelector: element, querySelectorAll: () => [], addEventListener() {}},
  window: {addEventListener() {}}, setInterval() {}
};

const {offsetFrame,phoneGravity,wallView,seatFrame,project}=vm.runInNewContext(script+'\n({offsetFrame,phoneGravity,wallView,seatFrame,project})',{...ctx});
const raw=[[285,1128],[2423,586],[2595,1920],[320,2336]];
const sensor={down:[-.0196,.90093,-.43353],mm:26};
for(const file of process.argv.slice(2)){
 const d=fs.readFileSync(file);
 const s=phoneGravity(d.buffer.slice(d.byteOffset,d.byteOffset+d.length));
 console.log(s);assert.ok(s);
}
assert.equal(phoneGravity(new ArrayBuffer(10)),null);
const wall=wallView(raw,2752,3669,sensor,[[600,692],[1400,251]]);
assert.ok(Math.abs(wall.yaw+31.3)<.2);
function check(points,angle,degrees){
 const frame=seatFrame(points,angle,degrees).split(',').map(Number);
 const map=project(points);
 const [a,b,c,d]=[0,2,4,6].map(i=>map(frame[i],frame[i+1]));
 const length=(x,y)=>Math.hypot(x[0]-y[0],x[1]-y[1]);
 if(degrees!=null){
  const r=degrees*Math.PI/180,[x,y]=map(640,360),[u,v]=map(640+100*Math.cos(r),360+100*Math.sin(r));
  angle=Math.atan2(v-y,u-x);
 }
 assert.ok(Math.abs(Math.atan2(b[1]-a[1],b[0]-a[0])-angle)<.004);
 assert.ok(Math.abs(length(a,b)/length(b,c)-16/9)<.01);
 assert.ok(Math.abs(length(a,c)/length(b,d)-1)<.006);
 assert.ok(frame.every((x,i)=>x>=10&&x<=(i%2?710:1270)));
}
check(raw,0,4.9);check(raw,0,null);check(wall.flat,0,null);
for(let a=-25;a<=25;a++)check([[0,0],[1280,0],[1280,720],[0,720]],0,a);
assert.throws(()=>seatFrame([[0,0],[1,1],[0,1],[1,0]]));
console.log('Seat geometry passed');
// A front-facing camera gives the same projection at both slider endpoints.
const model=[1280,720,26,0,1,0,0,0,1280,0,1280,720,0,720,10,20,1270,20,0,0,0,0,0];
assert.equal(offsetFrame(model),seatFrame([[0,0],[1280,0],[1280,720],[0,720]]));
model[18]=100;
assert.equal(offsetFrame(model),'18,10,1262,10,1262,710,18,710');
model[20]=8;
assert.equal(offsetFrame(model),'26,10,1262,10,1262,710,18,710');
model[21]=45;model[22]=-15;
const shifted=offsetFrame(model).split(',').map(Number);
assert.equal((shifted[0]-8+shifted[4])/2,685);
assert.equal((shifted[1]+shifted[5])/2,345);
// A chart already warped by hardware still maps to a 16:9 rectangle.
const native=[171,245,135,95,91,249,174,30];
const chart=[[171,245],[865,95],[909,751],[174,970]].map(([x,y])=>[x*1.28,y*.72]);
const fit=seatFrame(chart,0,null,0,0,0,native).split(',').map(Number);
const plane=project(chart);
const physical=[0,2,4,6].map(i=>plane(fit[i],fit[i+1]));
assert(Math.abs(physical[0][1]-physical[1][1])<1);
assert(Math.abs(physical[0][0]-physical[3][0])<1);
assert(Math.abs((physical[1][0]-physical[0][0])/(physical[3][1]-physical[0][1])-16/9)<.01);
console.log('Native panel fit passed.');
// High seam from the phone screenshot with simulated iPhone gravity.
{
 const points=[[63,300],[517,358],[520,602],[41,587]];
 const seam=[[188,92],[460,101]],v=[139,171,26,5,3,131,119,8];
 const panel=project([[139,171],[974,5],[997,869],[119,992]]);
 const photo=project(points);
 for(const pitch of [0,.35,.52]){
  const gravity={down:[0,Math.cos(pitch),-Math.sin(pitch)],mm:26};
  const wall=wallView(points,580,774,gravity,seam);
  const frame=seatFrame(wall.flat,0,null,0,0,0,v,true,{points,w:580,h:774}).split(',').map(Number);
  const offsets=[];
  for(let i=0;i<4;i++){
   const xy=frame.slice(i*2,i*2+2);
   const [x,y]=photo(...xy);
   assert(x>=0&&x<=580&&y>101&&y<=774);
   const [a,b]=panel(...xy);
   offsets.push(i===1||i===2?1000-a:a,i>=2?1000-b:b);
  }
  assert(offsets.every(n=>n>=0&&n<=250));
  for(const [a,b] of [[0,2],[4,6],[1,7],[3,5]])assert(offsets[a]+offsets[b]<=449);
 }
 console.log('High ceiling preview and hardware travel passed.');
}
