"""Public store locators, brand indexes, and separately identified mall sources."""
import html
import json
import re
from urllib.parse import urlsplit, unquote, urljoin
from extra_adapters import _CITIES

SOURCES={
 '芬迪':['https://www.fendi.com/us-en/store-locator/china-mainland'],
 '葆蝶家':['https://www.bottegaveneta.cn/store-locator','https://www.taikoohui.com/en/shopping/?letter=B'],
 '博柏利':['https://stores.burberry.com/en/site-map/cn','https://stores.burberry.com/sitemap.xml'],
 '圣罗兰':['https://www.ysl.cn/store-locator','https://www.ysl.cn/sitemap/store.xml'],
 '巴黎世家':['https://www.balenciaga.cn/store-locator','https://www.balenciaga.cn/stores/284.html'],
 '诺悠翩雅':['https://de.loropiana.com/en/stores','https://www.taikoohui.com/en/shopping/?letter=L'],
 '思琳':['https://stores.celine.com/sitemap.xml.2','https://www.taikoohui.com/en/shopping/?letter=C'],
 '盟可睐':['https://www.moncler.cn/storelocator/china'],
 '布内罗古奇拉利':['https://shop.brunellocucinelli.com/en-sa/findboutiques?countryCode=CN','https://sh.thebicestercollection.cn/brands/brunello-cucinelli'],
 '吉尔·桑德':['https://www.jilsander.com/zh-cn/stores','https://sh.thebicestercollection.cn/brands/jil-sander','https://sz.thebicestercollection.cn/brands/jil-sander'],
}
CITIES={**_CITIES,'urumqi':'乌鲁木齐','lanzhou':'兰州','langfang':'廊坊','yantai':'烟台','jiaxing':'嘉兴','taizhou':'台州','xuzhou':'徐州','wanning':'万宁','wenzhou':'温州','dongguan':'东莞','foshan':'佛山','nanjin':'南京','zhuhai':'珠海','xining':'西宁','tangshan':'唐山'}
EXCLUDE=re.compile(r'台湾|台灣|台北|台中|台南|高雄|澳门|澳門|香港(?![中东西]?路)|hong[ -]?kong|macau|macao|taiwan|taipei|taichung|kaohsiung|快闪|限时|美妆|临时|贵宾室|沙龙|pop[\s_-]*up|temporary|lounge|cafe|café|eyewear|restaurant|beauty|perfume|permanently closed',re.I)

def clean(s):
 return ' '.join(html.unescape(re.sub(r'<[^>]+>',' ',s)).split())
def cityof(s):
 hits=[(s.find(c),c) for c in CITIES.values() if c in s]
 if hits:return min(hits)[1]
 for k,c in CITIES.items():
  if re.search(r'(?<![a-z])'+k+r'(?![a-z])',s.lower().replace("'",'')):return c
 return ''
def follow(brand,raw,url):
 if brand!='诺悠翩雅' or not raw or url!=SOURCES[brand][0]:return []
 paths=re.findall(r'href=["\'](?:https://de\.loropiana\.com)?(/en/stores-china-china-[a-z-]+)["\']',raw,re.I)
 return list(dict.fromkeys(urljoin(url,x) for x in paths if cityof(x)))[:28]

def parse(brand,raw,url):
 if not raw or brand not in SOURCES:return []
 if url not in SOURCES[brand] and not (brand=='诺悠翩雅' and re.fullmatch('https://de[.]loropiana[.]com/en/stores-china-china-[a-z-]+',url)):return []

 rows={}
 host=urlsplit(url).hostname
 def add(name,address='',city='',link=url,channel='',mall=''):
  name,address=clean(name),clean(address)
  if EXCLUDE.search(name+' '+address+' '+city) or not name:return
  city=city or cityof(name) or cityof(address)
  if not city or urlsplit(link).hostname!=host or not link.startswith('https://'):return
  row=dict(name=name,address=address,city=city,url=link)
  if channel:row['channel']=channel
  if mall:row['mall']=mall
  rows[(city,name,link,address)]=row
 if host=='www.taikoohui.com':
  target={'葆蝶家':'bottega veneta','诺悠翩雅':'loro piana','思琳':'celine'}.get(brand)
  for title,unit in re.findall(r'shop__name">\s*([^<]+)</div>.{0,320}?shop__location">\s*([^<]+)</div>',raw,re.S):
   if clean(title).lower()==target and clean(unit):add(clean(title)+' 广州太古汇','广州太古汇 '+clean(unit),'广州',url,'商场','广州太古汇')
 elif host in ('sh.thebicestercollection.cn','sz.thebicestercollection.cn'):
  city='上海' if host.startswith('sh.') else '苏州'
  mall='比斯特'+city+'购物村'
  title=re.search('<title>([^<]+)</title>',raw)
  target={'布内罗古奇拉利':'brunello cucinelli','吉尔·桑德':'jil sander'}.get(brand)
  if title and target and target in title[1].lower() and mall in title[1] and '店铺位置' in raw:
   add(title[1][:len(target)]+' '+mall,mall,city,url,'商场',mall)
 elif brand=='芬迪':
  for block in raw.split('class="Teaser-titleLink"')[1:]:
   link=re.search(r'href="([^"]+)"',block)
   name=re.search(r'Teaser-titleName">([^<]+)',block)
   addr=re.search(r'<address[^>]*>(.*?)</address>',block,re.S)
   if link and name and addr and 'China Mainland' in addr[1]:add(name[1],addr[1],link=urljoin(url,html.unescape(link[1])))
 elif brand=='葆蝶家':
  for name,addr in re.findall(r'__storeItem">\s*<div>\d+\s*([^<]+)</div>\s*<div>([^<]+)</div>',raw):add(name,addr)
 elif brand=='巴黎世家' and '/stores/' in url:
  data=re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>',raw,re.S)
  if data:
   try:
    store=json.loads(data[1])['props']['pageProps']['storeDetail']
    if store.get('country')=='China' and store.get('name') and store.get('address'):add(store['name'],store['address'])
   except (KeyError,ValueError,TypeError,AttributeError):pass
 elif brand=='巴黎世家':
  for name,addr in re.findall(r'__storeInfo">([^<]+)<br\s*/?>\s*<div[^>]+__address">([^<]+)',raw):add(name,addr)
 elif brand=='盟可睐':
  for name,addr in re.findall(r'<h6[^>]*>(Moncler [^<]+)</h6>\s*<div[^>]*>\s*<p[^>]*>([^<]+)',raw,re.I):add(name,addr)
 elif brand=='圣罗兰':
  if 'sitemap/' in url:
   for u,slug in re.findall(r'<loc>(https://www\.ysl\.cn/stores/([^<]+)\.html)</loc>',raw):
    if cityof(slug):add(slug.replace('-',' '),link=u,channel='索引')
  else:
   for name in re.findall(r'__name">\d+\.\s*([^<]+)</div>',raw):add(name)
 elif brand in ('博柏利','思琳'):
  if brand=='博柏利':
   for town,path,name in re.findall(r'<a[^>]+class="sitemap-region[^"]*"[^>]*>([^<]*)</a>- <a[^>]+href="(/en/cn/[^"]+)">([^<]+)',raw):
    city=CITIES.get(town.lower().replace(' ','').removesuffix('shi')) or cityof(name)
    if city:add('Burberry '+name,name,city,urljoin(url,path))
   links=re.findall(r'<loc>(https://stores\.burberry\.com/en/cn/[^<]+)</loc>',raw)
  else:
   links=re.findall(r'href="(https://stores\.celine\.com/en_us/[^"]+)"',raw)
  for u in sorted(set(links)):
   path=unquote(urlsplit(u).path).strip('/').split('/')
   if len(path)!=4 or path[0] not in ('en_us','en'):continue
   city=CITIES.get(path[2].replace('-','').removesuffix('shi'),'') or CITIES.get(path[2].replace('-',''),'') or (cityof(path[3]) if brand=='博柏利' else '')
   if not city:continue
   label=path[3].replace('-',' ')
   add(brand+' '+city+' '+label,label,city,u,'索引')
 elif brand=='诺悠翩雅':
  if '/stores-china-china-' in url:
   for block in re.split('<h2[^>]*>',raw)[1:]:
    head=re.search(r'(.{1,225}?)</h2>.{0,500}?<h3[^>]*>(.{1,500}?)</h3>',block,re.I|re.S)
    if head and re.search('China',head[2],re.I) and cityof(head[1])==cityof(url):add(head[1],head[2])
 elif brand in ('布内罗古奇拉利','吉尔·桑德'):
  if brand=='布内罗古奇拉利':
   for block in re.split('<h3[^>]*>',raw)[1:]:
    title,sep,content=block.partition('</h3>')
    if not sep or not cityof(clean(title)):continue
    address=re.search(r'<a[^>]*(?:maps|google)[^>]*>(.{4,800}?)</a>',content,re.I|re.S)
    if address and '+86' in clean(content):add(title,address[1])
   if rows:return list(rows.values())
  for a in re.findall(r'<a[^>]*href="([^"]*(?:boutique|stores?/)[^"]+)"',raw,re.I):
   slug=unquote(a.split('?')[0].rstrip('/').split('/')[-1])
   if cityof(slug) and '-' in slug:add(slug.replace('-',' '),link=urljoin(url,a),channel='索引')
 return list(rows.values())

