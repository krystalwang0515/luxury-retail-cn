// Read public locator responses in their ordinary first-party page contexts.
// Do not retain signed request URLs or contact details.
const targets=[
 ['欧米茄','https://www.omegawatches.cn/stores/zh'],
 ['周仰杰','https://www.jimmychoo.cn/store_location.html','api-sa.jimmychoo.cn','/sapi/store/get_city'],
 ['罗杰·维维亚','https://www.rogervivier.cn/cn-zh/boutique/','api.onthemap.io','/server/v1/api/location'],
 ['蔻依','https://www.chloe.cn/boutiques/','www.chloe.cn','/api/graphql/getStoreLocationsGql']
];
async function read(browser,[name,url,host,end]){
 const page=await browser.newPage({locale:'zh-CN'});
 try{
  await page.route('**/*',r=>['image','media','font'].includes(r.request().resourceType())?r.abort():r.continue());
  if(name==='欧米茄'){
   await page.goto(url,{waitUntil:'domcontentloaded',timeout:30000});
   const cards=page.locator('a[href*="/store/storedetails/"]');
   await cards.first().waitFor({state:'attached',timeout:22000});
   const items=await cards.evaluateAll(anchors=>anchors.map(a=>{
    const text=(a.closest('li,article')||a.parentElement.parentElement).innerText.split('\n').map(s=>s.trim()).filter(Boolean);
    if(text.length<5||text[4]!=='中国')return null;
    return {url:a.href,name:text[0],address:text[2],city:text[3].split(/\s+/).pop()};
   }).filter(Boolean));
   if(items.length>0)return [name,JSON.stringify({omegaChina:items})];
   return null;
  }
  const response=page.waitForResponse(r=>{
    const u=new URL(r.url());
    return u.protocol==='https:' && u.hostname===host && u.pathname.endsWith(end) && r.status()===200;
  },{timeout:47000}).catch(()=>null);
  await page.goto(url,{waitUntil:'domcontentloaded',timeout:32000});
  const r=await response;
  if(!r)return null;
  const data=await r.json();
  if(name==='罗杰·维维亚'){
    const features=data?.data?.results?.features;
    if(!Array.isArray(features))return null;
    const clean=features.map(({properties:{Name,Address,City,CountryCode,otm_dataset,otm_visible}})=>({properties:{Name,Address,City,CountryCode,otm_dataset,otm_visible}}));
    return [name,JSON.stringify({data:{results:{features:clean}}})];
  }
  if(name==='蔻依'){
   const shops=data?.data?.shop?.queryStoreLocations;
   if(!Array.isArray(shops))return null;
   const rows=shops.map(({storeCode,storeType,locationName,address,cityName})=>({storeCode,storeType,locationName,address,cityName}));
   return [name,JSON.stringify({data:{shop:{queryStoreLocations:rows}}})];
  }
  if(name==='周仰杰'&&Array.isArray(data?.data?.items))return [name,JSON.stringify({data:{items:data.data.items}})];
  return null;
 }finally{await page.close().catch(()=>{});}
}
async function collect(browser){
 const result=await Promise.allSettled(targets.map(t=>read(browser,t)));
 return Object.fromEntries(result.map(r=>r.value).filter(Boolean));
}
module.exports={collect};
