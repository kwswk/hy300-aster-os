const fs=require('node:fs'),assert=require('node:assert/strict'),{chromium}=require('playwright');
(async()=>{
 const b=await chromium.launch({headless:true,executablePath:process.env.CHROMIUM_PATH});
 try{
 const p=await b.newPage({viewport:{width:393,height:780},isMobile:true,hasTouch:true});
 p.setDefaultTimeout(8500);
 const errors=[];p.on('pageerror',e=>errors.push(e.message));let confirm=false,dialog;
 p.on('dialog',d=>{dialog=d.message();return confirm?d.accept():d.dismiss()});
 const log=[],v=[30,114,85,165,3,152,9,57];
 let saved=false;let factory=90,reported=90;let pending=0,moving=false,applied=false;
 const html=fs.readFileSync('outputs/Aster/assets/direct.html','utf8');
 await p.route('**/*',async r=>{
    const key=r.request().postData();if(!key)return r.fulfill({body:html,contentType:'text/html'});
    log.push(key);let reply='ok';
    if(key==='status')reply='Full remote';
    if(key==='poweroff')return r.fulfill({status:log.filter(k=>k==='poweroff').length===1?409:204,body:''});
    if(key==='fit:read')reply='90';
    if(key==='picture:zoom')reply={zoom:reported};
    if(key.startsWith('cal:apply:')){pending=1;applied=true;reply={busy:true,message:'Opening manual correction…'}}
    if(key.startsWith('cal:plan:')){saved=true;reply={saved:'001122334455',message:'Saved'}}
    if(key==='cal:restore:001122334455'){pending=1;reply={busy:true,message:'Applying'}}
    if(key==='cal:read'){
     if(pending>0){pending--;reply={busy:true,message:'Adjusting top right…'}}
     else reply={busy:false,display:{zoom:factory},stamp:"0123abcd",moving,values:applied?[36,114,91,165,3,152,9,57]:v,tilt:[40,6.5],profiles:{...(saved?{'001122334455':{guided:true,values:v,name:'Sofa',tilt:[40,6.5]}}:{}),undo:{values:v,name:'Undo last adjustment',tilt:[40,6.5]}},message:applied?'Offsets verified. Take another photo to check the result.':'Ready'};
    }
    return r.fulfill({body:typeof reply==='string'?reply:JSON.stringify(reply)})
 });
 await p.addInitScript(()=>localStorage.setItem('asterPro','test'));
 await p.goto('http://aster.test/');
 const tap=selector=>p.locator(selector).tap();
 await tap('#powerOff');assert.match(dialog,/Power off/);assert(!log.includes('poweroff'));
 confirm=true;await tap('#powerOff');
 await p.waitForFunction(()=>document.querySelector('#powerNote').textContent.includes('Mac helper'));
 await tap('#powerOff');
 await p.waitForFunction(()=>document.querySelector('#powerNote').textContent.includes('Power off requested'));
 assert(await p.locator('#powerOff').isDisabled());assert.equal(log.filter(k=>k==='poweroff').length,2);
 confirm=false;
 await tap('#opt');await tap('#toolsMenu');await tap('#fitbox summary');
 await p.waitForFunction(()=>document.getElementById('fitpct').textContent==='81%');
 await tap('#fitsizes button:last-child');
 await p.waitForFunction(()=>document.getElementById('fitpct').textContent==='90%');
 assert.equal(await p.inputValue('#fitlevel'),'100');
 await tap('#fitsave');await p.waitForFunction(()=>document.getElementById('fitstatus').textContent.includes('Saved 100%'));
 assert(log.includes('fit:save:100'));
 await p.locator('#lab').evaluate(e=>e.scrollTop=document.getElementById('fitbox').offsetTop-75);
 await p.screenshot({path:'work/zoom-combined.png'});
 reported=95;await tap('#fitsave');await p.waitForFunction(()=>document.getElementById('fitstatus').textContent.includes('changed'));
 assert.equal(log.filter(x=>x==='fit:save:100').length,1);
 factory=reported=null;await p.waitForFunction(()=>document.getElementById('fitinfo').textContent.includes('unknown'));
 await tap('#exitlab');await tap('#opt');await tap('#toolsMenu');await p.waitForFunction(()=>document.getElementById('fitstatus').textContent.includes('Saved Aster size 90%'));
 log.length=0;
 await tap('#fitpreview');await p.waitForFunction(()=>document.getElementById('fitstatus').textContent.includes('Previewing 90%'));
 await p.locator('#lab').evaluate(e=>e.scrollTop=document.getElementById('fitbox').offsetTop-55);await p.locator('#fitbox').screenshot({path:'work/fit-phone.png'});
 await tap('#fitsizes button:last-child');await p.waitForFunction(()=>document.getElementById('fitstatus').textContent.includes('Previewing 100%'));
 await p.locator('#fitlevel').evaluate(e=>{e.value=91;e.dispatchEvent(new Event('change'))});
 await p.waitForFunction(()=>document.getElementById('fitstatus').textContent.includes('Previewing 91%'));
 await tap('#fitsave');await p.waitForFunction(()=>document.getElementById('fitstatus').textContent.includes('Saved 91%'));
 assert.deepEqual(log.filter(x=>x.startsWith('fit:')),['fit:preview:90','fit:preview:100','fit:preview:91','fit:save:91']);
 await tap('#fitbox summary');await tap('#showgrid');await p.waitForSelector('[data-edge=top]:enabled');
 await p.screenshot({path:'work/trim-ui.png'});
 assert.equal(await p.locator('#lab').evaluate(x=>x.scrollWidth<=x.clientWidth),true);
 await tap('[data-edge=right]');assert.match(await p.locator('#trimnote').innerText(),/at its limit/);
 await tap('[data-edge=top]');assert.match(dialog,/top edge.*2 steps/);assert.equal(log.some(k=>k.startsWith('cal:apply')),false);
 await tap('[data-step="6"]');confirm=true;await tap('[data-edge=top]');
 await p.waitForSelector('[data-edge=top]:disabled');await p.waitForSelector('[data-edge=top]:enabled');
 assert.equal(log.filter(k=>k==='grid').length,2);
 assert.deepEqual(log.filter(k=>k.startsWith('cal:apply:')),['cal:apply:'+v.join()+':36,114,91,165,3,152,9,57:40,6.5:0123abcd']);
 assert.match(await p.locator('#live').innerText(),/Edge adjusted/);
 moving=true;await p.waitForSelector('[data-edge=top]:disabled');moving=false;
 await p.setViewportSize({width:320,height:610});assert.equal(await p.locator('#lab').evaluate(x=>x.scrollWidth<=x.clientWidth),true);
 await p.waitForSelector('[data-edge=top]:enabled');await tap('[data-page=scan]');await tap('#showchart');
 await p.waitForFunction(()=>document.getElementById('live').textContent.includes('Chart requested'));
 const bytes=fs.readFileSync('work/os-7.png').toString('base64');
 const pic=await p.evaluate(async bytes=>{
 const im=new Image;im.src='data:image/png;base64,'+bytes;await im.decode();const c=document.createElement('canvas');c.width=1520;c.height=920;c.getContext('2d').drawImage(im,120,100,1280,720);return c.toDataURL().split(',')[1]},bytes);
 await p.locator('#choose').setInputFiles({name:'sample.png',mimeType:'image/png',buffer:Buffer.from(pic,'base64')});
 await p.waitForFunction(()=>document.getElementById('steps').textContent.includes('Aligned in this photo'));
 assert.equal(await p.locator('#apply').isDisabled(),true);
 await tap('[data-page=adjust]');await tap('#fitbox summary');await tap('#fitmovie');await p.waitForSelector('#lab',{state:'hidden'});assert(log.includes('fit:movie:91'));assert.deepEqual(errors,[]);console.log('Passed. Mobile layout, limit warning, cancel, 6-step command, progress lock, grid return, motion guard, camera scan and no-op guard.');
 await tap('#opt');await p.waitForSelector('#next:enabled');
 await tap('#next');await p.waitForSelector('#gPhoto .pick');
 await p.locator('#choose').setInputFiles({name:'sample.png',mimeType:'image/png',buffer:Buffer.from(pic,'base64')});
 await p.waitForSelector('#gFrame canvas:visible');
 await tap('#next');await tap('#previous');await tap('#next');
 assert.equal(await p.locator('#fromWall').getAttribute('aria-pressed'),'true');
 assert.match(await p.locator('#gHelp').innerText(),/No sensor data/);
 const mark=async(x,y)=>{const b=await p.locator('#preview').boundingBox();await p.touchscreen.tap(b.x+x*b.width,b.y+y*b.height)};
 assert(await p.locator('#next').isDisabled());
 await mark(.1,.05);assert(await p.locator('#next').isDisabled());
 await mark(.16,.05);assert(await p.locator('#next').isDisabled());
 await tap('#fromWall');await mark(.1,.05);await mark(.9,.05);
 assert(await p.locator('#next').isEnabled());
 await tap('#next');await tap('#previous');
 assert.match(await p.locator('#gHint').innerText(),/Photo only/);
 await tap('#fromSeat');assert(await p.locator('#next').isEnabled());
 await tap('#fromWall');assert(await p.locator('#next').isDisabled());
 await mark(.1,.05);await mark(.9,.05);await tap('#next');
 assert(await p.locator('#next').isDisabled());
 await p.locator('#positionName').fill('Sofa');await tap('#next');
 await p.waitForSelector('#profiles .selected');
 assert(log.some(k=>k.startsWith('cal:plan:536f6661:')&&k.length<=420));
 assert(!log.some(k=>k.startsWith('cal:restore:')));
 await tap('#profiles .selected button:first-of-type');
 await p.waitForFunction(()=>document.getElementById('live').textContent.includes('Adjusting top right'));
 assert(log.includes('cal:restore:001122334455'));assert.deepEqual(errors,[]);
 console.log('Guided flow passed. Only Select requests a hardware change.');
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
