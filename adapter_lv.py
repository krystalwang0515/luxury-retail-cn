"""Extract physical mainland store cards, retaining individual shops for downstream mall matching."""
import json
import re
from html import unescape
from urllib.parse import quote, unquote, urljoin

def _text(s):
    return ' '.join(unescape(re.sub(r'<[^>]*>', ' ', s or '')).split())

def _find(p, s):
    m = re.search(p, s, re.I | re.S)
    return _text(m[1]) if m else ''

def _collect(rows):
    out, seen = [], set()
    for name, url, city, address in rows:
        name, city, address = map(_text, (name, city, address))
        url = unescape(url.strip())
        if not name or not url.startswith('https://'):
            continue
        if re.search(r'p[ou]p[-_ ]?up|temporary|\btemp\b|快闪|临时店|限时店|美妆|文化艺术空间|尊享沙龙|贵宾室|vic[- ]lounge|rong[- ]zhai|香氛专|permanently closed', name+' '+unquote(url)+' '+address, re.I):
            continue
        if re.search(r'香港|澳[门門]|[台臺][湾灣北中南]|高雄|hong ?kong|macau|macao|taiwan|taipei|taichung|kaohsiung',city,re.I):
            continue
        if (name, url, address) in seen:
            continue
        seen.add((name, url, address))
        out.append(dict(name=name, url=quote(url, safe=":/#?&=%+,.@;!$'()*~-_"), city=city, address=address))
    return out

def parse_hermes(s):
    rows = []
    for block in re.split(r'<span\b[^>]*\bid="title-[^"]+">', s)[1:]:
        link = _find(r'href="([^"]*find-store/china/[^"]+)"',block)
        if not link:
            continue
        addr = _find(r'<h-shop-address\b[^>]*>(.*?)</h-shop-address>',block)
        city = _find(r'([\w\u4e00-\u9fff]+),\s*中国内地',addr) or link.split('/china/')[1].split('/')[0]
        rows.append((block.split('<')[0],urljoin('https://www.hermes.cn/cn/zh/',link),city,addr))
    return _collect(rows)

def parse_lv(s):
    rows = []
    for url, name, addr in re.findall(r'<a\b[^>]*href="([^"]*/point-of-sale/china/[^"]+)"[^>]*>\s*<div>([^<]+)</div>\s*<div>([^<]+)</div>', s, re.I):
        addr = re.sub(r'\s*\+86[\d -]+$', '', addr)
        city = _find(r'([^,]+),\s*中国$',addr)
        rows.append((name,urljoin('https://www.louisvuitton.cn',url),city,addr))
    return _collect(rows)

def parse_versace(s):
    rows = []
    for url,name in re.findall(r'href="([^"]+)"\s+data-store-id="CN[^"]+"\s+data-store-name="([^"]+)"',s):
        path = unquote(url)
        if '/中国/' not in path:
            continue
        city, slug = path.split('/中国/',1)[1].split('/',1)
        address = re.sub(r'-CN\d+\.html$', '', re.sub(r'^[^\u4e00-\u9fff]*','',slug)).replace('-', ' ')
        if not address:
            address = re.sub(r'-CN\d+\.html$', '',slug).replace('-', ' ')
        rows.append((name,urljoin('https://www.versace.cn',url),city,address))
    return _collect(rows)

def parse_ferragamo(s):
    rows = []
    for block in re.findall(r'<article\b[^>]*rt-store-card[^>]*>(.*?)</article>',s,re.S):
        url = _find(r'''href=['"]([^'"]*/en/china/[^'"]+)''',block)
        if not url:
            continue
        name = _find(r'rt-store-card__name\b[^>]*>([^<]+)',block)
        addr = _find(r'rt-store-card__address\b[^>]*>([^<]+)',block)
        parts = addr.split(',')
        city = parts[-2] if len(parts)>1 else ''
        if city.strip() in {'Hainan', 'Guangdong', 'Sichuan', 'Liaoning'}:
            city = parts[-1]
        rows.append((name,urljoin('https://store.ferragamo.com',url),city,addr))
    return _collect(rows)

def parse_valentino(s):
    rows = []
    for b in s.split('Teaser-titleLink')[1:]:
        url = _find(r'href="([^"]*/en-us/china/[^"]+)"',b)
        if not url:
            continue
        city = _find(r'c-address-city">([^<]+)',b)
        name = _find(r'LocationName-name">([^<]+)',b)
        addr = _find(r'<address\b[^>]+>(.*?)</address>',b)
        rows.append((name,urljoin('https://boutiques.valentino.com/en-us/directory/china',url),city,addr))
    return _collect(rows)

def parse_berluti(s):
    rows=[]
    for url,b in re.findall(r'href="(/\d+-berluti-[^"]+)"\s+title="Go to store"([^<]*>.*?)</address>',s,re.S):
        name = _find(r'data-e2e-geo-divisions-item-title[^>]*>([^<]+)',b)
        addr = _find(r'data-e2e-address-street[^>]*>(.*?)</div>',b)
        city = re.sub(r'^\d+\s*','',_find(r'data-e2e-address-city[^>]*>(.*?)</div>',b))
        rows.append((name,urljoin('https://store.berluti.com/',url),city,addr))
    return _collect(rows)

def _yext(s):
    s = unquote(s)
    hit = re.search(r'"dm_directoryChildren"\s*:\s*\[',s)
    if not hit:
        return
    try:
        children = json.JSONDecoder().raw_decode(s[hit.end()-1:])[0]
    except ValueError:
        return
    for item in children:
        yield from item.get('dm_directoryChildren',[item])

def _address(a):
    return ' '.join(a.get(k) or '' for k in ('city','sublocality','line1','line2','line3'))

def parse_maxmara(s):
    rows=[]
    for x in _yext(s):
        a=x.get('address',{})
        if a.get('countryCode')=='CN' and not x.get('closed'):
            rows.append((x.get('name',''),x.get('c_pagesURL',''),a.get('city',''),_address(a)))
    return _collect(rows)

def parse_armani(s):
    rows=[]
    for x in _yext(s):
        a=x.get('address',{})
        if a.get('countryCode')=='CN' and not x.get('closed') and x.get('name','').startswith('Giorgio Armani'):
            rows.append((x.get('c_internalName',x['name']),urljoin('https://locations.armani.com/',x['slug']),a.get('city',''),_address(a)))
    return _collect(rows)

def parse_prada(s):
    body = re.search(r'id="__NUXT_DATA__"[^>]*>(.*?)</script>',s,re.S)
    if not body:
        return []
    try:
        data = json.loads(body[1])
    except ValueError:
        return []
    rows=[]
    for x in data:
        if not isinstance(x,dict) or not {'slug','address','name','closed'} <= x.keys():
            continue
        slug = data[x['slug']]
        if not isinstance(slug,str) or not slug.startswith('china-mainland/') or data[x['closed']]:
            continue
        a = {k:data[v] for k,v in data[x['address']].items() if isinstance(v,int) and v>=0}
        rows.append((data[x['name']],'https://www.prada.com/ww/en/store-locator/'+slug+'.html',a.get('city',''),_address(a)))
    return _collect(rows)

ADAPTERS = {'爱马仕':parse_hermes,'路易威登':parse_lv,'范思哲':parse_versace,'菲拉格慕':parse_ferragamo,
            '华伦天奴':parse_valentino,'伯尔鲁帝':parse_berluti,'麦丝玛拉':parse_maxmara,
            '乔治阿玛尼':parse_armani,'普拉达':parse_prada}

def parse_dg(s):
    rows=[]
    for x in _yext(s):
        url = x.get('c_pagesURL','')
        if '/china/' not in url or re.search('caff|cafe|restaurant|martini',url,re.I):
            continue
        city, _, address = url.split('/china/')[1].partition('/')
        label = address.split('/')[-1].replace('-',' ')
        rows.append((x['name']+' '+label,url,city,address.replace('-',' ')))
    return _collect(rows)

def parse_moynat(s):
    rows=[]
    for b in s.split('data-code="CN">')[1:]:
        name = _find(r'<h2[^>]*>(.*?)</h2>',b)
        addr = _find(r'store-block__address"><p>(.*?)</p>',b.replace('<br/>',''))
        city = _find(r'^(?:.{2,3}省)?(.{2,4}?)市',addr) or addr[:2]
        rows.append((name,'https://www.moynat.com/zh-us/pages/stores',city,addr))
    return _collect(rows)

def parse_goyard(s):
    rows=[]
    for name,addr in re.findall(r'<h3 class="list-store-name">([^<]+)</h3>\s*<p[^>]*>\+86[\s\d()-]+</p>\s*<p[^>]*>(.*?)</p>',s,re.S):
        city = _find(r'Maison Goyard\s+(\S+)',name)
        rows.append((name,'https://www.goyard.com/us_en/stores/',city,addr))
    return _collect(rows)

def parse_amiri(s):
    rows=[]
    for name,addr,city in re.findall(r'name:\s*"([^"]+)",\s*image:[^{}]*address:\s*\{\s*street:\s*"([^"]*)",\s*city:\s*"([^"]*)",\s*state:\s*"[^"]*",\s*country:\s*"China"',s):
        rows.append((name,'https://amiri.com/en-st/pages/store-locator',city,addr))
    return _collect(rows)

def parse_brioni(s):
    rows=[]
    for name,addr,tel in re.findall(r'<h1\b[^>]*>([^<]+)</h1>\s*<p>([^<]+)</p>\s*<p>([^<]+)</p>',s):
        if tel.startswith('+86') or addr.startswith('中国'):
            rows.append((name,'https://www.brioni.cn/store',name[:2],addr))
    return _collect(rows)

def parse_delvaux(s):
    body = re.search(r'id="__NUXT_DATA__"[^>]*>(.*?)</script>',s,re.S)
    if not body:
        return []
    try:
        data = json.loads(body[1])
    except ValueError:
        return []
    rows=[]
    for x in data:
        if not isinstance(x,dict) or 'boutiquesAddressCountryCode' not in x or data[x['boutiquesAddressCountryCode']]!='CN':
            continue
        name = data[x['title']]
        if re.search('香港|澳[門门]|台[北中南湾]|限时',name):
            continue
        addr = ' '.join(str(data[x[k]] or '') for k in ('boutiquesAddressStreetName','boutiquesAddressCity','boutiquesAddressCountry') if k in x)
        city = _find(r'Delvaux\s*(..)',name)
        rows.append((name,'https://www.delvaux.cn/zh/'+data[x['uri']],city,addr))
    return _collect(rows)

def parse_givenchy(s):
    # The directory combines all countries without ISO tags. Match mainland location names.
    cities = {'beijing','shanghai','shenzhen','guangzhou','chengdu','nanjing','shenyang','wuhan',
              'hangzhou','xian','tianjin','chongqing','changsha','suzhou','jinan','harbin','ningbo',
              'zhengzhou','xiamen','shijiazhuang','qingdao','sanya','haikou','wuxi','kunming',
              'dalian','hefei','changchun','guiyang','nanning','taiyuan','fuzhou','nanchang'}
    rows=[]
    for b in s.split('itemid="')[1:]:
        city = _find(r'class="store-town">([^<]+)',b)
        if re.sub('[^a-z]','',city.lower()) not in cities:
            continue
        addr = _find(r'class="street-address">([^<]+)',b)
        name = _find(r'class="store-name">([^<]+)',b)
        url = _find(r'href="([^"]*/store\?StoreID=[^"]+)"',b)
        rows.append((city+' '+name,url,city,addr))
    return _collect(rows)

ADAPTERS.update({'杜嘉班纳':parse_dg,'摩奈':parse_moynat,'布里奥尼':parse_brioni,'德尔沃':parse_delvaux,
                 'AMIRI':parse_amiri,'戈雅':parse_goyard,'纪梵希':parse_givenchy})

def parse_chromehearts(s):
    rows=[]
    for b in s.split('class="address-link">')[1:]:
        address, _, contacts = b.partition('</a>')
        if not re.search(r'\+86[\s-]?\d',contacts.partition('</li>')[0]):
            continue
        city = _find(r'([\w -]+)@chromehearts\.com',contacts.partition('</li>')[0]).title()
        city = city or _find(r'([A-Za-z]+), [A-Za-z]+ \d{6}',address)
        rows.append(('Chrome Hearts '+city,'https://www.chromehearts.com/locations.html',city,address))
    return _collect(rows)

def parse_rickowens(s):
    rows=[]
    for url,slug in re.findall(r'<loc>(https://www\.rickowens\.eu/(?:[a-z-]+/)?pages/stores/([^/<]+))</loc>',s):
        city = {'shenzen':'shenzhen'}.get(slug,slug)
        if city in {'shanghai','beijing','chengdu','xian','shenzhen','hangzhou','guangzhou',
                    'nanjing','wuhan','sanya','chongqing','qingdao','xiamen','changsha','dalian','suzhou'}:
            rows.append(('Rick Owens '+city.title(),url,city.title(),''))
    return _collect(rows)

ADAPTERS.update({'克罗心':parse_chromehearts,'瑞克·欧文斯':parse_rickowens})

