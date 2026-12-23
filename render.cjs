// Render JS-only public listings in a fresh, unauthenticated browser.
const { chromium } = require('playwright-core');
const fs = require('node:fs');
(async () => {
 const browser=await chromium.launch({channel:'chrome',headless:true,chromiumSandbox:true});
 try{
  const ctx=await browser.newContext({locale:'zh-CN'});
  const page=await ctx.newPage();
  await page.route('**/*',r=>['image','media','font'].includes(r.request().resourceType())?r.abort():r.continue());
  await page.goto('https://www.gucci.cn/zh/store-finder',{waitUntil:'domcontentloaded',timeout:45000});
  const cards=page.locator('.store-locator-card');
  await cards.first().waitFor({state:'attached', timeout:30000});
  const visible=await cards.allInnerTexts();
  if(visible.length<50 || visible.length>300) throw Error('unexpected card count');
  fs.writeFileSync('official-cn.json',JSON.stringify(visible));
  console.log('Gucci directory cards:',visible.length);
 }finally{await browser.close();}
})().catch(err=>{console.error(String(err));process.exitCode=1});