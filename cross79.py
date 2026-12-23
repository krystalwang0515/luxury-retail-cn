"""Secondary directories. Require specific retail entries; no homepage matching."""
import html, json, re, unicodedata
from urllib.parse import urljoin
from collections import defaultdict

TKH='https://www.taikoohui.com/en/shopping/'
CD='https://www.taikooli-chengdu.com/zh-cn/shopping/'
PROJECTS={TKH+('?page='+str(i) if i else ''):('广州','广州太古汇') for i in range(9)}
PROJECTS[CD]=('成都','成都太古里')
for slug,town in [('jingjin','天津'),('chengdu','成都'),('shanghai','上海'),('chongqing','重庆'),('guangzhou','佛山')]:
    PROJECTS['https://www.florentiavillage.com/'+slug+'/brands']=(town,town+'佛罗伦萨小镇')
for slug,town in [('sh','上海'),('sz','苏州')]:
    PROJECTS['https://'+slug+'.thebicestercollection.cn/brands']=(town,'比斯特'+town+'购物村')
WATCHES=dict(朗格='lange',积家='lecoultre',罗杰杜彼='rogerdubuis',万国表='iwc',宇舶表='hublot',沛纳海='panerai',宝玑='breguet',格拉苏蒂原创='glashutte',欧米茄='omega',劳力士='rolex',卡地亚='cartier',江诗丹顿='vacheron',爱彼='audemarspiguet',宝珀='blancpain',伯爵='piaget',萧邦='chopard',百达翡丽='patek',理查米尔='richardmille',梵克雅宝='vancleefarpels',宝格丽='bvlgari',香奈儿='chanel',格拉夫='graff',海瑞温斯顿='harrywinston',御木本='mikimoto')
def fold(t):
    return re.sub(r'[^a-z0-9\u4e00-\u9fff]','',unicodedata.normalize('NFKD',html.unescape(t)).lower())
def keymap(brands):
    out={fold(k):b['cn'] for b in brands for k in (b['cn'],b['name'],b['name']+b['cn'],b['cn']+b['name'])}
    out.update({'rolexorientalwatchcompany':'劳力士','bvlgari':'宝格丽','bulgari':'宝格丽','ysl':'圣罗兰','tiffany':'蒂芙尼','iwc万国表':'万国表','zegna':'杰尼亚','christianlouboutin路铂廷':'克里斯提·鲁布托', 'jilsander吉尔桑得':'吉尔·桑德', 'maxmara麦克斯马勒':'麦丝玛拉', 'moncler盟可莱':'盟可睐','fred斐登':'斐登'})
    return out
def tenants(s,u):
    s=html.unescape(s)
    if u.startswith(TKH):
        for name,slot,path,cat in re.findall(r'class="card-title shop__name">\s*([^<]+?)\s*</div>.*?shop__location">\s*([^<]+?)\s*</div>.*?<a href="(/en/shopping/[^"]+)" title="([^"]*)"',s,re.S):
            if slot and not re.search('beauty|perfume|cosmetic|children',cat,re.I):yield name,slot,urljoin(u,path)
    elif u==CD:
        for item in s.split('<li>')[1:]:
            name=re.search(r'<a href="(/zh-cn/shopping/[^"]+)">([^<]+)</a>',item)
            slot=re.search(r'<p>位置[:：]\s*([^<]+)',item)
            if name and slot:
                yield name[2],slot[1],urljoin(u,name[1])
    elif 'florentiavillage' in u:
        s=s.replace('\\"','"')
        for b in re.finditer(r'\{"id":\d+,"name":"',s):
            try:v=json.JSONDecoder().raw_decode(s,b.start())[0]
            except ValueError:continue
            if v.get('store_location') and v.get('first_letter'):yield v['name'],str(v['store_location']),u
    elif 'thebicestercollection' in u:
        for path,name in re.findall(r'<a href="(/brands/[\w-]+)">([^<]+)</a>',s):
            yield name,'',urljoin(u,path)

def project_cards(s,u,names):
    city,mall=PROJECTS[u]
    out={}
    for name,unit,link in tenants(s,u):
        k=names.get(fold(name))
        if k:out[k]=dict(channel='商场',mall=mall,city=city,name=mall+' '+name.strip(),address=unit,url=link)
    return out

def industry(k,s,cities):
    rows=[]
    if not s:return rows
    for url,name,body,address in re.findall(r'class="title">\s*<a href="(https://shop\.xbiao\.com/\d+\.html)"[^>]*>([^<]+)</a>(.{0,500}?)地址：([^<]+)',s,re.S):
        if not re.search(r'class="zmd"',body) or re.search('免税|快闪|维修|香港(?![中东西]?路)|澳[门門]|台北|台中|台湾|高雄|澳门|经销商|机场|暂停|闭店',name+address):continue
        brand=re.search('经营品牌：([^<]+)',body)
        if not brand or '、' in brand[1] or k not in brand[1]:continue
        town=next((c for c in cities if c in name or c in address[:14]),'')
        if town and address.strip():rows.append(dict(channel='行业',city=town,address=address.strip(),name=name.strip(),url=url))
    return rows

BRIONI=['https://www.openrice.com.cn/zh/shenzhen/r-brioni-%E5%9C%B0%E7%8E%8B-r9973767','https://cocorunsichuan.com/chengdu-tax-refund-stores-en/']
def supplement(s,u):
    # A project and a physical unit are required. These records are leads only.
    if u==BRIONI[0] and not re.search('已结业|已結業|暂停营业|永久停业|已搬迁|已闭店|暫停營業',s):
        for doc in re.findall(r'<script[^>]*application/ld\+json[^>]*>(.*?)</script>',s,re.S):
            try:shop=json.loads(doc)
            except ValueError:continue
            if not isinstance(shop,dict) or shop.get('@type')!='Store' or shop.get('name')!='Brioni 深圳萬象城':continue
            a=shop.get('address',{})
            if a.get('addressCountry')=='CN' and a.get('addressRegion')=='深圳' and '深圳萬象城一期L2層L296號鋪' in a.get('streetAddress',''):
                return [dict(name='Brioni 深圳罗湖万象城',mall='深圳罗湖万象城',address=a['streetAddress'],city='深圳',channel='行业',url=u)]
    if u==BRIONI[1]:
        for row in re.findall(r'<tr\b[^>]*>(.*?)</tr>',s,re.S):
            addr='成都市锦江区红星路三段1号（成都IFS）1层L130号'
            if '布里奥尼成都IFS店' in row and addr in row and 'Brioni at Chengdu IFS' in row:
                return [dict(name='布里奥尼成都IFS店 · 退税商店名录',mall='成都国际金融中心',address=addr,city='成都',channel='行业',url=u)]
    return []
