"""Public mainland directories. No network requests.

Chaumet's national index contains all store paths. Dior and Cartier national
pages only supply direct addresses for single-location areas. Feed the city
pages to the same parsers for titled boutiques. Chanel returns a local search
radius. Missing records in any of these feeds are not proof of closure.
"""
import html
import json
import re
from urllib.parse import quote, unquote

_OMIT = re.compile(r'快闪|限时|临时|工坊|沙龙|餐饮|美妆店|pop[- ]?up|temporary|café|restaurant|atelier|salon|retailer|第三方', re.I)
_REMOTE = re.compile(r'香港|澳门|澳門|台湾|台灣|台北|高雄|台中|maca[ou]|hong[- ]?kong|taiwan|taipei|kaohsiung', re.I)


def _clean(s):
    return ' '.join(html.unescape(re.sub('<[^>]+>', ' ', s)).split())


def _rows(records):
    out = {}
    for name, url, city, addr in records:
        name, city, addr = map(_clean, (name, city, addr))
        if not name or not city or _REMOTE.search(city) or _OMIT.search(name+' '+addr):
            continue
        url = quote(unquote(url), safe=':/.+,-_')
        out[url] = {'name':name, 'url':url, 'city':city.removesuffix('市'), 'address':addr}
    return list(out.values())


def parse_chanel(source):
    """One record per returned fashion boutique, not all Chinese stores."""
    rows = []
    for start in re.finditer(r'\{\s*"url"\s*:\s*"https://www\.chanel\.cn/cn/storelocator/store/', source):
        try:
            record, _ = json.JSONDecoder().raw_decode(source, start.start())
        except ValueError:
            continue
        addr = record.get('address') or {}
        if addr.get('addressCountry') != 'CN' or not record.get('chanelBoutique'):
            continue
        if 'FASHION' not in (record.get('categories') or []):
            continue
        rows.append((record.get('name',''), record['url'], addr.get('addressLocality',''), addr.get('streetAddress','')))
    return _rows(rows)


def _display(slug):
    return unquote(html.unescape(slug)).replace('-', ' ').strip().title()


def parse_chaumet(source):
    # Yext supplies official street slugs, not separate front-of-house names.
    # Permanent shops can have internal IDs containing 'temp'. Only the
    # known temporary IFC unit and explicitly named pop-ups are excluded.
    rows = []
    for slug, city, address in re.findall(
            r'"slug":"(en/[^"/]+/([^"/]+)/([^"/]+))"', unquote(html.unescape(source))):
        if address.endswith('--cn22') and 'shanghai-ifc' in address:
            continue
        label = _display(address.split('--')[0])
        rows.append(('Chaumet '+_display(city)+' '+label, 'https://stores.chaumet.com/'+slug,
                     _display(city), label))
    return _rows(rows)


def _links(source):
    for path, count in re.findall(r'class="Directory-listLink" href="([^"]+)"[^>]*data-count="\(?(\d+)\)?"', source):
        if int(count) == 1:
            yield unquote(html.unescape(path)).lstrip('./')


def parse_cartier(source):
    # Branch-level addresses only. Never convert a province or city into a shop.
    rows = []
    for path in _links(source):
        parts = path.split('/')
        if len(parts) == 5 and parts[0:2] == ['en_us','china']:
            city, address = map(_display, parts[-2:])
            rows.append(('Cartier '+city+' '+address, 'https://stores.cartier.com/'+path, city, address))
    return _rows(rows)


def parse_dior(source):
    rows = []
    for path in _links(source):
        parts = path.split('/')
        if len(parts) < 4 or parts[:2] not in (['zh_cn','中国'], ['en_int','china']):
            continue
        city = _display(parts[2]).removesuffix(' Deji')
        addr = _display(' '.join(parts[3:]))
        host = 'www.dior.cn' if path.startswith('zh_cn/') else 'www.dior.com'
        rows.append(('Dior '+city+' '+addr, 'https://'+host+'/fashion/stores/'+path, city, addr))
    for card in re.split(r'<(?:article|div) class="Teaser Teaser--', source)[1:]:
        link = re.search(r'class="Teaser-titleLink" href="([^"]+)"[^>]*>(.*?)</a>', card, re.S)
        if not link or not re.search(r'Teaser-locationType">(?:迪奥精品店|Dior Boutique)<', card, re.I):
            continue
        path = unquote(html.unescape(link[1])).lstrip('./')
        if not re.match(r'(zh_cn/中国|en_int/china)/[^/]+/', path):
            continue
        city = re.search(r'class="c-address-city">([^<]+)', card)
        addr = ' '.join(re.findall(r'class="c-address-street-\d+">([^<]+)', card))
        host = 'www.dior.cn' if path.startswith('zh_cn/') else 'www.dior.com'
        rows.append((link[2], 'https://'+host+'/fashion/stores/'+path,
                     city[1] if city else _display(path.split('/')[2]), addr))
    return _rows(rows)


ADAPTERS = {'尚美巴黎':parse_chaumet, '香奈儿':parse_chanel, '迪奥':parse_dior, '卡地亚':parse_cartier}
PARTIAL = frozenset({'香奈儿', '迪奥', '卡地亚'})
