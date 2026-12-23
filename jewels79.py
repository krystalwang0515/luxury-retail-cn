"""First-party retail card extraction. Mall and image-only signals stay distinct."""
import html
import re
import json
from urllib.parse import urljoin, quote, unquote
from extra_adapters import _CITIES, _clean, _cityslug, parse_graff, parse_vca

_TAI='https://cms.taikoohui.com/zh-cn/shopping/?letter='
_HL='https://www.hanglung.com/zh-cn/properties/mainland-properties/shanghai/grand-gateway-66'
_LP='https://www.lphj.com/index.php?a=lists&c=index&catid={}&m=content'
_DB='https://www.debeers.com.cn/on/demandware.store/Sites-DeBeersChina-Site/zh_CN/Stores-ShowOnMap'
_MK='https://www.mikimotoamerica.com/us_en/storelocator'
SOURCES={
 '宝格丽':['https://www.bulgari.cn/store-locator',_TAI+'B',_HL],
 '蒂芙尼':['https://www.tiffany.com.au/jewelry-stores/store-list/mainland-china/','https://www.tiffany.com/stores/en/mainland-china',_HL],
 '戴比尔斯':[_DB],
 '宝诗龙':['https://www.boucheron.com/ja_jp/all-stores','https://www.boucheron.cn/cn_zh/boutiques'],
 '老铺黄金':[_LP.format(12)],
 '斐登':['https://www.fred.com/cn/zh_CN/%E9%97%A8%E5%BA%97%E5%88%97%E8%A1%A8/',_TAI+'F'],
 '宝曼兰朵':['https://www.pomellato.cn/store-locator'],
 '御木本':[_MK,'https://cdg.mikimoto.com/sc/stores.html'],
 '格拉夫':['https://www.graff.com/sg-zh/store-list/','https://www.graff.com/store-list/','https://www.graff.com/sg-zh/storedetail/shanghai-peninsula'],
 '梵克雅宝':['https://www.vancleefarpels.com/us/en/store-locator-results-page.html','https://www.vancleefarpels.cn/cn/zh/store-boutique-list.html',_TAI+'V']
}
_EXCL=re.compile('香港(?![中东西]?路)|澳门|澳門|臺灣|台湾|台北|台中|快闪|临时|香氛|香水|眼镜|美妆|维修中心|pop.up|temporary|hong kong|macau|macao|taiwan|taipei',re.I)
_CITIES_CN=set(_CITIES.values())|{'洛阳','惠州','烟台','南通','石家庄','嘉兴','银川','廊坊','兰州','乌鲁木齐','海口','徐州','泉州','唐山','佛山','珠海'}
# Secondary business directory. Never feed these records to official directory diffs.
_BACKUP={
 '御木本':('shenzhen/r-mikimoto-后海-r9974907','深圳','深圳湾万象城','MIKIMOTO'),
 '老铺黄金':('guangzhou/r-老铺黄金-天河路-体育中心-r10092652','广州','太古汇','老铺黄金'),
 '梵克雅宝':('guangzhou/r-van-cleef-arpels-天河路-体育中心-r10092901','广州','太古汇','Van Cleef & Arpels'),
 '宝曼兰朵':('guangzhou/r-宝曼兰朵-天河路-体育中心-r10093000','广州','太古汇','宝曼兰朵'),
 '格拉夫':('shenzhen/r-graff-后海-r9974886','深圳','深圳湾万象城','GRAFF')
}
for _brand,(_path,*_) in _BACKUP.items():
    SOURCES[_brand].append('https://tw.openrice.com/zh-cn/'+quote(_path))

def _industry(brand,raw,url):
    if brand not in _BACKUP or url!=SOURCES[brand][-1]:return []
    _,city,project,alias=_BACKUP[brand]
    if re.search('已结业|已結業|暂停营业|永久停业|已搬迁|已闭店',raw):return []
    for text in re.findall(r'<script[^>]*application/ld\+json[^>]*>(.*?)</script>',raw,re.S):
        try:data=json.loads(text)
        except ValueError:continue
        if not isinstance(data,dict) or data.get('@type')!='Store':continue
        addr=data.get('address') or {}
        title=data.get('name') or ''
        if not isinstance(addr,dict):continue
        loc=addr.get('streetAddress') or ''
        if addr.get('addressCountry')!='CN' or addr.get('addressRegion')!=city:continue
        if project not in loc or not re.search(r'\d+[\w-]*号铺',loc):continue
        if not re.fullmatch(re.escape(alias)+r'(?:\s*\('+re.escape(project)+r'\))?',title,re.I):continue
        return [dict(channel='行业',city=city,name=title,address=loc,url=url)]
    return []

def _city(v):
    label=unquote(_clean(v or '')).replace('Shenzen','Shenzhen').replace('Xi-an','Xian')
    if _EXCL.search(label):return ''
    return next((c for c in sorted(_CITIES_CN,key=len,reverse=True) if c in label),'') or _cityslug(label)

def post(brand):
    if brand=='御木本':
        return [(_MK+'/index/store/',dict(storename='',countryid='CN',state='',countrytext='China, Mainland',city='',cityname='',zipcode=''))]
    return []

def follow(brand,raw,url):
    if brand!='老铺黄金' or url!=_LP.format(12):return []
    return list(dict.fromkeys(_LP.format(n) for n,t in re.findall(r'catid=(\d+)">([^<]+)</a>',raw) if n!='12' and t in _CITIES_CN))

def parse(brand,raw,url):
    if url.startswith('https://tw.openrice.com/'):return _industry(brand,raw,url)
    raw=re.sub(r'<!--.*?-->',' ',raw,flags=re.S)
    rows={}
    def add(name,city,address='',target=None,**flags):
        if not name or not city:return
        n,c,a=map(_clean,(name,city,address or ''))
        if _EXCL.search(n+' '+c):return
        path=urljoin(url,html.unescape(target or url))
        if not n or not c or not path.startswith('https://'):return
        rows[c,n,path]=dict(name=n,city=c,address=a,url=path,**flags)
    if url.startswith(_TAI):
        for block in raw.split('shop__name">')[1:]:
            label=_clean(block.split('</div>')[0])
            unit=re.search(r'shop__location">\s*([^<]+)',block)
            link=re.search(r'href="(/zh-cn/shopping/[^"/]+/)"',block)
            if unit and link and label.lower() in {'fred','斐登','bvlgari','宝格丽','van cleef & arpels'} and label.lower() in {'斐登':('fred','斐登'),'梵克雅宝':('van cleef & arpels',),'宝格丽':('bvlgari','宝格丽')}.get(brand,()):
                add(label+' 广州太古汇','广州','广州太古汇 '+unit[1].strip(),link[1],channel='商场',mall='广州太古汇')
    elif url==_HL:
        if any(brand in t and '上海港汇恒隆广场坐落于' in t for t in re.findall('<div[^>]*>([^<]*上海港汇恒隆广场[^<]*)</div>',raw)):
            add(brand+' 上海港汇恒隆广场','上海','上海港汇恒隆广场',channel='商场',mall='上海港汇恒隆广场')
    elif brand=='老铺黄金':
        meta=re.search(r'<title>\s*([^\s<]+)\s*-\s*老铺黄金',raw)
        if not meta or meta[1] not in _CITIES_CN:return []
        c=meta[1]
        block=raw.partition('<ul class="shop-list-new">')[2].partition('</ul>')[0]
        for image in re.findall(r'<img[^>]*src="https?://www\.lphj\.com(/uploadfile/[\w./-]+)"',block):
            add('老铺黄金 '+c+' 门店地址图卡 '+image.rsplit('/',1)[-1].split('.')[0],c,'','https://www.lphj.com'+image,channel='图卡')
    elif brand=='戴比尔斯':
        if raw.lstrip().startswith('{'):
            for r in json.loads(raw).get('allStoresByRegion',[]):
                c=_city(r.get('city')) or _city(r.get('name'))
                if c and re.fullmatch('[0-9]+',str(r.get('ID'))):
                    add(r.get('name'),c,r.get('address1'),'/zh-cn/store/details?storeId='+str(r['ID']))
    elif brand=='宝曼兰朵':
        for n,a in re.findall(r'class="store-list-t1">\s*([^<]+)</div>\s*<div[^>]*class="store-list-t2">\s*([^<]+)',raw):
            add(n,_city(a) or _city(n),a)
        if raw.lstrip().startswith('{'):
            for r in json.loads(raw).get('data',{}).get('list',[]):
                if r.get('type')=='directly':add(r.get('name'),_city(r.get('city')),r.get('address'))
    elif brand=='宝诗龙':
        for b in re.findall(r'<li class="store-item[^>]*>(.*?)</li>',raw,re.S):
            if 'gmap-marker-white.png' not in b:continue
            u=re.search('href="(https://www.boucheron.com/[^"]+/urlKey/[^"]+)"',b)
            fields=re.findall(r'<p[^>]*>([^<]+)</p>',b)
            if len(fields)>=2 and u:add(fields[-1],_city(fields[0]),fields[-1],u[1])
        for title,addr in re.findall(r'<h3[^>]*>\s*<strong>(boucheron [^<]+店)</strong></h3>.{0,220}?<p[^>]*>([^<]+)</p>',raw,re.I|re.S):
            add(title,_city(title),addr)
    elif brand=='格拉夫' and '/storedetail/' in url:
        name=re.search(r'<title>\s*([^<|]+珠宝店)',raw)
        description=_clean(' '.join(re.findall(r'class="b-store__details-line">([^<]+)',raw)))
        if name and description and _city(name[1]) in description:
            add(name[1],_city(name[1]),description,channel='官网店页')
    elif brand=='格拉夫':
        return parse_graff(raw) if '/us-en/store-detail/' not in raw else _graff_us(raw)
    elif brand=='梵克雅宝':
        for href,label in re.findall(r'data-store-closed="false"[^>]*>\s*<a href="(/us/en/boutique-detailed-page/[^"]+)" aria-label="([^"]+)"',raw):
            c=_city(href.rsplit('/',1)[1])
            if c:add(label,c,label,href)
        if not rows and 'vancleefarpels.cn' in url:return parse_vca(raw)
    elif brand=='蒂芙尼':
        for href in re.findall(r'href="([^"]*(?:/jewelry-stores/|/stores/en/mainland-china/)[^"?#]+)"',raw,re.I):
            slug=href.rstrip('/').split('/')[-1]
            c=_city(slug)
            if c and len(slug.split('-'))>1:
                label=re.sub(r'-\d+$','',slug).replace('-',' ')
                add('Tiffany '+label,c,label,href)
    elif brand=='宝格丽':
        text=' '.join(_clean(re.sub(r'<(script|style)[^>]*>.*?</\1>',' ',raw,flags=re.S|re.I)).split())
        for title,after in re.findall(r'(宝格丽[^\s<>]{3,32}(?:精品店|专卖店))\s+(.{1,105})',text):
            c=_city(title)
            if c and c in after and '专业腕表' not in title:
                add(title,c,re.split(r'联系方式|预约|营业时间|联系电话|宝格丽',after)[0][:75])
    elif brand=='斐登':
        for b in re.split(r'<(?:li|div)[^>]*class="[^"]*(?:store-item|store-list-item|store-details|store-info|store-card|store-result)\b[^"]*"',raw)[1:]:
            u=re.search(r'href="([^"]*/storedetails/[^"]*storeID=\d+)"',b,re.I)
            text=_clean(b[:2500])
            c=_city(text[:75])
            if c and u and re.search('斐登|fred',text[:80],re.I):add(text[:55],c,text[:130],u[1])
    elif brand=='御木本' and 'cdg.mikimoto.com' in url:
        for n,a in re.findall(r'class="shop-name">([^<]+)</div>\s*<div class="shop-detail">\s*<p>(.*?)</p>',raw,re.S):
            if 'China' in a and 'MIKIMOTO' in n:add(n,_city(n),a,channel='官网店页')
    elif brand=='御木本':
        text=re.sub(r'<(?:script|style)\b[^>]*>.*?</(?:script|style)>',' ',raw,flags=re.S|re.I)
        for b in re.split(r'<(?:li|h[2345])\b|<div[^>]+class="[^"]*(?:store-item|store-title|store_name|store-name|store-info)\b',text,flags=re.I)[1:]:
            t=_clean(b.partition('>')[2])[:350]
            c=_city(t[:125])
            if c and re.search(r'MIKIMOTO|御木本',t[:100],re.I) and re.search(r'路|商场|广场|店|shop|unit|road|plaza|mall|mixc|store|boutique|skp',t,re.I):add(t[:65],c,t[:180],_MK)
    return list(rows.values())

def _graff_us(raw):
    out=[]
    for b in raw.split('class="b-store__country')[1:]:
        if not re.match(r'[^>]*>\s*China\s*</div>',b):continue
        name=re.search('class="b-store__title[^"]*">\\s*([^<]+)',b)
        u=re.search('href="(https://www.graff.com/us-en/store-detail/[^"]+)"',b)
        if name and u and _city(name[1]):out.append(dict(name=_clean(name[1]),city=_city(name[1]),address=_clean(name[1]),url=u[1]))
    return out
