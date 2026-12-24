"""Run per-brand public retail listings + independently observed project directories.
The evidence types stay separate: a backup listing can never retire an existing shop.
"""
import collections, concurrent.futures as cf, html, json, re, subprocess, threading, time
from pathlib import Path
from urllib.parse import urlsplit, urlencode, unquote
import cross79, fashion79, special79, watch79, jewels79
PROVIDERS=(fashion79,special79,watch79,jewels79)
REGISTRY={k:o for o in PROVIDERS for k in o.SOURCES}
INDEX={'瑞克·欧文斯','尚美巴黎','杰尼亚','汤姆·布朗','巴尔曼','海瑞温斯顿','爱彼','劳力士','江诗丹顿','缪缪','迪奥'}
TYPES=['官网目录','官网店页','索引','图卡','官网零店','商场','行业']
# Only fetch links set in code, reviewed first-party store URLs, or same-origin pagination.
def good(s):
    return bool(s and not re.search(r'<title[^>]*>[^<]{0,110}(Access Denied|Forbidden|Just a moment|403|404|Please Verify|CAPTCHA|安全验证|Page Not Found|under maintenance|we will be back|access blocked|not available|denied|机器人|维护中)',s[:20000],re.I))
def send(u,body,base):
    mime='application/json' if isinstance(body,str) else 'application/x-www-form-urlencoded'
    data=body if isinstance(body,str) else urlencode(body)
    proc=subprocess.run(['curl','-fsS','--proto','=https','--compressed','--connect-timeout','5','--max-time','15','--max-filesize','9000000','-A','Mozilla/5.0 (compatible; RetailDirectoryMonitor/2.0; +'+base+')','-H','Content-Type: '+mime,'--data',data,'--',u],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=19)
    return '' if proc.returncode else proc.stdout.decode('utf8',errors='replace')
def pairs(data):
    return {k:[r for r in data['rows'] if r[0]==k and r[1]=='在列']for k in (b['cn'] for b in data['brands'])}
def detailed(k,raw,url,city,project):
    # Require a first-party, single-store identity and an actual address in this response.
    if not good(raw):return []
    read=re.sub(r'<(script|style)\b.*?</\1>',' ',raw,flags=re.I|re.S)
    read=html.unescape(re.sub(r'<[^>]+>',' ',read))
    read=' '.join(read.split())
    title=re.search(r'<(?:h1|title)\b[^>]*>(.{2,300}?)</(?:h1|title)>',raw,re.I|re.S)
    if title:
        title=' '.join(html.unescape(re.sub('<[^>]+>',' ',title[1])).split())
    if not title or len(title)<4:return []
    if re.search('维修|快闪|临时|美妆|美容|香水|眼镜|已闭店|暂停营业|out of service|closed permanently|access denied|error|not found',title,re.I):return []
    if k=='布里奥尼' and urlsplit(url).hostname=='www.brioni.com':
        # Country selector sometimes changes the page title. Require an exact
        # branch-level address, city and store phone in the actual page body.
        physical={
           '上海':('上海|shanghai','32.{0,20}zhongshan|中山东一路32号','2163292956'),
           '北京':('北京|beijing','D2021','1085999089'),
           '成都':('成都|chengdu','L130','2886626762'),
           '杭州':('杭州|hangzhou','B321','57185231699'),
           '深圳':('深圳|shenzhen','L296','75525111217'),
           '西安':("西安|xi.?an",'B2008','2983698583')}
        if city not in physical:return []
        town,addr,tel=physical[city]
        if (re.search(town,read,re.I) and re.search(addr,read,re.I) and '86'+tel in re.sub(r'\D','',read)
             and re.search('opening hours|营业时间|book an appointment|request an appointment|预约',read,re.I)):
            return [dict(name=project+' · Brioni',city=city,url=url,address='',channel='官网店页')]
        return []
    short=project.removeprefix(city)
    tokens=[short,short.replace('购物中心','').replace('广场','')]
    if city in title and any(len(t)>=2 and t in title for t in tokens) and city in read and re.search(r'(路|街|大道|道|巷)\s*\d+|门店地址|店铺地址|营业时间|营业时段',read):
        return [dict(name=title[:96],city=city,url=url,address='',channel='官网店页')]
    return []

def distinct(cards):
    # Prefer one card for the same brand in a landlord directory.
    return list({('mall',c['mall']) if c.get('mall') else (c['name'],c['city'],c['url'].split('#')[0]):c for c in cards}.values())
class Fetch:
    def __init__(self,m):
        self.m=m
        self.cutoff=time.monotonic()+305
        self.throttle=collections.defaultdict(lambda:threading.BoundedSemaphore(2))
        self.cached={}
        self.lock=threading.Lock()
    def get(self,url,post=None):
        if not self.m.sane(url) or self.m.OFFLINE:return ''
        key=(url,str(post))
        host=urlsplit(url).hostname
        with self.lock:
            existing=self.cached.get(key)
            if not existing:self.cached[key]=future=cf.Future()
        if existing:return existing.result()
        content=''
        try:
            with self.throttle[host]:
                if time.monotonic()<=self.cutoff:
                    content=self.m.geturl(url,20500000) if post is None else send(url,post,self.m.BASE)
                    if not good(content):content=''
                    if not content and not post and time.monotonic()<self.cutoff and host in ('www.iwc.cn','shop.xbiao.com','www.lphj.com','www.taikoohui.com','schiaparelli.com'):
                        time.sleep(0.4)
                        content=self.m.geturl(url,20500000)
                        if not good(content):content=''
        except Exception as e:print('Directory unavailable',host,type(e).__name__,flush=True)
        finally:future.set_result(content)
        return content
def collect(m,d,render_job=None):
    pool=Fetch(m)
    brands={b['cn']:b for b in d['brands']}
    if set(brands)!=(set(REGISTRY)|set(m.AD)):raise RuntimeError('Every sample brand requires a locator provider')
    names=cross79.keymap(d['brands'])
    rows=pairs(d)
    retrieved={k:collections.defaultdict(list)for k in brands}
    attempted=collections.Counter()
    read=collections.Counter()
    verified_zero={}
    press={}
    rendered={}
    def load_rendered():
        for name in ('fashion79','special79','jewels79'):
            path=Path(name+'.json')
            if path.exists():
                try:
                    snap=json.loads(path.read_text())
                    if isinstance(snap,dict):rendered.update(snap)
                except (ValueError,OSError):print('Incomplete rendering',name)
    if render_job is None:load_rendered()
    def execute(fn,items):
        # Distribute work across hosts before opening concurrent connections.
        bins=collections.defaultdict(list)
        for job in items:bins[urlsplit(job[1]).hostname].append(job)
        seq=[jobs[i] for i in range(max(map(len,bins.values()),default=0)) for jobs in bins.values() if i<len(jobs)]
        with cf.ThreadPoolExecutor(max_workers=11) as ex:
            for item,res in zip(seq,ex.map(fn,seq)):
                yield item,res
    def accept(k,values,kind,src):
        for v in values or []:
            if not isinstance(v,dict) or not v.get('name') or not m.sane(v.get('url','')):continue
            target=v.get('channel') or kind
            if target not in TYPES:continue
            r={f:str(v.get(f) or '').strip() for f in ['name','address','city','url','mall']}
            if re.search(r'香港(?![中东西]?路)|澳门|澳門|台湾|台灣|台北|hong[ -]?kong|taiwan|taipei|maca[ou]',r['city'],re.I):continue
            if re.search(r'快闪|美妆|眼镜专营|化妆品|香水与美容|pop[- ]?up|permanently closed',r['name'],re.I):continue
            if not r['name'] or len(r['name'])>250:continue
            r['origin']=src
            retrieved[k][target].append(r)
    def get_one(entry):
        k,u,mode,post=entry
        try:
            if mode=='legacy':
                if k=='布里奥尼' and not m.OFFLINE:
                    if k in rendered and good(rendered[k]):
                        render_cards=m.AD[k](rendered[k])
                        if render_cards:
                            print('Brioni: mainland dynamic directory cards',len(render_cards))
                            return render_cards
                    raw=m.geturl(u.rstrip('/')+'/',12000000)
                    if good(raw):
                        cards=m.AD[k](raw)
                        if cards:return cards
                return m.scan(('sources',k,u))[1]
            if mode=='press':return m.scan(('press',k,u))[1]
            s=pool.get(u,post) if mode!='render' else rendered[k]
            if not s:return None
            if mode=='project':return cross79.project_cards(s,u,names)
            if mode=='backup':return cross79.supplement(s,u)
            if mode=='industry':return cross79.industry(k,s,d['cities'])
            if mode=='detail':
                if k=='沛纳海':return watch79.parse(k,s,u)
                if k=='香奈儿':
                    cards=m.AD[k](s)
                    for match in re.finditer(r'<script[^>]*application/ld\+json[^>]*>(.*?)</script>',s,re.I|re.S):
                        try:obj=json.loads(match[1])
                        except ValueError:continue
                        if not isinstance(obj,dict) or obj.get('@type')!='Store' or obj.get('url','').rstrip('/')!=u.rstrip('/'):continue
                        adr=obj.get('address') or {}
                        title=obj.get('name','')
                        if adr.get('addressCountry')=='CN' and adr.get('streetAddress') and '精品店' in title and not re.search('腕表|美妆|香水|眼镜|珠宝|美容',title):
                            cards.append(dict(name=title,city=adr['addressLocality'],address=adr['streetAddress'],url=u))
                    return cards
                if k=='卡地亚':
                    city=re.search(r'itemprop="addressLocality" content="([^"]+)"',s)
                    addr=re.search(r'itemprop="streetAddress" content="([^"]+)"',s)
                    if city and addr and '/china/' in u and 'country="cn"' in s.lower():
                        return [dict(city=html.unescape(city[1]),address=html.unescape(addr[1]),name='Cartier '+html.unescape(addr[1]),url=u)]
                    return []
                return detailed(k,s,u,*detail_map[(k,u)])
            provider=REGISTRY[k]
            cards=provider.parse(k,s,u)
            if hasattr(provider,'confirmed_empty') and provider.confirmed_empty(k,s,u) and not cards:return 'zero'
            if hasattr(provider,'follow'):
                urls=provider.follow(k,s,u) or []
                for nxt in list(dict.fromkeys(urls))[:35]:
                    if not m.sane(nxt) or urlsplit(nxt).netloc!=urlsplit(u).netloc:continue
                    q=pool.get(nxt)
                    if q:cards+=provider.parse(k,q,nxt)
            return cards or []
        except Exception as e:
            print('Parsing failed',k,mode,type(e).__name__,flush=True)
            return None
    work=[]
    for k,b in brands.items():
        if k in m.AD:work.append((k,b['source'],'legacy',None))
        if k in REGISTRY:
            sv=REGISTRY[k]
            if k in rendered or render_job is not None:work.append((k,sv.SOURCES[k][0],'render',None))
            for u in sv.SOURCES[k]:
                post=sv.post_request(k,u) if hasattr(sv,'post_request') else None
                if k in m.AD and u==b['source']:continue
                work.append((k,u,'directory',post))
            if hasattr(sv,'post'):
                for u,form in sv.post(k) or []:work.append((k,u,'directory',form))
    work+=[('布里奥尼',u,'backup',None) for u in cross79.BRIONI]
    work+=[(k,u,'press',None) for k,u in m.PRESS.items()]
    work+=[('',u,'project',None) for u in cross79.PROJECTS]
    work+=[(k,'https://shop.xbiao.com/'+slug+'/','industry',None) for k,slug in cross79.WATCHES.items() if k in brands]
    def process(batch,preloaded=None):
        cached=preloaded or {}
        def read_once(job):
            return cached.pop(id(job)) if id(job) in cached else get_one(job)
        for (k,u,mode,post),res in execute(read_once,batch):
            if mode=='press':
                press[k]=res
                continue
            if mode=='project':
                for brand,card in (res or {}).items():
                    if brand in brands:accept(brand,[card],'商场',u)
                continue
            attempted[k]+=1
            if res is None:continue
            read[k]+=1
            if res=='zero':
                verified_zero[k]=u
                continue
            if not isinstance(res,list):continue
            kind={'detail':'官网店页','industry':'行业'}.get(mode,'官网目录')
            if mode=='legacy' and k in INDEX:kind='索引'
            if k=='欧米茄' and retrieved[k].get('官网目录'):continue
            if k in ('积家','罗杰杜彼') and retrieved[k].get('官网目录'):continue
            accept(k,res,kind,u)
    def details(k,b):
        # A dated schedule across individual brand URLs covers every known store over time.
        candidates=list({r[9].split('#')[0]:(r[2],r[3]) for r in rows[k] if m.sane(r[9]) and
          (urlsplit(r[9]).hostname==urlsplit(b['source']).hostname or (k=='布里奥尼' and urlsplit(r[9]).hostname=='www.brioni.com')) and r[9].split('#')[0]!=b['source'] and '.pdf' not in r[9].lower()}.items())
        if not candidates:return
        count=48 if k in {'布里奥尼','沛纳海','香奈儿','卡地亚'} else (2 if retrieved[k].get('索引') else 5)
        start=(m.now.date().toordinal()*count)%len(candidates)
        for u,cp in (candidates[start:]+candidates[:start])[:count]:
            u=u.replace(' ','%20')
            yield u,cp
    # Fetch static pages in parallel with Chromium. Merge only after rendering
    # finishes, in the original priority order (especially Omega's full list).
    preloaded={}
    if render_job is not None:
        static=[j for j in work if j[2]!='render' and
                not (j[2]=='legacy' and j[0] in ('古驰','布里奥尼'))]
        # These two brands always use individual stores. Prefetch exactly the
        # same URLs in the shared, host-limited cache while directories load.
        warm=[u for k in ('香奈儿','卡地亚') for u,cp in details(k,brands[k])]
        with cf.ThreadPoolExecutor(max_workers=4) as warmer:
            tickets=[warmer.submit(pool.get,u) for u in warm]
            preloaded={id(job):cards for job,cards in execute(get_one,static)}
            for ticket in tickets:ticket.result()
        print('Static checks completed:',len(static),'requests',flush=True)
        render_job.result()
        load_rendered()
        work=[job for job in work if job[2]!='render' or job[0] in rendered]
    process(work,preloaded)
    # Retry failures independently. A second, different city listing is preferable to an empty result.
    repeats=[]
    for k,values in retrieved.items():
        if not any(values.values()) and k not in verified_zero:
            if k in cross79.WATCHES:
                root='https://shop.xbiao.com/'+cross79.WATCHES[k]+'/'
                repeats.extend((k,root+c+'/','industry',None) for c in ('shanghai','beijing','guangdong','sichuan'))
            if k in m.AD:repeats.append((k,brands[k]['source'],'legacy',None))
    process(repeats)
    detail_map={}
    todo=[]
    for k,b in brands.items():
        if (retrieved[k].get('官网目录') and k not in {'香奈儿','卡地亚'}) or k in verified_zero:continue
        for u,cp in details(k,b):
            detail_map[k,u]=cp
            todo.append((k,u,'detail',None))
    process(todo)
    for k in ('香奈儿','卡地亚'):
        by=retrieved[k]
        unique={unquote(v['url'].split('#')[0].rstrip('/')):v for v in by.get('官网目录',[])}
        for v in by.pop('官网店页',[]):
            key=unquote(v['url'].split('#')[0].rstrip('/'))
            if key not in unique:unique[key]=v
        if unique:by['官网目录']=list(unique.values())
    for k,by in retrieved.items():
        for ch,vals in by.items():by[ch]=distinct(vals)
    # One final isolated retry for previously failed feeds. Do not reuse failed responses.
    missed={k for k in brands if not any(retrieved[k].values()) and k not in verified_zero}
    if missed and not m.OFFLINE and time.monotonic()<pool.cutoff-30:
        pool.cached={key:v for key,v in pool.cached.items() if v.result()}
        # Retry both independent sources and failed mall pages on a partial outage.
        process([job for job in work+todo if
            (job[0] in missed and job[2] not in ('press','render')) or
            (job[2]=='project' and (job[1],str(None)) not in pool.cached)])
        for k in missed:
            for ch,vals in retrieved[k].items():retrieved[k][ch]=distinct(vals)
    assert set(attempted)==set(brands)
    return retrieved,verified_zero,attempted,read,press

def classify_run(m,values,prev):
    """Report only this poll. A prior success supplies a date, never this poll's cards."""
    obs,zero,attempted,read,press=values
    prior=prev.get('coverage',{})
    coverage={}
    primary={}
    for k,channels in obs.items():
        levels=[t for t in TYPES if channels.get(t)]
        if '索引' in levels and levels[0]=='官网店页':levels.remove('官网店页');levels.insert(1,'官网店页')
        if k in zero and not levels:levels=['官网零店']
        mode=levels[0] if levels else '未取得'
        rows=channels.get(mode,[])
        last=prior.get(k,{})
        digest=m.uid(m.serial(sorted((v['name'],v['city'],v['address'],v['url'].split('#')[0]) for v in rows))) if levels else ''
        changed=bool(digest and last.get('kind')==mode and last.get('fingerprint') and last['fingerprint']!=digest)
        entry=dict(kind=mode,ok=bool(levels),count=len(rows) if levels else None,
            checked=m.stamp,lastGood=m.stamp if levels else last.get('lastGood',''),
            fingerprint=digest,changed=changed,attempts=attempted[k],
            url=rows[0]['url'] if rows else zero.get(k,''),
            channels={t:len(channels.get(t,[])) for t in levels})
        if rows:
            entry['sample']=rows[0]['name'][:78]
            entry['origin']=rows[0]['origin']
        if not levels:entry['reason']='未提取有效店铺' if read.get(k,0) else '来源暂不可读'
        coverage[k]=entry
        # Never mix malls, industry reports, a rotating detail sample or images with full lists.
        authoritative=next((t for t in ('官网目录','索引') if channels.get(t)),None)
        if authoritative:
            primary[k]=channels[authoritative]
    return {**press,**primary},coverage
