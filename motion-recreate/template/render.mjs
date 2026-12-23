// node render.mjs stills <out dir> <scale> t1 t2 ...   |   node render.mjs seq <scale> <fps> <from frame> <to frame>   (seq is called by render.py)
// The page owns everything: window.__size [w,h], __dur seconds, __blur [[from s, to s, samples], ...], __ready promise, __frame(t).
import fs from 'fs';import path from 'path';import {pathToFileURL} from 'url';
import pp from 'puppeteer';
const [mode,...a]=process.argv.slice(2);const out=mode==='stills'?a.shift():0,scale=a.shift();
const br=await pp.launch({headless:true,args:['--allow-file-access-from-files','--enable-gpu',...(process.platform==='win32'?['--use-angle=d3d11']:[]),'--force-color-profile=srgb','--hide-scrollbars','--force-device-scale-factor='+scale]});
const pg=await br.newPage();let bad=0;pg.on('pageerror',e=>{bad=1;console.error('ERR',e.message)});
const url=pathToFileURL(path.resolve('index.html')).href;await pg.goto(url);const [W,H]=await pg.evaluate(()=>window.__size);
await pg.setViewport({width:W,height:H,deviceScaleFactor:+scale});await pg.evaluate(()=>window.__ready);const blur=await pg.evaluate(()=>window.__blur||[]);
if(mode==='info'){console.log(JSON.stringify({size:[W,H],dur:await pg.evaluate(()=>window.__dur)}));await br.close();process.exit(bad)}
const cdp=await pg.createCDPSession();const grab=async(t,q=96)=>{await pg.evaluate(t=>{window.__frame(t);return new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))},t);return Buffer.from((await cdp.send('Page.captureScreenshot',{format:'jpeg',quality:q,optimizeForSpeed:true})).data,'base64')};
if(mode==='stills'){fs.mkdirSync(out,{recursive:true});for(const t of a)fs.writeFileSync(`${out}/t${(+t).toFixed(3)}.jpg`,await grab(+t))}
else{const [fps,from,to]=a.map(Number),n=t=>Math.max(1,...blur.filter(([x,y])=>t>=x&&t<y).map(b=>b[2]));
  const w=b=>new Promise(r=>process.stdout.write(b)?r():process.stdout.once('drain',r));
  for(let i=from;i<to;i++){const k=n(i/fps);for(let j=0;j<k;j++){const d=await grab((i+(j/k)*.5)/fps),h=Buffer.alloc(8);h.writeUInt32LE(k,0);h.writeUInt32LE(d.length,4);await w(h);await w(d)}}}
await br.close();process.exit(bad);
