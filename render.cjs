// Public directories which require JavaScript. Isolate failures by provider.
const {chromium}=require('playwright-core');
const fs=require('node:fs');
async function gucci(browser){
 const ctx=await browser.newContext({locale:'zh-CN'});
 try {
  const page=await ctx.newPage();
  await page.route('**/*',r=>['image','media','font'].includes(r.request().resourceType())?r.abort():r.continue());
  await page.goto('https://www.gucci.cn/zh/store-finder',{waitUntil:'domcontentloaded',timeout:45000});
  const cards=page.locator('.store-locator-card');
  await cards.first().waitFor({state:'attached',timeout:30000});
  const visible=await cards.allInnerTexts();
  if(visible.length<50 || visible.length>300) throw Error('unexpected card count');
  fs.writeFileSync('official-cn.json',JSON.stringify(visible));
  console.log('Gucci directory cards:',visible.length);
 } finally {await ctx.close()}
}
(async()=>{
 const browser=await chromium.launch({channel:'chrome',headless:true,chromiumSandbox:true});
 try{
  const tasks=[gucci(browser)];
  for(const stem of ['special79','fashion79','jewels79']){
   if(!fs.existsSync('./'+stem+'.cjs'))continue;
   tasks.push((async()=>{
    const data=await require('./'+stem+'.cjs').collect(browser);
    if(!data||typeof data!=='object')throw new Error(stem+' returned no directories');
    fs.writeFileSync(stem+'.json',JSON.stringify(data));
    console.log(stem,Object.keys(data).join(', '));
   })());
  }
  const deadline=new Promise(resolve=>setTimeout(()=>resolve([]),113000).unref());
  const results=await Promise.race([Promise.allSettled(tasks),deadline]);
  if(!results.length)console.warn('Directory rendering deadline reached. Using the successful sources.');
  for(const x of results)if(x.status==='rejected')console.warn('Render unavailable',String(x.reason).slice(0,155));
 }finally{await browser.close()}
})().catch(err=>{console.error(String(err));process.exitCode=1});
