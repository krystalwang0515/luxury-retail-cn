"""Mainland boutique directories. Input is a saved HTML response, with no network I/O."""
import html
import json
import re
from urllib.parse import unquote, urljoin, urlsplit

_FLAGS = re.I | re.S
_REJECT = re.compile(
    r"快闪|快閃|限时店|限時店|美妆|美妝|专柜|專櫃|时光天地|time\s*vall|"
    r"popup|pop[- ]up|beauty boutique|perfume|service centre|service center|"
    r"澳[门門](?!路)|香港(?![中东西]?路)|台湾(?!路)|台灣|台北(?!路)|高雄|台中|hong[- ]?kong(?! road)|maca[ou](?! road)|taiwan|taipei|cotai", re.I)
_CITIES = re.compile(
    r"Beijing|Shanghai|Shenzhen|Guangzhou|Hangzhou|Chengdu|Wuhan|Nanjing|"
    r"Xian|Xi'an|Shenyang|Suzhou|Sanya|Chongqing|Tianjin|Qingdao|Hangzhou|"
    r"Dalian|Changsha|Ningbo|Xiamen|Jinan|Haikou|Wuxi|Zhengzhou|Harbin|Kunming|Fuzhou", re.I)


def _text(s):
    return ' '.join(html.unescape(re.sub(r"<[^>]*>", " ", s or '')).split())


def _items(rows):
    result, seen = [], set()
    for name, url, city, addr in rows:
        name, city, addr = map(_text, (name, city, addr))
        url = html.unescape(url).strip()
        key = (name.casefold(), city.casefold(), addr.casefold())
        if (not name or key in seen or _REJECT.search(' '.join(key))
                or urlsplit(url).scheme != 'https' or not urlsplit(url).hostname):
            continue
        seen.add(key)
        result.append(dict(name=name, url=url, city=city, address=addr))
    return result


def _find(p, s):
    m = re.search(p, s, _FLAGS)
    return m.group(1).strip() if m else ''


def _city(url):
    return unquote(urlsplit(url).path.rstrip('/').split('/')[-2]).replace('-', ' ').title()


def parse_jlc(source):
    rows = []
    for block in re.split(r'<h4\b[^>]*class="[^"]*boutique-card__title[^"]*"[^>]*>', source, flags=_FLAGS)[1:]:
        # Limit the search to this card so a missing link never borrows another boutique's URL.
        block = re.split(r'<(?:li|div)\s[^>]*class="(?:store-cards-list__item|boutique-card)"', block)[0]
        name = _text(block.split('</h4>')[0])
        addr = _text(_find(r'<address\b[^>]*>(.*?)</address>', block))
        url = _find(r'href="((?:https://www\.jaeger-lecoultre\.com)?/[^"]*boutiques/asia/china/[^"/]+/[^"]+)"', block)
        if not re.search(r'专[营卖]店|精品店|Jaeger-LeCoultre Boutique|海口美蘭機場店', name + ' ' + addr, re.I):
            continue
        url = urljoin('https://www.jaeger-lecoultre.com/', url or '/sg-sc/boutiques/asia/china')
        city = _find(r'([\u4e00-\u9fff]{2,8})市?\s*[,，]\s*中国$', addr).rstrip('市店') or _city(url)
        if '江阴' in addr:
            city = '江阴'
        rows.append((name, url, city, addr))
    return _items(rows)


def parse_piaget(source):
    rows = []
    for block in source.split('class="boutique-card"')[1:]:
        name = _find(r'<h2[^>]*boutique-card__title[^>]*>([^<]+)', block)
        url = _find(r'href="(https://www\.piaget\.com/[^"]*/china/[^"]+)"', block)
        if url and name.lower().startswith('piaget boutique'):
            city = _city(url)
            if city == 'China':
                city = _find(r'Piaget Boutique[ -]+([A-Za-z]+)', name)
            if 'Jiangyin' in name:
                city = 'Jiangyin'
            rows.append((name, url, city, _find(r'boutique-card__description">(.*?)</div>', block)))
    return _items(rows)


def parse_qeelin(source):
    # Only the LD+JSON collection for mainland China. Merge same-mall formats.
    rows = {}
    url = 'https://www.qeelin.com/sc/qeelin/stores'
    for m in re.finditer(r'\{\s*"@type"\s*:\s*"JewelryStore"', source):
        try:
            item, _ = json.JSONDecoder().raw_decode(source, m.start())
        except ValueError:
            continue
        name = _text(item.get('name'))
        addr = _text((item.get('address') or {}).get('streetAddress'))
        if not name or re.search(r'^\+(?!86)', str(item.get('telephone', ''))):
            continue
        city = _find(r'^([\u4e00-\u9fff]+?)\s*[-–—]', name) or _find(r'^([\u4e00-\u9fff]+?)市', addr)
        if city == '深圳湾':
            city = '深圳'
        if not city and name.startswith('天津'):
            city = '天津'
        key = re.sub(r'\s|[-–—]|高级精品店', '', name)
        if key not in rows or len(rows[key][0]) > len(name):
            rows[key] = (name, url, city, addr)
    return _items(rows.values())


def parse_blancpain(source):
    rows = []
    for m in re.finditer(r'\{"id":\d+,"field_pos_dynamics_id"', source):
        try:
            item, _ = json.JSONDecoder().raw_decode(source, m.start())
        except ValueError:
            continue
        name = item.get('title') or ''
        if (item.get('country_code') != 'CN' or not ('point of sale' in item.get('type', []) or re.search('专卖店|Boutique|盛时表行南宁万象城店', name, re.I))
                or '沈阳国际名表珠宝中心' in name or not (item.get('url') or '').startswith('/')):
            continue
        rows.append((name, urljoin('https://www.blancpain.com/', item['url']), (item.get('city') or '').strip().removesuffix(' 中国').removesuffix('市').replace('Nan Ning Shi', '南宁'),
                     ' '.join(filter(None, (item.get('address_1'), item.get('address_2'))))))
    return _items(rows)


def parse_lange(source):
    rows = []
    for card in source.split('page-push-card--boutique')[1:]:
        url = _find(r'href="(https://www\.alange-soehne\.com/[^"]*/china/[^"/]+/[^"]+)"', card)
        if url:
            rows.append((_find(r'page-push-card__title[^>]*>([^<]+)', card),
                         url, _city(url).removesuffix(' Deji'), ''))
    return _items(rows)


def parse_roger(source):
    rows = []
    for url, name, address in re.findall(
            r'<a\s+href="(https://www\.rogerdubuis\.com/boutiques/(?:asia/)?china/[^"/]+/[^"]+)"'
            r'[^>]*class="[^"]*expand-target[^"]*"[^>]*>([^<]+)</a>\s*([^<]*)', source, _FLAGS):
        rows.append((name, url, _city(url), address))
    return _items(rows)


def parse_patek(source):
    rows = []
    for block in source.split('</button>'):
        name = _find(r'<h3[^>]*>(Patek Philippe Maison [^<]+)</h3>', block)
        if name and _CITIES.fullmatch(name.removeprefix('Patek Philippe Maison ')):
            rows.append((name, 'https://www.patek.com/en/points-of-sale/asia/china-mainland',
                         name.removeprefix('Patek Philippe Maison '), _find(r'<p[^>]*_address"[^>]*>(.*?)</p>', block)))
    return _items(rows)


def parse_richard(source):
    rows = []
    for block in source.split('slug:"')[1:]:
        slug = block.split('"', 1)[0]
        if not re.fullmatch(r'[A-Za-z0-9-]*china-[a-z-]+', slug):
            continue
        m = re.search(r'name:"([^"]+)",country:[^,]*,city:"([^"]+)",address:("(?:[^"\\]|\\.)*")', block)
        if m and _CITIES.fullmatch(m[2]) and 'richard mille' in m[1].lower():
            rows.append((m[1], 'https://www.richardmille.com/storelocator/' + slug, m[2], json.loads(m[3])))
    return _items(rows)


def parse_garrard(source):
    rows = []
    for tr in re.findall(r'<tr\b[^>]*>(.*?)</tr>', source, _FLAGS):
        fields = [_text(td) for td in re.findall(r'<td\b[^>]*>(.*?)</td>', tr, _FLAGS)]
        if len(fields) >= 3 and fields[0].startswith('China, ') and fields[2] == 'Garrard Boutique':
            rows.append((fields[2] + ' ' + fields[0], 'https://www.garrard.com/pages/stores/',
                         fields[0].removeprefix('China, '), fields[1]))
    return _items(rows)


def parse_vhernier(source):
    rows = []
    for name, addr in re.findall(r'boutique-item__title">\s*([^<]+)</h3>\s*<p class="boutique-item__address">(.*?)</p>', source, _FLAGS):
        if _CITIES.fullmatch(name.strip()):
            rows.append((name.strip() + ' ' + _text(addr.split('<br')[0]), 'https://www.vhernier.com/en-us/pages/boutiques',
                         name.strip().title(), addr))
    return _items(rows)


def parse_chopard(source):
    # Multi-brand and unlabelled resellers require separate corroboration.
    rows = []
    for block in source.split('</li>'):
        path = _find(r'href="(/zh-cn/store-locator/allstores/asiaoceania/china/[^"/]+/[^"]+\.html)"', block)
        if not path:
            continue
        name = _text(_find(r'<h3[^>]*>([^<]+)', block))
        addr = _text(_find(r'<address[^>]*>(.*?)</address>', block))
        if '亨吉利世界名表中心' in addr:
            continue
        if not re.search(r'Chopard Boutique|萧邦精品店|^WUHAN SKP$', name, re.I):
            if 'Chopard Boutique' not in addr:
                continue
            name = name + ' ' + addr.split(',')[0]
        city = _city(path).removesuffix(' City').replace('Xi An', 'Xian')
        if '?' in city:
            city = _find(r'(?i)(Shanghai|Wuhan)', name).title()
            path = '/zh-cn/store-locator/allstores/asiaoceania/china.html'
        if '石家庄' in name:
            city = '石家庄'
        rows.append((name, urljoin('https://www.chopard.cn/', path), city, addr))
    return _items(rows)


ADAPTERS = {
    '积家': parse_jlc, '伯爵': parse_piaget, '麒麟珠宝': parse_qeelin,
    '宝珀': parse_blancpain, '朗格': parse_lange, '罗杰杜彼': parse_roger,
    '百达翡丽': parse_patek, '理查米尔': parse_richard, '杰拉德': parse_garrard,
    'Vhernier': parse_vhernier, '萧邦': parse_chopard,
}
