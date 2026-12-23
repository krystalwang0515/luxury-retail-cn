// Read only visible public store listings. Each unsuccessful page is isolated.
const directories = [
  ['宝曼兰朵', 'https://www.pomellato.cn/store-locator', '.store-list-t1'],
  ['宝诗龙', 'https://www.boucheron.com/ja_jp/all-stores', '.store-item a[href*="shanghai"]'],
  ['格拉夫', 'https://www.graff.com/sg-zh/store-list/', '.b-store__country'],
  ['梵克雅宝', 'https://www.vancleefarpels.com/us/en/store-locator-results-page.html', '[data-store-id] a[href*="shanghai"]'],
  ['御木本', 'https://www.mikimotoamerica.com/us_en/storelocator', '#store_list'],
  ['宝格丽', 'https://www.bulgari.cn/store-locator', 'body'],
  ['斐登', 'https://www.fred.com/cn/zh_CN/%E9%97%A8%E5%BA%97%E5%88%97%E8%A1%A8/', 'a[href*="storeID="]'],
  ['蒂芙尼', 'https://www.tiffany.com.au/jewelry-stores/store-list/mainland-china/', 'a[href*="shanghai"]']
];
async function collect(browser) {
  const result={},jobs=directories.slice();
  async function worker() {
    while(jobs.length){
      const [brand,url,sel]=jobs.shift();
      let p;
      try {
        p=await browser.newPage();
        const resp=await p.goto(url,{waitUntil:'domcontentloaded',timeout:15000});
        if(!resp?.ok()) continue;
        if(brand==='御木本'){
          await p.locator('#country').selectOption('CN',{timeout:3000});
          const data=p.waitForResponse(r=>r.url().endsWith('/storelocator/index/store/')&&r.ok(),{timeout:8500}).catch(()=>null);
          await p.locator('#search_area').click({timeout:3000});
          const response=await data;
          if (response) result[brand]=await response.text();
          continue;
        }
        await p.locator(sel).first().waitFor({state:'attached',timeout:7500});
        if (brand==='宝格丽') await p.getByText(/宝格丽上海.*精品店/).first().waitFor({state:'attached',timeout:5500});
        result[brand]=await p.content();
      }catch(e){console.log('Jewelry locator unavailable',brand,e.name)}
      finally{if(p)await p.close().catch(()=>{});}
    }
  }
  await Promise.all([worker(),worker(),worker(),worker()]);
  return result;
}
module.exports={collect};
