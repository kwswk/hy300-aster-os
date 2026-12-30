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
