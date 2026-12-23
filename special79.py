"""Official boutique locators plus explicitly separated landlord evidence."""
import html
import json
import re
from urllib.parse import quote

SC,JC,RI,AM,CH,TF,MM,RV,CL,OM = '夏帕瑞丽 周仰杰 日默瓦 亚历山大·麦昆 蔻依 汤姆·福特 梅森马吉拉 罗杰·维维亚 克里斯提·鲁布托 欧米茄'.split()
_AM='https://www.alexandermcqueen.cn/rest/default/V2/offline/storeList'
_CH='https://www.chloe.cn/api/graphql/getStoreLocationsGql?query='+quote('{shop{queryStoreLocations{storeCode storeType locationName address provinceName cityName areaName}}}')
_TF='https://www.tomfordfashion.com/on/demandware.store/Sites-tomford-Site/en_US/Stores-FindStores?showMap=false&countryCode=CN'
# The locator is bounded by radius even if called with a country code.
_CENTRES=['31.22222,121.45806','39.9075,116.39723','30.66667,104.06667','22.54554,114.0683','34.25833,108.92861','30.58333,114.26667','41.79222,123.43278','28.19874,112.97087','18.25435,109.50947','24.47979,118.08187','36.067,120.383','25.039,102.718']
SOURCES={
 SC:['https://schiaparelli.com/en/pages/toutes-nos-boutiques','https://schiaparelli.com/pages/toutes-nos-boutiques'],
 JC:['https://www.jimmychoo.cn/store_location.html'],
 AM:[_AM],CH:[_CH],
 TF:[base+'&lat='+point.replace(',','&long=')+'&radius=300' for base in (_TF,_TF.replace('fashion.com','fashion.ca').replace('en_US','en_CA')) for point in _CENTRES]+['https://sh.thebicestercollection.cn/brands/tom-ford'],
 RV:['https://www.rogervivier.cn/cn-zh/boutique/','https://www.florentiavillage.com/jingjin/brands'],
 OM:['https://www.omegawatches.cn/stores/zh','https://www.omegawatches.com/en-us/store'],
 RI:['https://www.rimowa.com/cn/zh/storelocator','https://www.taikooli-chengdu.com/zh-cn/shopping/rimowa/','https://cms.taikoohui.com/en/shopping/?letter=R'],
 MM:['https://www.maisonmargiela.com/en-us/stores/maison-margiela-shanghai-reel','https://sh.thebicestercollection.cn/brands/maison-margiela','https://www.florentiavillage.com/chengdu/brands','https://cms.taikoohui.com/en/shopping/?letter=M'],
 CL:['https://apac.christianlouboutin.com/au_en/storelocator.html','https://sz.thebicestercollection.cn/en/brands/christian-louboutin-luboting','https://www.florentiavillage.com/jingjin/brands'],
}
MALL_PAGES={
 SOURCES[TF][-1]:('上海','比斯特上海购物村','Tom Ford'),
 SOURCES[RI][1]:('成都','成都太古里','RIMOWA'),
 SOURCES[RI][2]:('广州','广州太古汇','RIMOWA'),
 SOURCES[MM][1]:('上海','比斯特上海购物村','Maison Margiela'),
 SOURCES[MM][2]:('成都','成都佛罗伦萨小镇','Maison Margiela'),
 SOURCES[MM][3]:('广州','广州太古汇','Maison Margiela'),
 SOURCES[CL][1]:('苏州','比斯特苏州购物村','Christian Louboutin'),
 SOURCES[CL][2]:('天津','天津佛罗伦萨小镇','Christian Louboutin'),
}

def post_request(brand,url):
    if brand==AM and url==_AM:
        return '{"isAppointment":false,"regionAndDistrict":true}'
    return None

def _clean(s):
    return ' '.join(html.unescape(re.sub('<[^>]+>',' ',s or '')).split())

def _mall(brand,s,url):
    if url not in SOURCES[brand]:return []
    c,m,b=MALL_PAGES[url]
    if brand==RV:b='Roger Vivier'
    if 'taikooli-chengdu' in url:
        t=_clean(s)
        if '成都太古里' not in t or '日默瓦' not in t or b not in t:return []
        match=re.search(r'店铺信息\s*位置[：:]\s*([\w-]+)\s*营业时间',t)
    elif 'cms.taikoohui' in url:
        match=re.search(r'shop__name">\s*('+re.escape(b)+r')\s*</div>[^>]{1,400}>\s*<div[^>]+shop__location">\s*([^<]+)',s,re.I)
    elif 'thebicestercollection' in url:
        match=re.search(r'<title>('+re.escape(b)+r'[^<]*?折扣店[^<]*?'+m+r')</title>',s,re.I)
    else:
        match=re.search(r'"name":"('+re.escape(b)+r'[^"]*)".{0,750}?"store_location":"([^"]+)"',s.replace('\\"','"'),re.I)
        if ('京津' if c=='天津' else c)+'佛罗伦萨小镇' not in s:return []
    if not match:return []
    unit='' if 'thebicestercollection' in url else _clean(match.groups()[-1])
    return [dict(name=b+' · '+m,city=c,address=(m+' '+unit).strip(),url=url,channel='商场',mall=m)]

_MAINLAND_CITIES=re.compile(r"\b(?:Bei[ -]?jing|Shang[ -]?hai|Guangzhou|Shenzhen|Chengdu|Hangzhou|Nanjing|Chongqing|Wuhan|Xi[’']?an|Sanya|Tianjin|Changsha|Shenyang|Ningbo|Qingdao|Xiamen|Suzhou|Wuxi|Haikou|Dalian|Jinan|Zhengzhou|Kunming)\b|北京|上海|广州|深圳|成都|杭州|南京|重庆|武汉|西安|三亚|天津|长沙|沈阳|宁波|青岛|厦门|苏州|无锡|海口|大连|济南|郑州|昆明",re.I)

def confirmed_empty(brand,raw,url):
    """Check a populated global boutique list, not an empty response."""
    if brand!=SC or url not in SOURCES[SC]:return False
    s=_clean(raw)
    return (('All our boutiques' in s or 'Toutes nos boutiques' in s)
            and ('London' in s or 'Londres' in s)
            and all(x in s for x in ('Paris','Hong Kong','New York','Dubai'))
            and raw.lower().count('mailto:salons-')>=6
            and not _MAINLAND_CITIES.search(s)
            and not re.search(r'\b(?:China|Chine|Pékin|Pekin|Mainland|PRC)\b|\+86|中国大陆|中国内地',s,re.I))


def _json(s):
    try:return json.loads(s)
    except (TypeError,ValueError):return {}

def _structured(raw):
    for tag in re.findall(r'<script\b[^>]*application/ld\+json[^>]*>(.*?)</script>',raw,re.S|re.I):
        value=_json(tag)
        stack=[value]
        while stack:
            v=stack.pop()
            if isinstance(v,list):stack.extend(v)
            if not isinstance(v,dict):continue
            stack.extend(v.values())
            if 'address' in v and 'name' in v and re.search(r'Store|Boutique|LocalBusiness',str(v.get('@type','')),re.I):yield v

def parse(brand,raw,url):
    out=[]
    def add(n,c,a,u):
        n,c,a=map(_clean,(n,c,a))
        if not n or not c or (not a and brand!=OM):return
        if re.search(r'香港|澳门|澳門|台灣|台湾|Hong Kong|Macao|Macau|Taiwan',c,re.I):return
        if re.search(r'(?i)\bpop[ -]?up\b|\bMM6\b|TEMP$|美妆|快闪|限时|临时|香水专柜|美容专柜',n):return
        out.append(dict(name=n,city=c.removesuffix('市'),address=a,url=u))
    if not raw or brand not in SOURCES:return []
    if url in MALL_PAGES:return _mall(brand,raw,url)
    if brand==SC:
        for contact in re.findall(r'<p>([^<]*(?:<br\s*/?>[^<]*)+)</p>\s*<p>\s*\+86(?:\D|$)',raw,re.I):
            a=_clean(contact)
            m=_MAINLAND_CITIES.search(a)
            if m:add('Schiaparelli '+m[0],m[0],a,url)
    elif brand==OM:
        if raw.lstrip().startswith('{'):
            for v in _json(raw).get('omegaChina',[]):
                if re.fullmatch(r'https://www[.]omegawatches[.]cn/store/storedetails/[A-Za-z0-9]+',v.get('url','')):
                    add(v.get('name'),v.get('city'),v.get('address'),v['url'])
            return out
        decoder=json.JSONDecoder()
        for hit in re.finditer(r'"[A-Za-z0-9]+":(?=\{"name":"[^"]+","company":)',raw):
            try:v=decoder.raw_decode(raw,hit.end())[0]
            except ValueError:continue
            # Future contract/closure dates do not mean the location has already closed.
            if v.get('countryCode')!='CN' or not v.get('is_boutique') or not v.get('is_watch_reseller'):continue
            if not re.fullmatch('[A-Za-z0-9]+',str(v.get('id',''))):continue
            add(v['name'],v['cityName'],v.get('adrOnly') or v.get('adr'),'https://www.omegawatches.com/en-us/store/storedetails/'+v['id'])
    elif brand in (MM,RI,CL):
        for x in _structured(raw):
            a=x['address']
            if not isinstance(a,dict):continue
            country=a.get('addressCountry')
            if isinstance(country,dict):country=country.get('name')
            if country not in ('CN','China','中国','Mainland China'):continue
            add(x.get('name'),a.get('addressLocality'),a.get('streetAddress'),url)
    else:
        obj=_json(raw)
        if not isinstance(obj,dict):return []
        data=obj.get('data') or {}
        if not isinstance(data,dict):return []
        if brand==AM:
            for x in data.get('stores') or []:
                if x.get('status')!='ACTIVE' or x.get('country')!='China' or '特别行政' in x.get('regionCn',''):continue
                add(x.get('name'),x.get('cityCn'),x.get('address'),'https://www.alexandermcqueen.cn/store-locator')
        elif brand==CH:
            for x in (data.get('shop') or {}).get('queryStoreLocations') or []:
                if x.get('storeType')!='OFFLINE':continue
                add(x.get('locationName'),x.get('cityName'),x.get('address'),'https://www.chloe.cn/boutiques/')
        elif brand==TF:
            for x in (obj.get('stores') or {}).get('stores') or []:
                if x.get('countryCode')!='CN':continue
                add(x.get('name'),x.get('city'),x.get('address1'),'https://www.tomfordfashion.com/en_US/stores')
        elif brand==RV:
            for x in (data.get('results') or {}).get('features') or []:
                v=x.get('properties') or {}
                if v.get('otm_dataset')!='rogervivier' or v.get('CountryCode')!='CN' or str(v.get('otm_visible')).lower()=='false':continue
                add(v.get('Name'),v.get('City'),v.get('Address'),SOURCES[RV][0])
        elif brand==JC:
            for country in data.get('items') or []:
                if country.get('name')!='中国':continue
                for province in country.get('children') or []:
                    for city in province.get('children') or []:
                        for district in city.get('children') or []:
                            for shop in district.get('children') or []:
                                a=shop.get('name')
                                if a:add('Jimmy Choo · '+a,city.get('name'),a,SOURCES[JC][0])
    return list({(r['city'],r['name'],r['address']):r for r in out}.values())
