const fs=require('node:fs'),assert=require('node:assert/strict'),{chromium}=require('playwright');
(async()=>{
 const b=await chromium.launch({headless:true,executablePath:process.env.CHROMIUM_PATH});
 try{
 const p=await b.newPage({viewport:{width:393,height:780},isMobile:true,hasTouch:true});
 p.setDefaultTimeout(8500);
 const errors=[];p.on('pageerror',e=>errors.push(e.message));let confirm=false,dialog;
 p.on('dialog',d=>{dialog=d.message();return confirm?d.accept():d.dismiss()});
 const log=[],v=[30,114,85,165,3,152,9,57];
 let mode='Full remote';let levels=[50,60,47,50,32,85];let pending=0,moving=false,applied=false;
 let changed=false;const pins=JSON.parse(fs.readFileSync('work/gallery/favorites.json')); const html=fs.readFileSync('outputs/Aster/assets/direct.html','utf8');
 await p.route('**/*',async r=>{
    const key=r.request().postData();if(!key)return r.fulfill({body:html,contentType:'text/html'});
    log.push(key);let reply='ok';
 if(key==='picture:zoom') reply={zoom:90};
 if(key==='picture:set:5:32:37')await new Promise(resolve=>setTimeout(resolve,8000));if(key.startsWith('picture:set:'))levels[4]=Number(key.split(':').pop());
 if(key.startsWith('picture:set:')||key==='picture:read')reply={values:levels};
    if(key==='slots')reply=['YouTube','Play Store','CastBay','Files'];if(key.startsWith('favorites:')){
    const version=changed?'bb':'aa';if(key==='favorites:'+version)return r.fulfill({status:204});
    const rows=pins.slice();if(changed)rows[4]=['Movies',rows[2][1]];reply=[version,rows];
    }if(key==='status')reply=mode; if(key==='up'&&mode==='Lab background')return r.fulfill({status:412});
    if(key.startsWith('cal:apply:')){pending=1;applied=true;reply={busy:true,message:'Opening manual correction…'}}
    if(key==='cal:read'){
     if(pending>0){pending--;reply={busy:true,message:'Adjusting top right…'}}
     else reply={busy:false,moving,values:applied?[36,114,91,165,3,152,9,57]:v,tilt:[40,6.5],profiles:{abcdef123456:{values:v,name:'Main seat',tilt:[40,6.5]},undo:{values:v,name:'Undo last adjustment',tilt:[40,6.5]}},message:applied?'Offsets verified. Take another photo to check the result.':'Ready'};
    }
    return r.fulfill({body:typeof reply==='string'?reply:JSON.stringify(reply)})
 });
 const snap=async(id,fullPage=false)=>{await p.waitForTimeout(220);await p.screenshot({path:'work/gallery/mobile-'+id+'.png',fullPage})};
 await p.goto('http://aster.test/');await snap('login');
 await p.addInitScript(()=>localStorage.setItem('asterPro','test'));
 await p.goto('http://aster.test/');
 const tap=selector=>p.locator(selector).tap();
 await p.waitForSelector('#strip button:enabled');
 assert.equal(await p.locator('#strip img').count(),4);
 await p.waitForFunction(()=>[...document.querySelectorAll('#strip img')].every(x=>x.naturalWidth===96));

for (const [width,height] of [[320,568],[393,780],[430,932]]){
 await p.setViewportSize({width,height});
 assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth&&document.querySelector('#media').getBoundingClientRect().bottom<=innerHeight));
 if(width===393)await snap('polish',true);
}
await p.setViewportSize({width:393,height:780});
mode='Aster Lab';await p.evaluate(()=>ping());await p.waitForSelector('#inputbar',{state:'hidden'});
assert.equal(await p.textContent('[data-k=hdmi]'),'Movies');
mode='Lab background';await tap('[data-k=up]');await p.waitForSelector('#resume');
assert(await p.locator('main').isHidden());assert(await p.locator('#media').isVisible());
mode='Aster Lab';await tap('[data-k=home]');await p.waitForSelector('main');
mode='Full remote';await p.evaluate(()=>ping());await p.waitForSelector('#inputbar');
await tap('#picture');await p.waitForSelector('#pqRows input');await p.setViewportSize({width:393,height:1220});await snap('picture');await p.setViewportSize({width:393,height:780});
await p.locator('#pqRows input').first().evaluate(x=>{x.value=37;x.dispatchEvent(new Event('change'))});
await tap('#exitPQ');await tap('#picture');assert(await p.locator('#pqRows input').first().isDisabled());await p.waitForFunction(()=>document.getElementById('pqStatus').innerText.includes('verified'));
assert.equal(levels[4],37);await tap('#pqUndo');await p.waitForTimeout(250);assert.equal(levels[4],32);
await tap('#exitPQ');confirm=true;await tap('#turbo');await tap('[data-k=up]');await tap('#padMode');await snap('pad');await tap('#pad');
await tap('#keyboard');await tap('#liveKeys');await p.locator('#message').fill('hi');await tap('[data-k=space]');assert.equal(await p.inputValue('#message'),'hi ');
await tap('[data-k=erase]');assert.equal(await p.inputValue('#message'),'hi');
await p.press('#message','Enter');await tap('#typeform button');
await p.waitForTimeout(500);assert.deepEqual(log.filter(k=>k==='live:IA=='||k==='fast:erase'||k==='fast:enter'),['live:IA==','fast:erase','fast:enter','fast:enter']);console.log(errors,log);for(const k of ['fast:up','pad:click','live:aGk='])assert(log.includes(k));assert.deepEqual(errors,[]);
}finally{await b.close()} })().catch(e=>{console.error(e);process.exit(1)})
