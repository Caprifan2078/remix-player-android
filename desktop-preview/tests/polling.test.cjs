const fs=require('node:fs');
const vm=require('node:vm');
const path=require('node:path');
const source=fs.readFileSync(path.join(__dirname,'..','ui','app.js'),'utf8');
const match=source.match(/setInterval\(\(\)=>\{if\(importing\)poll\(\)\},1000\);setInterval\(\(\)=>\{if\(!importing\)poll\(\)\},60000\)/);
if(!match)throw Error('poll schedule missing');
let calls=0, timers=[];
const context={importing:false,poll:()=>calls++,setInterval:(fn,ms)=>timers.push({fn,ms})};
vm.runInNewContext(match[0],context);
function simulateMinute(){for(let ms=1000;ms<=60000;ms+=1000)for(const t of timers)if(ms%t.ms===0)t.fn()}
simulateMinute();if(calls!==1)throw Error(`idle requests: ${calls}`);
calls=0;context.importing=true;simulateMinute();if(calls!==60)throw Error(`import requests: ${calls}`);
console.log('PASS: 1 idle request/minute; 60 import progress requests/minute');
