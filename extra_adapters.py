"""Extract brand directory cards, including sitemaps as signals only.
A card represents an official page, not proof of a store's current trading status.
"""
import html
import json
import re
from urllib.parse import quote, unquote

ALT = {
    '罗意威':'https://www.loewe.com/usa/en/storeLocator',
    '杰尼亚':'https://www.zegna.cn/cn-zh.sitemap-stores.xml',
    '巴尔曼':'https://balmain.com/sitemap_metaobject_pages_1.xml',
    '汤姆·布朗':'https://www.thombrowne.com/sitemap_metaobject_pages_1.xml',
    '海瑞温斯顿':'https://www.harrywinston.com/sitemap.xml',
    '爱彼':'https://www.audemarspiguet.com/zh-hans/sitemap.xml',
    '缪缪':'https://www.miumiu.com/us/en/sitemap.xml',
}
# Only known mainland city slugs in worldwide indexes.
_CITIES = dict(pair.split(':') for pair in """
beijing:北京 bejiing:北京 shanghai:上海 schanghai:上海 shenzhen:深圳 guangzhou:广州 chengdu:成都
xian:西安 chongqing:重庆 hangzhou:杭州 wuhan:武汉 changchun:长春 changsha:长沙 guiyang:贵阳
zhengzhou:郑州 nanjing:南京 suzhou:苏州 ningbo:宁波 hefei:合肥 dalian:大连 qingdao:青岛
harbin:哈尔滨 shenyang:沈阳 lijiang:丽江 wuxi:无锡 jinan:济南 kunming:昆明 sanya:三亚
fuzhou:福州 taiyuan:太原 tianjin:天津 haikou:海口 nanchang:南昌 xiamen:厦门 nanning:南宁
shijiazhuang:石家庄 wenzhou:温州 nantong:南通 changzhou:常州 hohhot:呼和浩特
""".split())
_NOT_STORE = re.compile(r'台湾|台灣|台北|澳门|澳門|香港(?![中东西]?路)|快闪|限时|美妆|临时|贵宾室|沙龙|pop[\s_-]*up|temporary|lounge|cafe|café|eyewear|restaurant|beauty|perfume|atelier|permanently closed',re.I)

def _clean(s):
    return ' '.join(html.unescape(re.sub(r'<[^>]+>',' ',s or '')).split())

def _cards(rows):
    unique={}
    for name,city,address,url in rows:
        name,city,address=map(_clean,(name,city,address))
        if not name or not city or _NOT_STORE.search(name+' '+city+' '+unquote(url)):
            continue
        key=(city,name,url)
        unique[key]=dict(name=name,city=city,address=address,url=quote(url,safe=':/%._-'))
    return list(unique.values())

def _locations(s,root):
    for tag in re.finditer(r'<loc>\s*([^<\s]+)\s*</loc>',s):
        u=html.unescape(tag[1])
        if u.startswith(root):
            yield u,unquote(u[len(root):]).strip('/')

def _cityslug(label):
    slug=re.sub(r"['’]","",label.lower())
    for word in re.split(r'[^a-z]+',slug):
        if word in _CITIES:return _CITIES[word]
    return ''

def _sitemap(s,brand,root):
    rows=[]
    for url,slug in _locations(s,root):
        if brand=='汤姆·布朗':
            if slug in {'thom-browne-beijing-galeries-lafayette','thom-browne-shanghai-grand-takeaway-66'}:continue
            if re.search(r'^(?:i-t-|.*-kids-)|beijing-skp-south|beijing-taikoo-li-sanlitun-store',slug):continue
        if brand=='海瑞温斯顿' and '/harry-winston-' not in slug:continue
        city='上海' if brand=='汤姆·布朗' and slug=='joyce-plaza-66' else _cityslug(slug)
        label=re.sub(r'^(?:thom-browne-|[^/]+/harry-winston-)','',slug).strip('-').replace('-',' ')
        if label and city:rows.append((brand+' '+label,city,label,url))
    return _cards(rows)

def parse_ap(s):
    return _sitemap(s,'爱彼','https://www.audemarspiguet.com/zh-hans/stores/')

def parse_hw(s):
    return _sitemap(s,'海瑞温斯顿','https://www.harrywinston.com/zh-hans/locations/asia/china/')

def parse_balmain(s):
    return _sitemap(s,'巴尔曼','https://balmain.com/pages/boutiques/usl-stores-')

def parse_thom(s):
    return _sitemap(s,'汤姆·布朗','https://www.thombrowne.com/pages/store/')

def parse_miu(s):
    rows=[]
    for url,slug in _locations(s,'https://www.miumiu.com/us/en/store-locator/china-mainland/'):
        if not re.fullmatch(r'miu_miu[^/]+/[\w-]+\.html',slug,re.I):continue
        label=slug.split('/')[0][7:].strip('_').replace('_',' ')
        city=next((c for c in _CITIES.values() if label.startswith(c)),None) or _cityslug(label)
        if label.lower()=='北京skp女装' and '/sa70.html' in s.lower():continue
        rows.append(('Miu Miu '+label,city,label,url))
    return _cards(rows)

# Chinese sitemap encodes numeric shop IDs but strips city names. Resolve
# cities via already located official ID records; unknown IDs stay unassigned.
_ZCITY={'ADZ': '上海', '30L': '上海', '699': '上海', 'P1V': '上海', '3C3': '上海', 'AOP': '上海', '837': '上海', 'D2L': '上海', '3C9': '上海', '34I': '北京', 'AGB': '北京', '901': '北京', 'AO1': '北京', 'ABB': '北京', '848': '北京', 'AA6': '北京', 'A1Q': '北京', '32A': '北京', '30R': '成都', 'D27': '成都', 'A55': '成都', 'AEL': '成都', '443': '杭州', '957': '杭州', 'AMG': '深圳', '516': '深圳', '30Q': '武汉', 'AOF': '武汉', 'P1T': '武汉', 'AEX': '南京', '826': '南京', 'AJJ': '重庆', '31V': '重庆', '904': '重庆', 'API': '重庆', 'AN1': '广州', 'D2W': '广州', 'AMH': '西安', '82A': '沈阳', 'AE1': '苏州', '951': '宁波', 'AJN': '宁波', 'ANP': '天津', 'O04': '天津', 'D17': '三亚', 'ABH': '三亚', 'AEW': '长沙', 'AD3': '郑州', '821': '青岛', 'AEN': '哈尔滨', 'A7D': '无锡', '442': '大连', 'ANO': '厦门', 'D00': '海口', '31R': '济南', '820': '济南', '32J': '昆明', '879': '合肥', '32D': '福州', '32E': '长春', 'A1K': '太原', '32B': '南昌', '508': '石家庄', 'P0W': '南宁', '440': '乌鲁木齐', '32V': '兰州', 'AMI': '呼和浩特', 'A8D': '烟台', '819': '嘉兴'}

def parse_zegna(s):
    rows=[]
    for url,slug in _locations(s,'https://www.zegna.cn/cn-zh/store-locator/store-detail/china-mainland/'):
        code=re.search(r'\.([0-9A-Z]{3})$',slug)
        if not code or code[1]=='34H':continue  # Shanghai HKRI L128 cafe
        rows.append(('ZEGNA '+code[1],_ZCITY.get(code[1],'中国内地'),'',url))
    return _cards(rows)

def parse_vca(s):
    rows=[]
    for block in re.split(r'<h2 class="vca-store-list-countries[^>]*>',s)[1:]:
        if _clean(block.split('</h2>')[0]) not in {'中国','中国内地','中国大陆'}:continue
        for path,title in re.findall(r'href="(/cn/zh/boutique-detailed-page/[^"]+\.html)"[^>]*title="([^"]+)"',block.partition('</ul>')[0]):
            city=_cityslug(path.split('/')[-1])
            rows.append((title,city,title,'https://www.vancleefarpels.cn'+path))
    return _cards(rows)

def parse_buccellati(s):
    rows=[]
    for block in s.split('class="storelocator-card__name">')[1:]:
        name=_clean(block.split('</p>',1)[0])
        address=re.search(r'class="storelocator-card__address">([^<]+)',block)
        if not address or not name.startswith('布契拉提'):continue
        city=re.match(r'(?:中国)?(?:[\u4e00-\u9fff]{2,3}省)?([\u4e00-\u9fff]{2,4}?)市',address[1])
        if city and city[1] in name:rows.append((name,city[1],address[1],'https://www.buccellati.com/cn_sg/storelocator/'))
    return _cards(rows)

def parse_graff(s):
    rows=[]
    for block in s.split('class="b-store__country')[1:]:
        if not re.match(r'[^>]*>\s*(?:中国|China)\s*</div>',block):continue
        name=re.search(r'class="b-store__title[^"]*">\s*([^<]+)',block)
        url=re.search(r'href="(https://www\.graff\.com/(?:sg-zh|hk-en)/storedetail/[^"]+)"',block)
        if not name or not url:continue
        city=next((c for c in _CITIES.values() if name[1].strip().startswith(c)),None) or _cityslug(name[1])
        address=' '.join(re.findall('class="b-store__details-line">([^<]+)',block.partition('b-store__actions')[0]))
        rows.append((name[1],city,address,url[1]))
    return _cards(rows)

def parse_loewe(s):
    rows=[]
    for start in re.finditer(r'\{"address1"\s*:',s):
        try:
            card,_=json.JSONDecoder().raw_decode(s,start.start())
        except ValueError:continue
        if str(card.get('countryCode')).lower()!='cn' or not card.get('id') or card.get('closed'):continue
        city=_cityslug(card.get('city') or '')
        addr=' '.join(filter(None,[card.get('address1'),card.get('address2')]))
        name=card.get('name') or ''
        # Keep one project when SKP lists separate floors or product lines.
        if city=='北京' and re.match(r'^LOEWE (?:Beijing SKP|SKP South)',name,re.I):
            name='LOEWE Beijing SKP'
        elif city=='成都' and 'Chengdu SKP' in name:
            name='LOEWE Chengdu SKP'
        rows.append((name,city,addr,ALT['罗意威']))
    return _cards(rows)

ADAPTERS={'缪缪':parse_miu,'杰尼亚':parse_zegna,'巴尔曼':parse_balmain,'汤姆·布朗':parse_thom,
          '海瑞温斯顿':parse_hw,'爱彼':parse_ap,'梵克雅宝':parse_vca,'布契拉提':parse_buccellati,
          '格拉夫':parse_graff,'罗意威':parse_loewe}
PARTIAL=frozenset(ADAPTERS)

# Dealer-level signals. Multi-brand retailers and service-only sites never enter the boutique count from this feed.
def parse_rolex(s):
    out=[]
    for url,slug in _locations(s,'https://www.rolex.cn/rolex-dealers/'):
        match=re.fullmatch(r'(?:[^/]+/)?(rswi_[0-9]+)-([a-z-]+)-chinesemainland',slug)
        if not match:continue
        label=match[2].removesuffix('city')
        city=_CITIES.get(label,label.title())
        out.append(('劳力士 '+city+' '+match[1],city,'',url))
    return _cards(out)
ADAPTERS['劳力士']=parse_rolex
ALT['劳力士']='https://www.rolex.cn/api/sm/internal/retailer-sitemap.xml'
PARTIAL=PARTIAL | {'劳力士'}

def _street_index(s,root,brand):
    rows=[]
    for url,slug in _locations(s,root):
        if '/' not in slug:continue
        city,street=slug.split('/',1)
        if not city or not street or re.search('service-centre|customer-service|after-sales|repair|cafe|fragrance|spa-|atelier',slug,re.I):continue
        label=street.replace('-',' ')
        rows.append((brand+' '+city+' '+label,_CITIES.get(city,city),label,url))
    return _cards(rows)

def parse_vacheron(s):
    return _street_index(s,'https://stores.vacheron-constantin.com/mainland-china/','江诗丹顿')

def parse_dior_index(s):
    return _street_index(s,'https://www.dior.cn/fashion/stores/zh_cn/中国/','迪奥')

ADAPTERS['江诗丹顿']=parse_vacheron
ALT.update({'江诗丹顿':'https://stores.vacheron-constantin.com/sitemap.xml','迪奥':'https://www.dior.cn/fashion/stores/sitemap.xml'})
PARTIAL=PARTIAL | {'江诗丹顿'}
