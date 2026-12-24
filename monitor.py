"""Collect public store directories and dated news, build only a read-only Pages site.
Run 'python3 monitor.py' from repository root. No third-party dependencies.
"""
from pathlib import Path
import concurrent.futures, os, sys, re, datetime as dt, json, hashlib, html, subprocess
import time
import urllib.parse as U
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
import adapter_lv, adapter_watch, adapter_more, collect79

AD = {**adapter_lv.ADAPTERS, **adapter_watch.ADAPTERS, **adapter_more.ADAPTERS}
AD['阿米里']=AD.pop('AMIRI')
AD['维尼耶']=AD.pop('Vhernier')
def gucci(raw):
    out=[]
    for t in json.loads(raw):
        lines=[v.strip(' ，') for v in t.splitlines() if v.strip()]
        if len(lines)<3 or re.search(r'香港(?![中东西]?路)|澳[門门](?!路)|[台臺][灣湾]|\+85[23]|\+886|快闪|限时|美妆',t):continue
        if '临时' in lines[0] and lines[0]!='广州太古汇临时店':continue
        out.append(dict(name=lines[0],city=lines[2].split('，')[-1],address=lines[1],url='https://www.gucci.cn/zh/store-finder'))
    return out
AD['古驰']=gucci
import extra_adapters
AD.update(extra_adapters.ADAPTERS)
# Restricted feeds can flag differences but never remove a store automatically.
PARTIAL=adapter_more.PARTIAL | extra_adapters.PARTIAL | frozenset(collect79.REGISTRY) | collect79.INDEX
PRESS = {
  "深圳湾万象城":"https://www.sina.cn/media/6437667977",
  "静安区政府":"https://www.jingan.gov.cn/rmtzx/003001/media-study.html",
  "恒隆地产": "https://www.hanglung.com/zh-cn/media/press-releases",
  "太古地产": "https://www.swireproperties.com/zh-cn/media/press-releases/",
  "武汉市商务局": "https://sw.wuhan.gov.cn/xwdt/mtbd/",
  "赢商网": "https://m.winshang.com/",
  "华丽志": "https://luxe.co/",
  "华丽志快讯": "https://news.luxe.co/",
  "腕表之家": "https://www.xbiao.com/",
  "观点网": "https://www.guandian.cn/",
  "广州商业": "https://www.sina.cn/media/2824585607",
  "长沙IFS": "https://www.sina.cn/media/6180052024",
  "澎湃时尚": "https://www.thepaper.cn/channel_25951",
  "时尚COSMO": "https://www.cosmopolitancn.com/",
  "上海市商务委员会": "https://sww.sh.gov.cn/swdt/",
  "武汉市政府": "https://www.wuhan.gov.cn/sy/whyw/",
  "深圳市商务局": "https://commerce.sz.gov.cn/",
  "中国国贸": "https://www.cwtc.com/",
  "Google 资讯·开闭店": "https://news.google.com/rss/search?q=(%22%E7%B2%BE%E5%93%81%E5%BA%97%22%20OR%20%22%E6%97%97%E8%88%B0%E5%BA%97%22%20OR%20%22%E5%A5%A2%E4%BE%88%E5%93%81%22)%20(%22%E5%BC%80%E4%B8%9A%22%20OR%20%22%E9%97%AD%E5%BA%97%22%20OR%20%22%E6%92%A4%E5%BA%97%22%20OR%20%22%E5%90%AF%E5%B9%95%22)%20when%3A14d&hl=zh-CN&gl=CN&ceid=CN:zh-Hans",
  "Google 资讯·撤店": "https://news.google.com/rss/search?q=(%22%E6%92%A4%E5%BA%97%22%20OR%20%22%E6%92%A4%E6%9F%9C%22%20OR%20%22%E5%85%B3%E9%97%AD%E9%97%A8%E5%BA%97%22%20OR%20%22%E9%97%AD%E5%BA%97%22)%20(%22%E4%B8%87%E8%B1%A1%E5%9F%8E%22%20OR%20%22%E5%A4%AA%E5%8F%A4%22%20OR%20%22SKP%22%20OR%20%22%E6%81%92%E9%9A%86%22%20OR%20%22%E5%A5%A2%E4%BE%88%E5%93%81%E7%89%8C%22)%20when%3A14d&hl=zh-CN&gl=CN&ceid=CN:zh-Hans",
  "Google 资讯·商场": "https://news.google.com/rss/search?q=(%22SKP%22%20OR%20%22%E5%A4%AA%E5%8F%A4%E6%B1%87%22%20OR%20%22%E6%81%92%E9%9A%86%E5%B9%BF%E5%9C%BA%22%20OR%20%22%E4%B8%87%E8%B1%A1%E5%9F%8E%22%20OR%20%22%E5%9B%BD%E9%87%91%E4%B8%AD%E5%BF%83%22)%20(%22%E9%A6%96%E5%BA%97%22%20OR%20%22%E5%BC%80%E4%B8%9A%22%20OR%20%22%E6%97%97%E8%88%B0%E5%BA%97%22)%20when%3A14d&hl=zh-CN&gl=CN&ceid=CN:zh-Hans",
  "Google 资讯·腕表珠宝": "https://news.google.com/rss/search?q=(%22%E9%AB%98%E7%BA%A7%E7%8F%A0%E5%AE%9D%22%20OR%20%22%E8%85%95%E8%A1%A8%22%20OR%20%22%E5%90%8D%E8%A1%A8%22)%20(%22%E6%96%B0%E5%BA%97%22%20OR%20%22%E9%97%AD%E5%BA%97%22%20OR%20%22%E7%B2%BE%E5%93%81%E5%BA%97%E5%BC%80%E4%B8%9A%22)%20when%3A14d&hl=zh-CN&gl=CN&ceid=CN:zh-Hans"
}
BASE='https://krystalwang0515.github.io/luxury-retail-cn/'
CN=dt.timezone(dt.timedelta(hours=8))
now=dt.datetime.now(CN).replace(microsecond=0)
stamp=now.isoformat()
date=stamp[:10]
OFFLINE='--offline' in sys.argv
def serial(v):
    return json.dumps(v,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c')
def uid(v):
    return hashlib.sha256(v.encode('utf8')).hexdigest()[:20]
def clean(v):
    return re.sub(r'\s+',' ',html.unescape(re.sub('<[^>]*>',' ',v))).strip()
def norm(v):
    return re.sub(r'[\s\u200b\W_]','',U.unquote(v).lower())
def geturl(url,limit=9500000):
    # These are curated public sources only. Never load links taken from headlines.
    if OFFLINE or not url.startswith('https://'):return ''
    proc=subprocess.run(['curl','-fsSL','--proto','=https','--proto-redir','=https','--max-redirs','4',
        '--compressed','--connect-timeout','6','--max-time','20','--max-filesize',str(limit),
        '-A','Mozilla/5.0 (compatible; RetailDirectoryMonitor/1.0; +'+BASE+')',
        '--',url.split('#')[0]],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=25)
    if proc.returncode or len(proc.stdout)>limit:return ''
    raw=proc.stdout
    return raw.decode('gb18030' if re.search(br'charset\s*=\s*["\x27]?gb',raw[:1800],re.I) else 'utf8',errors='replace')
def read_html(name,url,kind):
    if not OFFLINE:return geturl(url,18000000 if name=='海瑞温斯顿' else 9500000)
    f=Path(kind)/({'阿米里':'AMIRI','维尼耶':'Vhernier'}.get(name,name)+'.html')
    if not f.is_file():return ''
    return f.read_text(errors='ignore')
def sane(u):
    try:
        x=U.urlsplit(u)
        return x.scheme=='https' and '.' in (x.hostname or '') and not x.username and len(u)<1300
    except ValueError:return False
def official(u,src):
    return sane(u) and U.urlsplit(u).hostname==U.urlsplit(src).hostname
def articles(raw,url):
    if '<rss' in raw[:500] and '<!ENTITY' not in raw:
        for item in ET.fromstring(raw).iter('item'):
            try:day=parsedate_to_datetime(item.findtext('pubDate')).astimezone(CN).date().isoformat()
            except (ValueError,TypeError,AttributeError):continue
            yield item.findtext('link'),item.findtext('title'),day
        return
    for dest,title in re.findall(r'<a\b[^>]*?\bhref=["\x27]([^"\x27]+)["\x27][^>]*>(.*?)</a>',raw,re.I|re.S):
        dest=U.urljoin(url,html.unescape(dest)).split('#')[0]
        if dest.startswith('http://'):dest='https://'+dest[7:]
        if not sane(dest):continue
        title=clean(title)
        if len(title)<9:continue
        m=re.search(r'(20\d\d)[-./年]?([01]?\d)[-./月]?([0-3]?\d)(?!\d)',title+' '+dest)
        day=''
        if m:
            try:day=dt.date(*map(int,m.groups())).isoformat()
            except ValueError:pass
        yield dest,title,day
BAD=re.compile(r'意向|未签约|公寓|[Aa]pple [Ss]tore|代理门店|FendiCasa|快闪|展览|预告|围挡|拟开|有望|传闻|传出|即将|预计|计划|将于|将迎|暂时|开业在即|装修|改造|调铺|升级|重装|重新开业|试妆|彩妆|香氛|美妆|香水|眼镜|发布会|贵宾室|coffee|化妆品|快閃|限时|限時|澳门|香港|台湾|temporary|renovat|pop.up|coming soon|permanently closed',re.I)
OPEN=re.compile('正式进驻|正式开幕|正式入驻|新店开幕|正式开业|正式启幕|正式揭幕|盛大开业|开门迎客|已开业|开业|新开|开设|揭幕|落户|进驻|open[s ]',re.I)
CLOSE=re.compile('撤场|撤出|撤店|闭店|关店|终止营业|停止营业|结束营业|关闭|撤柜|停业|clos(?:ed|es|ing)',re.I)
def names_for(b):
    names=[b['cn'],b['name']]+{'路易威登':['LV'],'迪奥':['Dior'],'圣罗兰':['YSL'],'积家':['Jaeger-LeCoultre'],'乔治阿玛尼':['Giorgio Armani'],'江诗丹顿':['Vacheron Constantin'],'布内罗古奇拉利':['Brunello Cucinelli'],'蒂芙尼':['Tiffany'],'万国表':['IWC'],'宝格丽':['Bulgari','Bvlgari']}.get(b['cn'],[])
    return re.compile('|'.join(r'(?<![a-z])'+re.escape(n)+r'(?![a-z])' if re.search('[a-z]',n,re.I) else re.escape(n) for n in names),re.I)
def _scan(item):
    typ,k,u=item
    try:
        raw=Path('official-cn.json').read_text() if k=='古驰' and Path('official-cn.json').exists() else read_html('googleNews' if OFFLINE and k=='Google 资讯·开闭店' else k,u,typ)
        if not raw or re.search(r'<title[^>]*>[^<]{0,50}(Access Denied|Forbidden|Just a moment|403|Please Verify|CAPTCHA|安全验证|Page Not Found)',raw,re.I):return k,None
        if typ=='press':
            links=list(articles(raw,u))
            return k, links if links else None
        if re.search(r'<title[^>]*>[^<]{0,90}(under maintenance|we will be back|access blocked|not available|denied|机器人|维护中)',raw,re.I):return k,None
        if k not in AD:return k,'page' if len(raw)>3000 else None
        cards=extra_adapters.parse_dior_index(raw) if k=='迪奥' and u==extra_adapters.ALT[k] else AD[k](raw)
        return k,cards or None
    except Exception as err:
        print('unreadable',k,type(err).__name__)
        return k,None
def scan(item):
    typ,k,u=item
    if typ=='sources' and k in extra_adapters.ALT and not OFFLINE:
        found=_scan((typ,k,extra_adapters.ALT[k]))
        if isinstance(found[1],list):return found
    return _scan(item)
def key_card(k,v):
    # Some lists use the same canonical link for the whole region.
    return uid(k+'|'+norm(v['name'])+'|'+norm(v['city'])+'|'+norm(v['url'].split('#')[0]))
# Store identity is city + project + brand. Never infer a closing from a missing page.
def mall_of(v,malls):
    raw=norm(v['name']+' '+v['address'])
    if BAD.search(raw) or re.search(r'机场|免税|奥特莱斯|outlet|dutyfree|airport|corner|专柜|专修|维修中心|折扣|临时|快闪|咖啡',raw,re.I):return ''
    city=norm(v['city']).removesuffix('市')
    known={norm(c) for c,_ in malls.values()}
    hits=[]
    for m,(c,_) in malls.items():
        if city in known and city!=norm(c):continue
        short=norm(m).removeprefix(norm(c))
        if len(norm(m))>=4 and norm(m) in raw:
            hits.append(m)
        elif city==norm(c) and len(short)>=3 and short in raw:
            same=[n for n,(town,_) in malls.items() if town==c and short in norm(n)]
            if len(same)==1:hits.append(m)
    return hits[0] if len(hits)==1 else ''

def event_day(text,posted,kind):
    # Only dates bound to the actual action in the headline, never the discovery day.
    if not posted:return ''
    if re.search('拟|或将|未来|将于|将要|计划|即将|下月|月底|月初|搬迁|迁址|调整|撤柜|暂|装修|倒计时|重开|再开|试营业|传闻|暂停|回顾|传出|恢复|明年|去年|消息称|闪店|快闪|分店|围挡|撤出中国|网店|旗舰店上线',text):return ''
    action=r'(?:正式开业|正式开幕|正式启幕|盛大开业|开门迎客|已开业)' if kind=='开业' else r'(?:正式闭店|正式停业|已闭店|结束营业|永久关闭|已关店)'
    dates=re.findall(r'(?<!\d)(?:(20\d\d)年)?(\d{1,2})月(\d{1,2})日',text)
    if len(dates)!=1 or not re.search(r'月\d{1,2}日[^，。！；？\n]{0,36}'+action,text):return ''
    yr,mo,dy=dates[0]
    try:
        pub=dt.date.fromisoformat(posted)
        day=dt.date(int(yr or pub.year),int(mo),int(dy))
        if 0<=(pub-day).days<=21 and day.isoformat()<=date:return day.isoformat()
    except ValueError:pass
    return ''

def proofs(d,prev,news):
    # Save compact evidence so an announcement need not stay on the front page for two days.
    limit=(now-dt.timedelta(days=45)).date().isoformat()
    out={n['url']:n for n in prev.get('evidence',[]) if limit<=n['date']<=date and sane(n.get('url',''))}
    malls={r[3] for r in d['rows'] if r[5]=='购物中心及百货'}
    for n in news:
        text=n.get('match','')
        if not n['date'] or n['source'].startswith('Google') or len(n['brands'])!=1 or BAD.search(text):continue
        if re.search(r'拟|可能|传闻|将于|或将|暂|将开|待开|即将|计划|倒计时|网店|撤柜|网传|暂停|恢复|闭店后|爆料|开业季|意向|搬迁|迁址|围挡|未开|尚未|待定|风声|有望|新址|重开|再开',text):continue
        if OPEN.search(text) and CLOSE.search(text):continue
        if n['kind']=='开业' and not re.search('正式启幕|开业|正式开幕|揭幕|开门迎客',text):continue
        unique=[m for m in malls if len(norm(m))>=4 and norm(m) in norm(text)]
        if len(unique)!=1 or not re.search('店|精品|专卖|旗舰|专营',text):continue
        out[n['url']]={**{k:n[k]for k in ('url','date','kind','source')},'brand':n['brands'][0],'mall':unique[0],
                       'day':event_day(text,n['date'],n['kind']),'story':uid(norm(text))}
    return sorted(out.values(),key=lambda n:n['date'],reverse=True)[:160]

def apply_events(d,prev,state,evidence):
    brands={r['cn']:r for r in d['brands']}
    live={(r[0],r[3]):r for r in d['rows'] if r[1]=='在列' and r[5]=='购物中心及百货'}
    existing={(r[0],r[3],r[1]) for r in d['rows'] if r[1] in ('开店','闭店')}
    for v in state['auto']:
        key=(v['brand'],v['mall'])
        if key not in live or key+('开店',) in existing:continue
        if not v.get('day'):
            same=[n for n in evidence if (n['brand'],n['mall'])==key and n['day'] and n['kind']=='开业']
            if len({n['day'] for n in same})!=1:continue
            v.update(day=same[0]['day'],evidence=same[0]['url'])
        day=v['day'];r=live[key]
        d['rows'].append([r[0],'开店',r[2],r[3],r[4],None,int(day[:4]),day,'品牌目录及开业公告交叉确认。',v['evidence'],v['url'],r[11],r[12],'event-'+r[13],''])
        existing.add(key+('开店',))
    # A matched directory listing must disappear on two successful polls AND two
    # distinct publishers must report the same explicit closing date for this exact project.
    retired={(n['brand'],n['mall']):n for n in prev.get('retired',[]) if n['brand'] in brands}
    for t,meta in prev.get('matched',{}).items():
        k,m=meta;key=(k,m)
        if k in PARTIAL or key not in live or key in retired or key+('闭店',) in existing:continue
        if type(state['brands'].get(k))!=int or list(key) in state['matched'].values():continue
        hist=state['catalog'].get(k,{}).get(t)
        if not hist or hist[2]<2 or live[key][13].startswith('sync-'):continue
        valid=[n for n in evidence if (n['brand'],n['mall'])==key and n['kind']=='闭店' and n['day'] and n['day']>=hist[0][:10]]
        if len({n['day'] for n in valid})!=1:continue
        def domain(n):return '.'.join(U.urlsplit(n['url']).hostname.lower().split('.')[-2:])
        second=next((v for v in valid if v['source']!=valid[0]['source'] and v['story']!=valid[0]['story'] and domain(v)!=domain(valid[0])),None)
        if not second:continue
        v=valid[0]
        retired[key]=dict(brand=k,mall=m,day=v['day'],a=v['url'],b=second['url'],record=live[key][13])
    for key,n in retired.items():
        if key not in live or key+('闭店',) in existing:continue
        r=live[key];day=n['day']
        if r[13]!=n['record'] or not sane(n['a']) or not sane(n['b']):continue
        if any(a[0]==r[0] and a[3]==r[3] and a[1]=='开店' and a[7]>=day for a in d['rows']):continue
        d['rows'].remove(r)
        d['rows'].append([r[0],'闭店',r[2],r[3],r[4],None,int(day[:4]),day,'两处独立披露与连续两期品牌目录交叉确认。',n['a'],n['b'],r[11],r[12],'closed-'+r[13],''])
        brands[r[0]]['total']-=1
        for a in d['audit']:
            if a[0]==r[0]:a[1]-=1
    state['retired']=list(retired.values())
    state['matched'].update({t:meta for t,meta in prev.get('matched',{}).items() if t in state['catalog'].get(meta[0],{}) and t not in state['matched'] and (state['catalog'][meta[0]][t][2]>0 or type(state['brands'].get(meta[0]))!=int)})

def change(d,prev,raws,news):
    old=prev.get('catalog',{})
    base={}; log=[]; stats={}; pending={}; matched={}; feeds=dict(prev.get("feedTypes",{}))
    live={(r[0],r[3]) for r in d['rows'] if r[1]=='在列'}
    block={(r[0],r[3]) for r in d['rows'] if r[1]=='闭店'}|{(r[0],r[2]) for r in d['screen']}
    malls={r[3]:(r[2],r[4])for r in d['rows'] if r[5]=='购物中心及百货'}
    brands={r['cn']:r for r in d['brands']}
    # Published events override earlier directory additions.
    auto={(x['brand'],x['mall']):x for x in prev.get('auto',[]) if x['brand'] in brands and x['mall'] in malls and (x['brand'],x['mall']) not in live|block and official(x['url'],brands[x['brand']]['source'])}
    for k,b in brands.items():
        cards=raws.get(k)
        before=old.get(k,{})
        base[k]=before
        if not isinstance(cards,list):
            stats[k]='页面可达' if cards=='page' else '本轮未读出'
            continue
        if k=='迪奥':
            feed='cn-index' if any(c['name'].startswith('迪奥 ') and c['url'].startswith('https://www.dior.cn/fashion/stores/zh_cn/') for c in cards) else 'store-pages'
            if feeds.get(k)!=feed:before={}
            feeds[k]=feed
        # Changing locator formats must not turn the entire directory into 'new stores'.
        if k in collect79.REGISTRY:
            fmt='provider-'+','.join(sorted({str(U.urlsplit(v.get('origin','')).hostname) for v in cards}))
            if feeds.get(k)!=fmt:before={}
            feeds[k]=fmt
        pages={key_card(k,v):v for v in cards if v.get('url') and v.get('name')}
        if not pages or (before and len(pages)<sum(r[2]==0 for r in before.values())*.80) or len(pages)>500:
            stats[k]='目录波动过大'
            continue
        stats[k]=len(pages)
        base[k]={t:before.get(t) or [stamp,v['name'][:70],0] for t,v in pages.items()}
        for t,hist in before.items():
            if t not in pages:
                # A missing card is never treated as evidence of closure.
                if hist[2]<36:base[k][t]=[hist[0],hist[1],hist[2]+1]
                if hist[2]==1 and k not in PARTIAL:log.append([date,k,'目录缺项',hist[1],b['source']])
        for t,v in pages.items():
            m=mall_of(v,malls)
            if m and (k,m) in live and k not in PARTIAL:
                matched[t]=[k,m]
            if not before:continue
            if t in before and before[t][2]>0:base[k][t]=[stamp,v['name'][:70],0]
            fresh=t not in before
            if not fresh and (t not in prev.get('pending',{}) or before[t][2]):continue
            if fresh:log.append([date,k,'目录新列',v['name'][:70],v['url'] if official(v['url'],b['source']) else b['source']])
            if not m or (k,m) in live|block or (k,m) in auto:continue
            # A partial listing may support a positive opening only when a first-party
            # boutique page and separately dated announcement agree. Absence never closes.
            if k in PARTIAL and (not v.get('address') or not re.search(r'精品店|旗舰店|专卖店|boutique',v['name'],re.I)):continue
            if not official(v['url'],b['source']) or (k!='古驰' and v['url'].split('#')[0]==b['source'].split('#')[0]):continue
            if k!='古驰' and not re.search(r'精品店|专卖店|旗舰店|boutique|专营店|之家',v['name'],re.I):continue
            first=prev.get('pending',{}).get(t,stamp)
            pending[t]=first
            if fresh or (now-dt.datetime.fromisoformat(first)).total_seconds()<1800:continue
            # Require a named project plus a second, independent announcement of opening.
            corroborate=[n for n in news if (n['brand'],n['mall'],n['kind'])==(k,m,'开业')
                and abs((dt.date.fromisoformat(n['date'])-dt.date.fromisoformat(first[:10])).days)<=30
                and not official(n['url'],b['source'])]
            if k in PARTIAL:corroborate=[n for n in corroborate if n.get('day')]
            if not corroborate:continue
            ref=corroborate[0]
            auto[(k,m)]={'brand':k,'mall':m,'url':v['url'],'evidence':ref['url'],'seen':date}
            del pending[t]
    for t,first in prev.get('pending',{}).items():
        if any(t in base[k] and (type(stats[k])!=int) for k in base):pending[t]=first
    for (k,m),v in auto.items():
        if not sane(v.get('evidence','')):raise ValueError('bad evidence')
        city,group=malls[m]
        b=brands[k]
        d['rows'].append([k,'在列',city,m,group,'购物中心及百货',None,None,b['product'],v['url'],v['evidence'],b['cat'],b['name'],'sync-'+uid(k+'|'+m),'官网与开业披露 · '+v['seen']+' 收录'])
        b['total']+=1
        for r in d['audit']:
            if r[0]==k:r[1]+=1
        d['changes'].insert(0,[k,m,'在列',v['seen']+' 官网和开业信息交叉确认，开业日另核。',v['url'],v['evidence']])
    return dict(catalog=base,pending=pending,feedTypes=feeds,matched=matched,auto=list(auto.values()),brands=stats,deltas=(log+prev.get('deltas',[]))[:80])

def targeted(brands,group_size=6):
    """Search in small bilingual groups. A successful response can have zero articles."""
    by={}
    for offset in range(0,len(brands),group_size):
        chunk=brands[offset:offset+group_size]
        tokens=[word for b in chunk for word in (b['cn'],b['name'])]
        q='('+' OR '.join('"'+s+'"' for s in tokens)+') (开业 OR 闭店 OR 撤店 OR 关店 OR 新店 OR 旗舰店 OR 精品店 OR 入驻) when:30d'
        url='https://news.google.com/rss/search?'+U.urlencode(dict(q=q,hl='zh-CN',gl='CN',ceid='CN:zh-Hans'))
        by[url]=[b['cn'] for b in chunk]
    return by

def query_news(brands):
    if OFFLINE:return [],[]
    groups=targeted(brands)
    def get_news(u):
        try:
            raw=geturl(u)
            if not raw or '<rss' not in raw[:500] or '<channel>' not in raw or '</rss>' not in raw:return None
            return list(articles(raw,u))
        except (ET.ParseError,ValueError,subprocess.SubprocessError):return None
    result=[]; polled=[]
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        pending=list(groups)
        deadline=time.monotonic()+120
        # Stagger retries and split only missing bilingual groups. Empty RSS
        # results are distinct from network/parse failures.
        for wave in range(3):
            if wave:
                if time.monotonic()>=deadline:break
                time.sleep(1 if wave==1 else 3)
                if wave==2:
                    missing={cn for u in pending for cn in groups[u]}
                    groups=targeted([b for b in brands if b['cn'] in missing],3)
                    pending=list(groups)
            retry=[]
            for u,rows in zip(pending,pool.map(lambda url: get_news(url) if time.monotonic()<deadline else None,pending)):
                if rows is None:
                    retry.append(u)
                    continue
                result.extend(rows)
                polled.extend(groups[u])
            if not retry:break
            pending=retry
            print('Retry brand news groups:',len(pending),'after attempt',wave+1,flush=True)
    return result,polled

# A brand and a retail action must occur in the same news item. Do not match
# nicknames ("酸奶界爱马仕"), a prize, or an unrelated item in a news roundup.
def retail_hit(text,names,require_store=False):
    for part in re.split(r'[；;。！!？?\n]|(?<=\s)[|｜](?=\s)',text):
        part=part.strip()
        if BAD.search(part) or not (CLOSE.search(part) or OPEN.search(part)):continue
        if re.search(r'界(?:中)?(?:的)?[“‘「《"\s]*(?:'+r'|'.join(map(re.escape,names))+r')',part):continue
        if re.search(r'平替|号称|堪称|媲美|界的?["“‘]|文学奖|艺术奖|电影节|酸奶|餐厅|酒店开业|咖啡店|美食|医美|撞款|山寨|仿冒|造假|假冒|代购|二手奢|撤出中国|酒店式|商标侵权',part):continue
        if not re.search(r'店|柜|铺|万象城|广场|太古|SKP|入驻|精品|mall|boutique',part,re.I):continue
        if require_store and not re.search(r'精品店|专卖店|旗舰店|概念店|直营店|门店|首店|首家|新店|专营店|专柜|独栋|(?:店|铺)(?:正式|盛大|全新|已)?(?:启幕|开幕|开业|闭店|停业|关闭|撤场|撤柜)|入驻|闭店|撤店|关店|boutique',part,re.I):continue
        related=[n for n,p in names.items() if p.search(part)]
        if related:return part,related
    return '',[]

def press_data(results,brands,prev,cities):
    names={b['cn']:names_for(b) for b in brands}
    cur={}; read={}
    for k,src in [*PRESS.items(),('Google 资讯·品牌','')]:
        links=results.get(k)
        if src:read[k]=[src,len(links or [])]
        for dest,text,day in links or []:
            if not sane(dest) or not text:continue
            if day and (day>date or day<(now-dt.timedelta(days=45)).date().isoformat()):continue
            text=text.replace('\u200b','').strip()
            text,related=retail_hit(text,names,k.startswith('Google'))
            if not related:continue
            if not src and day and day<(now-dt.timedelta(days=30)).date().isoformat():continue
            topic='闭店' if CLOSE.search(text) else '开业'
            if len(text)>600 or not any(c in text for c in cities+['内地','中国大陆','中国首店','中国首家','三里屯','太古汇']):continue
            if not src and dest in cur:continue
            cur[dest]=dict(source=k,url=dest,date=day,seen=date,kind=topic,brands=related,match=text,cities=[c for c in cities if c in text][:4])
    news=sorted(cur.values(),key=lambda n:n['date'],reverse=True)
    old=[x for x in prev.get('news',[]) if x['url'] not in cur and x['seen']>=(now-dt.timedelta(days=14)).date().isoformat()]
    return read,news,old

def loadpage():
    page=Path('index.html').read_text()
    head,rem=page.split('const D=',1)
    d,i=json.JSONDecoder().raw_decode(rem)
    return head,d,rem[i:]
def prior():
    if OFFLINE:return {}
    for retry in range(2):
        payload=geturl(BASE+'state.json?run='+str(int(now.timestamp()))+str(retry),6000000)
        if payload:
            prev=json.loads(payload)
            if prev.get('schema')!=1:raise ValueError('schema change')
            return prev
    if '--cloud' not in sys.argv and Path('seed.json').exists():
        seed=json.loads(Path('seed.json').read_text())
        if abs((now-dt.datetime.fromisoformat(seed['time'])).total_seconds())<36*3600:return seed
    raise RuntimeError('Previous public state unavailable. Keeping the last good deployment.')
def output(key,value):
    if os.environ.get('GITHUB_OUTPUT'):
        with open(os.environ['GITHUB_OUTPUT'],'a') as f:print(key+'='+value,file=f)

def complete_today(report,brands,at):
    """A successful read of an empty news feed is valid; a failed query is not."""
    try:
        observed_at=dt.datetime.fromisoformat(report['time'])
        cv=report['coverage']
        return (observed_at.tzinfo is not None and observed_at.astimezone(CN).date()==at.astimezone(CN).date()
                and observed_at<=at+dt.timedelta(minutes=2)
                and re.fullmatch('[0-9a-f]{20}',report['revision']) is not None
                and set(cv)==brands and len(brands)==79
                and report['observed']==report['queryCoverage']==len(brands) and report['missing']==[]
                and all(x['ok'] and x['newsChecked'] and x['checked']==report['time'] and x['attempts']>0
                        for x in cv.values()))
    except (TypeError,AttributeError,KeyError,ValueError):return False

def published_report():
    for attempt in range(3):
        try:
            s=json.loads(geturl(BASE+'status.json?check='+str(time.time_ns()),1500000))
            if isinstance(s,dict) and s.get('time') and isinstance(s.get('coverage'),dict):return s
        except (ValueError,subprocess.SubprocessError):pass
        if attempt<2:time.sleep(2)
    raise RuntimeError('Cannot verify published status. Leave the last release live and retry in the next slot.')

def check_day():
    names={b['cn']for b in loadpage()[1]['brands']}
    prior_report=published_report()
    done=complete_today(prior_report,names,now)
    check_only=os.getenv('VERIFY_ONLY','').lower()=='true'
    due=not done or check_only
    message=('仅验证，不发布' if check_only else
             ('今日已完整发布，跳过抓取与部署' if done else '开始今日更新'))
    print(stamp,message,'last release',prior_report['time'],flush=True)
    if os.environ.get('GITHUB_STEP_SUMMARY'):
        with open(os.environ['GITHUB_STEP_SUMMARY'],'a') as f:print('北京时间',stamp,message,'。最近发布',prior_report['time'],file=f)
    output('due','true' if due else 'false')

def browser_directories():
    # GitHub uses a fresh checkout on each attempt. No previous browser files may be reused.
    if any(Path(s+'.json').exists() for s in ('official-cn','fashion79','special79','jewels79')):
        raise RuntimeError('Stale browser output found. Run in a clean workspace.')
    try:
        child=subprocess.run(['node','render.cjs'],timeout=140)
        if child.returncode:print('::warning::Browser collection incomplete; testing independent sources.')
    except (OSError,subprocess.TimeoutExpired):
        print('::warning::Browser collection unavailable; testing independent sources.')

def verify_pages(revision):
    if not re.fullmatch('[0-9a-f]{20}',revision):raise ValueError('Invalid revision')
    names={b['cn'] for b in loadpage()[1]['brands']}
    for delay in (0,4,8,12,18):
        time.sleep(delay)
        try:
            status=published_report()
            if status.get('revision')!=revision or not complete_today(status,names,now):continue
            body=geturl(BASE+'?rev='+revision+'&check='+str(time.time_ns()),5500000)
            inline=json.JSONDecoder().raw_decode(body.split('let report=',1)[1])[0]
            state=json.loads(geturl(BASE+'state.json?check='+str(time.time_ns()),6000000))
            if (inline==status and state['time']==status['time'] and state['coverage']==status['coverage']):
                print('Verified published HTML, state and status',revision,status['time'])
                return
        except (RuntimeError,ValueError,IndexError,KeyError,subprocess.SubprocessError):pass
    raise RuntimeError('Pages content has not converged to the expected revision.')

def main():
    head,d,tail=loadpage()
    assert len(d['brands'])==79 and len(d['categories'])==9
    prev=prior()
    cloud='--cloud' in sys.argv
    if cloud and OFFLINE:raise ValueError('Cloud collection requires live sources.')
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as bg:
        render=bg.submit(browser_directories) if cloud else None
        lookup=bg.submit(query_news,d['brands'])
        if cloud:observed=collect79.collect(sys.modules[__name__],d,render)
        else:observed=collect79.collect(sys.modules[__name__],d)
        articles_found,polled=lookup.result()
    results,coverage=collect79.classify_run(sys.modules[__name__],observed,prev)
    assert len(coverage)==len(d['brands']) and all(t['attempts'] for t in coverage.values())
    results['Google 资讯·品牌']=articles_found
    for k,c in coverage.items():c['newsChecked']=k in polled
    print('Brand-specific press queries returned:',len(polled),'of',len(coverage),'brands.')
    read,news,old=press_data(results,d['brands'],prev,d['cities'])
    evidence=proofs(d,prev,news)
    state=change(d,prev,results,evidence)
    state['evidence']=evidence
    for k,t in coverage.items():
        if state['brands'][k]=='目录波动过大':
            t['alert']='目录条目波动异常，保留上期门店'
    state['coverage']=coverage
    apply_events(d,prev,state,evidence)
    state.update(time=stamp,schema=1,news=([{k:v for k,v in n.items() if k!='match'} for n in news]+old)[:34],press=read)
    stats=state['brands']
    live=[r for r in d['rows'] if r[1]=='在列']
    assert len(live)==sum(b['total'] for b in d['brands'])
    assert all(r[11] in d['categories']for r in d['rows'])
    assert len(d['rows'])==len({r[13] for r in d['rows']})
    assert len([r for r in live if r[5]=='购物中心及百货'])==len({(r[0],r[2],r[3])for r in live if r[5]=='购物中心及百货'})
    sourceok=sum(v[1]>0 for v in read.values())
    parsed=sum(type(n)==int for n in stats.values())
    print(stamp,'cards parsed for',parsed,'brands of',len(coverage),'parsers.',sourceok,'of',len(read),'press/news pages.',len(live),'stores,',len(news),'news hits,',len(state['deltas']),'directory changes.')
    for b in d['brands']:
        assert b['total']==sum(r[0]==b['cn'] for r in live)
        assert all(r[11:13]==[b['cat'],b['name']] for r in d['rows'] if r[0]==b['cn'])
    assert all(r[9] and sane(r[9]) for r in live)
    assert sum(r[1]=='在列' for r in d['rows'])==len(live)
    previous=sum(type(n)==int for n in prev.get('brands',{}).values())
    current=sum(x['ok'] for x in coverage.values())
    failed=[k for k,item in coverage.items() if not item['ok']]
    print('Brand coverage:',current,'/',len(coverage),'Missing:',','.join(failed) or 'none')
    # Never stamp a partial result as a new, complete monitoring day.
    if failed and not OFFLINE:
        details='、'.join(k+'（'+coverage[k]['reason']+'，上次有效 '+(coverage[k].get('lastGood') or '暂无')+'）' for k in failed)
        print('::error::未达到全部品牌覆盖，保留上次完整版本。'+details)
        if os.environ.get('GITHUB_STEP_SUMMARY'):
            with open(os.environ['GITHUB_STEP_SUMMARY'],'a') as f:
                print('## 未发布 · 有效来源',current,'/',len(coverage),file=f)
                print(stamp,details,file=f)
        raise RuntimeError('Incomplete brand coverage after retries; last successful deployment retained.')
    if cloud and set(coverage)!=set(polled):
        missing_news=sorted(set(coverage)-set(polled))
        print('::error::品牌资讯查询未完整返回，保留此前版本。'+'、'.join(missing_news))
        raise RuntimeError('Incomplete brand-specific news lookup')
    # A low-quality poll is never allowed to replace a healthy deployment.
    if not OFFLINE and (parsed<max(15,previous*.60) or sourceok<len(PRESS)*.5):raise RuntimeError('Insufficient evidence. Leaving last successful site live.')
    doc=head+'const D='+serial(d)+tail
    status={k:state[k]for k in ('time','news','press','brands','deltas')}
    status.update(revision=uid(doc+stamp),parsed=parsed,parserCount=len(coverage),sources=sourceok,partial=sorted(PARTIAL),manual=d['revision'],
                  coverage=coverage,observed=current,missing=failed,queryCoverage=len(polled))
    # status.brands is retained as the compatibility field for primary feeds only.
    for k,c in coverage.items():
        if c['kind']=='官网零店':status['brands'][k]='官网目录未列内地店'
        elif c['kind'] in ('图卡','商场','行业','官网店页'):status['brands'][k]=c['kind']+'线索'
    doc=doc.replace('let report=null;','let report='+serial(status)+';')
    path=Path('public')
    path.mkdir(exist_ok=True)
    (path/'index.html').write_text(doc)
    (path/'status.json').write_text(serial(status))
    (path/'state.json').write_text(serial(state))
    if cloud:
        if not complete_today(status,{b['cn'] for b in d['brands']},now):
            raise RuntimeError('Malformed daily snapshot')
        if dt.datetime.now(CN).date()!=now.date():raise RuntimeError('Day rolled over. Retry in the next slot.')
        output('revision',status['revision'])
    if OFFLINE:(Path('seed.json')).write_text(serial(state))
    if os.environ.get('GITHUB_STEP_SUMMARY'):
        with open(os.environ['GITHUB_STEP_SUMMARY'],'a') as f:
            print('## 门店与公告监测',stamp, file=f)
            print('中英文品牌资讯检索返回',len(polled),'/',len(coverage),'，仅作线索。',file=f)
            print('本轮有效来源',current,'/',len(coverage),'，含品牌目录和索引',parsed,'，可读资讯源',sourceok,'/',len(read),file=f)
            print('\n|品牌|本轮主要来源|条目数|\n|---|---|---:|',file=f)
            for k,c in coverage.items():print('|',k,'|',c['kind'],'|',c['count'] if c['ok'] else '—','|',file=f)
if __name__=='__main__':
    if '--check-day' in sys.argv:check_day()
    elif '--verify-pages' in sys.argv:verify_pages(os.environ['EXPECTED_REVISION'])
    else:main()
