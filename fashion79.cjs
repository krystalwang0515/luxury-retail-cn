// Render the public mainland directories. No cookies, location permission or login required.
module.exports.collect=async function collect(browser){
 const ctx=await browser.newContext({locale:'zh-CN'}), out={};
 const deadline=Date.now()+67000;
 await ctx.route('**/*',r=>['image','media','font'].includes(r.request().resourceType())?r.abort():r.continue());
 async function site(brand,url,selector){
  const p=await ctx.newPage();
  try {
   p.setDefaultTimeout(4200);
   await p.goto(url,{waitUntil:'domcontentloaded',timeout:24000});
   await p.locator(selector).first().waitFor({state:'attached',timeout:16000});
   if(brand!=='葆蝶家'){out[brand]=await p.content();return}
   const m=p.locator('main'), toggles=m.locator('.select-toggle');
   const options=m.locator('li.select-option:visible');
   async function select(index,pos){
    await toggles.nth(index).click();
    await options.first().waitFor({state:'visible'});
    const n=await options.count();
    await options.nth(pos).click();
    return n;
   }
   let count=1;
   for(let a=0;a<count&&a<40;a++){
    let cities=1;
    for(let b=0;b<cities&&b<40;b++){
     if(Date.now()>deadline)return;
     count=await select(0,a);cities=await select(1,b);
     await m.getByText('选择',{exact:true}).click();
     const back=m.getByText('返回门店分布',{exact:true});
     await back.waitFor({state:'attached'});
     await m.locator('[class$="__storeItem"]').first().waitFor({state:'attached',timeout:2250}).catch(()=>{});
     out[brand]=(out[brand]||'')+await m.innerHTML()+'\n';
     await back.click();
    }
   }
  }catch(e){console.log('Directory render',brand,e.name)}
  finally{await p.close().catch(()=>{})}
 }
 try{
 const work=Promise.allSettled([
 site('布里奥尼','https://www.brioni.cn/store','h1 + p + p'),
 site('葆蝶家','https://www.bottegaveneta.cn/store-locator','main .select-toggle'),
 site('圣罗兰','https://www.ysl.cn/store-locator','[class*="storeListItemContent-"]'),
 site('巴黎世家','https://www.balenciaga.cn/store-locator','.storeList [class$="__address"]'),
 site('博柏利','https://stores.burberry.com/en/site-map/cn','a.sitemap-location[href^="/en/cn/"]'),
 site('盟可睐','https://www.moncler.cn/storelocator/china','.list h6')
 ]);
 let timer;await Promise.race([work,new Promise(r=>{timer=setTimeout(r,73500)})]);clearTimeout(timer);
 }finally{await ctx.close().catch(()=>{})}
 return out;
};
