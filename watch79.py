"""Mainland brand sites. Items here are observations, never automatic closure evidence."""
from urllib.parse import urljoin, urlsplit
import re, html
import adapter_watch as a

SOURCES={
'朗格':['https://www.alange-soehne.com/us-en/boutiques/asia/china','https://www.alange-soehne.com/cn-sc/boutiques/asia/china'],
'积家':['https://www.jaeger-lecoultre.cn/cn-sc/boutiques/asia/china','https://www.jaeger-lecoultre.com/sg-sc/boutiques/asia/china'],
'罗杰杜彼':['https://www.rogerdubuis.cn/cn-sc/our-boutiques','https://www.rogerdubuis.com/our-boutiques'],
'万国表':['https://www.iwc.cn/cn/zh-cn/boutiques/asia/china.html','https://www.iwc.com/ww-en/boutiques/asia/china'],
'宝玑':['https://www.breguet.com/en/points-of-sale/asia/china'],
'格拉苏蒂原创':['https://www.glashuette-original.com/zh/retailers?country=CN'],
'沛纳海':['https://www.panerai.cn/cn/zh-cn/network/boutiques.html'],
'宇舶表':['https://www.hublot.com/en-int/boutiques']
}
def follow(brand,raw,url):
    if brand=='格拉苏蒂原创':
        return [urljoin(url,link) for link in re.findall(r'href="(\?country=CN(?:&amp;|&)page=\d+)"',html.unescape(raw))][:1]
    return []

def parse(brand,raw,url):
    src=html.unescape(raw)
    get=a._find
    rows=[]
    if brand=='朗格':
        return a.parse_lange(raw)
    if brand=='积家':
        cn='jaeger-lecoultre.cn/' in url
        cards=a.parse_jlc(raw.replace('jaeger-lecoultre.cn/','jaeger-lecoultre.com/'))
        if cn:
            for v in cards:
                v['url']=v['url'].replace('jaeger-lecoultre.com/','jaeger-lecoultre.cn/').replace('/sg-sc/','/cn-sc/')
        return cards
    if brand=='罗杰杜彼':
        for x in a.parse_roger(raw.replace('rogerdubuis.cn/','rogerdubuis.com/')):
            rows.append((x['name'],x['url'].replace('www.rogerdubuis.com',urlsplit(url).netloc),x['city'],x['address']))
    if brand=='万国表':
        for block in src.split('</article>'):
            u=get(r'href="(https://www\.iwc\.(?:com|cn)/[^"]+/china/[^/"]+/[^/"]+)"',block)
            if not u or ('boutique' not in u.split('/')[-1] and not re.search(r'<p>IWC (?:精品店|Boutique)</p>',block)):continue
            name=get(r'phxsg-page-push__title[^>]*>([^<]+)',block)
            addr=get(r'<address\b[^>]*>(.+?)</address>',block)
            rows.append((name,u,a._city(u),addr))
    if brand=='宝玑':
        for block in src.split('class="card-pos-header"')[1:]:
            name=get(r'card-pos-title">\s*<span>([^<]+)',block)
            if not re.search('Boutique',name) or 'Service' in name or 'Boutiques</p>' not in block:continue
            path=get(r'href="(/en/points-of-sale/[^/"?]+)"',block)
            if not path:continue
            addr=get(r'card-pos-address">(.+?)</p>',block)
            town=re.sub(r'^(?:Boutique Breguet|Breguet Boutique) ','',name).replace('Shen Zhen','Shenzhen').replace('Wu Xi','Wuxi').split(' ')[0]
            rows.append((name,urljoin(url,path),town,addr))
    if brand=='格拉苏蒂原创':
        for block in re.split(r'aria-labelledby="boutique-card-[^"]+-name">',src)[1:]:
            name=get(r'<h2[^>]*>([^<]+)</h2>',block)
            path=get(r'href="(/zh/retailers/[^"/]+)"',block)
            if path and 'Glashütte Original Boutique' in name and 'country=CN' in url:
                rows.append((name,urljoin(url,path),name.split('Boutique ')[-1].split(' - ')[0],get(r'<dd[^>]*>(.*?)</dd>',block)))
    if brand=='沛纳海':
        for addr in re.findall(r'pan-bdp-getdirection-link"[^>]*>(.*?)</a>',src,re.S):
            addr=a._text(addr)
            m=re.search(r'([\u4e00-\u9fff]{2,7}市?)\s*[,，]\s*(?:\d{5,6}[,， ]*)?(?:CHINA|中国)',addr,re.I)
            if m and 'network/boutiques/' in url:
                rows.append(('沛纳海 '+addr.split(',')[0],url,m[1],addr))
    if brand=='宇舶表':
        for path,t in re.findall(r'href="([^"]*/boutiques/[^"/]+)"[^>]*>(.{0,280}?)</a>',src,re.S):
            city=get(r'(?i)(beijing|shanghai|shenzhen|chengdu|nanjing|guangzhou|wuhan|hangzhou|xian|shenyang|sanya|chongqing|ningbo|qingdao|tianjin)',path)
            if city and 'boutique' in path.split('/')[-1]:
                rows.append((a._text(t) or path.split('/')[-1].replace('-',' '),urljoin(url,path),city,''))
    return a._items(rows)
