# 行程表 PDF → 每日行程 JSON（GitHub Actions 每天跑）
# 做什麼：讀公司行程表 PDF 裡的原文（不改寫），拆成每天的路線／景點介紹／三餐／住宿，
#         另外抓航班、團費包含／不含、單房差、推薦自費；照片先用行程表裡的，沒有的那天用維基共享資源（標作者與授權）。
# 輸出：itin/<PDF檔案ID>.json、itin/img/<PDF檔案ID>/*.webp、itin/index.json（版本，沒改版就不重讀）
import hashlib, sys, os, re, io, json, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from itin_core import pymupdf, clean, rows_of, parse_days, DAY, DAY_PRE, DAYX, lab_of, cnum

V = 8   # 改了解析規則就加 1，全部重讀
FX = 2  # 只想讓「之前拆不成功」的重讀一次，就加 1（1/2：全形數字第６天、航班表的第1天第14天、標籤歪掉）

def norm_digits(s):
    return re.sub('[０-９]', lambda c: chr(ord(c.group()) - 0xFEE0), s)

def row_text(r):
    return ' '.join(i[3] for i in r['items']).strip()

def is_day_label(i):
    return i[1] < DAYX and lab_of(i)

def first_day_index(rows):
    for k, r in enumerate(rows):
        if not r.get('pre') and any(is_day_label(i) for i in r['items']): return k
    return None

# ---------- 航班 ----------
FLT = re.compile(r'\b([A-Z][A-Z0-9]|[0-9][A-Z])\s?-?\s?\d{2,4}\b')
TIME = re.compile(r'\d{1,2}:?\d{2}\s*[~\-－～]\s*\d{1,2}:?\d{2}|\d{1,2}:\d{2}')
def parse_flights(rows, k0):
    end = k0 if k0 is not None else min(len(rows), 60)
    hk = next((k for k in range(end) if '航空公司' in row_text(rows[k])), None)
    if hk is None: return None
    head = list(rows[hk]['items']); cols = [i[1] for i in head]
    out, notes = [], []
    for k in range(hk + 1, end):
        r = rows[k]; t = row_text(r)
        if r['p'] - rows[hk]['p'] > 1: break
        if re.match(r'^[★●※＊]', t):
            if len(notes) < 3 and len(t) < 90: notes.append(clean(t))
            continue
        if not (FLT.search(t) and TIME.search(t)): continue
        cells = [''] * (len(cols) + 1)
        for i in r['items']:
            if i[1] < cols[0] - 25: cells[0] = (cells[0] + ' ' + i[3]).strip(); continue
            c = min(range(len(cols)), key=lambda q: abs(cols[q] - i[1])) + 1
            cells[c] = (cells[c] + ' ' + i[3]).strip()
        out.append([clean(c) for c in cells])
        if len(out) >= 12: break
    if not out: return None
    hd = [''] + [clean(i[3]) for i in head]
    if not any(r[0] for r in out): hd, out = hd[1:], [r[1:] for r in out]
    return {'head': hd, 'rows': out, 'notes': notes}

# ---------- 團費包含／不含、單房差 ----------
HEAD_IN = re.compile(r'^(?:[A-Z][\.、])?\s*(?:團費|費用|以上報價|本團費用|本行程團費)\s*(?:已)?包含\s*[:：]?\s*$')
HEAD_EX = re.compile(r'^(?:[A-Z][\.、])?\s*(?:團費|費用|以上報價|本團費用|本行程團費)\s*(?:不包含|不含|未含)\s*[:：]?\s*$')
STOP = re.compile(r'^(?:[※•●【]|[A-Z][\.、]\S|團費|費用說明|注意|報名|備註|特別|小叮嚀)')
def take_list(rows, k, maxn=14):
    out = []; prev = rows[k]
    for j in range(k + 1, min(len(rows), k + 40)):
        r = rows[j]; t = clean(row_text(r))
        if not t: continue
        if r['p'] != prev['p'] and out and not re.match(r'^\d', t): break
        if r['p'] == prev['p'] and r['y'] - prev['y1'] > 30 and out: break
        if HEAD_IN.match(t) or HEAD_EX.match(t): break
        if STOP.match(t) and out: break
        if t.startswith('★') and out:
            if len(out[-1]) < 200: out[-1] += ' ' + t
            prev = r; continue
        if re.match(r'^\d{1,2}\s*[\.、．]', t) or not out: out.append(t)
        elif len(out[-1]) < 240: out[-1] += t
        prev = r
        if len(out) >= maxn: break
    return [re.sub(r'^\d{1,2}\s*[\.、．]\s*', '', x) for x in out]

def parse_fees(rows, k0):
    inc = exc = None; single = ''
    for k in range(k0 or 0, len(rows)):
        t = clean(row_text(rows[k]))
        if inc is None and HEAD_IN.match(t): inc = take_list(rows, k)
        elif exc is None and HEAD_EX.match(t): exc = take_list(rows, k)
        if not single and re.search(r'單人房|單房', t):
            s = norm_digits(t)
            if re.search(r'\d{4,}|\d,\d{3}', re.sub(r'(?<=\d) (?=\d)', '', s)):
                s = re.sub(r'^[•●★※\s]+|^\d{1,2}\s*[\.、]\s*', '', s)
                single = clean(re.sub(r'(?<=\d) (?=\d)', '', s))[:120]
    return inc or [], exc or [], single

# ---------- 推薦自費 ----------
OPT_HEAD = re.compile(r'(推薦)?自費(項目|活動|行程|專案)|自選(項目|行程)')
def parse_optional(rows, k0):
    ks = [k for k in range(k0 or 0, len(rows)) if OPT_HEAD.search(row_text(rows[k])) and not re.search(r'今日(建議|推薦)自費', row_text(rows[k])) and len(row_text(rows[k])) < 60]
    for k in ks:
        title = clean(row_text(rows[k])).strip('【】')
        hk = next((j for j in range(k + 1, min(k + 5, len(rows))) if len(rows[j]['items']) >= 2 and rows[j]['p'] == rows[k]['p'] and all(len(i[3]) < 16 for i in rows[j]['items'])), None)
        if hk is None: continue
        split = rows[hk]['items'][1][1] - 20
        body = []
        for j in range(hk + 1, min(len(rows), hk + 120)):
            r = rows[j]
            left = [i for i in r['items'] if i[1] < split]
            if left and re.match(r'^[★•●※【]|^\d+\.\s*\S{20,}', left[0][3].strip()): break
            if r['p'] - rows[hk]['p'] > 1: break
            if r['y'] - rows[hk]['y1'] < 16 and all(len(i[3]) <= 4 for i in r['items']): continue   # 表頭第二行（例：「時間」）
            body.append(r)
        names = [j for j, r in enumerate(body) if any(i[1] < split for i in r['items'])]
        if not names: continue
        groups = []
        for j in names:   # 名稱換行的幾行算同一個
            if groups and body[groups[-1][-1]]['y1'] + 14 >= body[j]['y'] and body[j]['p'] == body[groups[-1][-1]]['p']: groups[-1].append(j)
            else: groups.append([j])
        items = []; bi = 0; start_y = body[0]['y']
        for g in groups:
            cy = (body[g[0]]['y'] + body[g[-1]]['y1']) / 2
            bound = 2 * cy - start_y   # 名稱在格子裡上下置中 → 這格下緣 = 2×名稱中心 − 上緣
            name = clean(' '.join(i[3] for j in g for i in body[j]['items'] if i[1] < split))
            lines = []
            while bi < len(body) and (body[bi]['y'] <= bound + 4 or bi in g):
                its = [i for i in body[bi]['items'] if i[1] >= split]
                txt = clean(' ｜ '.join(i[3] for i in its)) if len(its) > 1 else (clean(its[0][3]) if its else '')
                if txt: lines.append(txt)
                bi += 1
            if bi < len(body): start_y = body[bi]['y']
            merged = []
            for x in lines:
                if merged and '｜' not in x and '｜' not in merged[-1] and not re.match(r'^(\d+[\.、]|費用|最低|價格|時間|-|※)', x) and not re.search(r'[。！]$', merged[-1]): merged[-1] += x
                else: merged.append(x)
            price, dur, rest = '', '', []
            for x in merged:   # 價格、時間另外放
                segs = [q.strip() for q in x.split('｜')]
                keep = []
                for q in segs:
                    if not price and re.fullmatch(r'[\d,，]+\s*(台幣|元|USD|美金|歐元|法郎|瑞士法郎|日幣|日圓|韓元|泰銖)(/人)?|(USD|NT\$?|TWD)\s*[\d,]+(/人)?', q): price = q
                    elif not dur and re.fullmatch(r'(約)?\d+(\.\d+)?\s*(分鐘|小時|hr|HR)|半天|全天|一天', q): dur = q
                    else: keep.append(q)
                if keep and not price and re.match(r'^(\d+\s*[\.、])?\s*(活動)?費用\s*[:：]', keep[0]) and len(keep[0]) < 40: price = re.sub(r'^(\d+\s*[\.、])?\s*(活動)?費用\s*[:：]\s*', '', keep.pop(0))
                if keep: rest.append('　'.join(keep))
            if name: items.append({'name': name, 'price': price, 'time': dur, 'lines': rest[:8]})
        if items: return {'title': title, 'items': items[:20]}
    return None

# ---------- 照片：行程表裡的 ----------
def day_labels(rows):
    labs = []
    for r in rows:
        if r.get('pre'): continue
        for i in r['items']:
            if is_day_label(i):
                m = lab_of(i)
                labs.append((r['p'], r['y'], cnum(m.group(1))))
    return labs

def pdf_photos(doc, rows, outdir, rel, maxper=4):
    from PIL import Image
    labs = day_labels(rows)
    if not labs: return {}
    first = labs[0][0]; seen = set(); per = {}
    for pno in range(first, len(doc)):
        for info in doc[pno].get_image_info(xrefs=True):
            x0, y0, x1, y1 = info['bbox']; w, h = x1 - x0, y1 - y0
            xr = info.get('xref') or 0
            if w < 80 or h < 60 or (w > 560 and h > 780) or not xr or xr in seen: continue
            dn = None
            for lp, ly, n in labs:
                if (lp, ly) <= (pno, y0 + 40): dn = n
            if not dn or len(per.get(dn, [])) >= maxper: continue
            seen.add(xr)
            try:
                pix = pymupdf.Pixmap(doc, xr)
                if pix.n - pix.alpha > 3: pix = pymupdf.Pixmap(pymupdf.csRGB, pix)
                im = Image.open(io.BytesIO(pix.tobytes('png'))).convert('RGB')
            except Exception: continue
            if im.width < 300 or im.height < 180: continue
            g = im.convert('L').resize((80, 60)); px = list(g.get_flattened_data() if hasattr(g, 'get_flattened_data') else g.getdata())
            if sum(1 for v in px if v > 235) / len(px) > 0.35: continue   # 價目表、字卡
            if sum(1 for v in px if v < 20) / len(px) > 0.6: continue
            im.thumbnail((960, 960)); os.makedirs(outdir, exist_ok=True)
            fn = f'{dn}-' + hashlib.sha1(im.tobytes()).hexdigest()[:10] + '.webp'   # 檔名跟著圖片內容走：人工確認過的名單不會因為重跑而對錯圖
            im.save(os.path.join(outdir, fn), 'WEBP', quality=68, method=4)
            per.setdefault(dn, []).append({'u': f'{rel}/{fn}', 'src': 'pdf'})
    return per

# ---------- 照片：維基共享資源（行程表沒照片的那天）----------
COUNTRY = {
 '日本': ['Q17'], '韓國': ['Q884'], '泰國': ['Q869'], '越南': ['Q881'], '馬來西亞': ['Q833'], '新加坡': ['Q334'], '印尼': ['Q252'], '峇里': ['Q252'],
 '菲律賓': ['Q928'], '柬埔寨': ['Q424'], '寮國': ['Q819'], '緬甸': ['Q836'], '汶萊': ['Q921'], '沙巴': ['Q833'], '香港': ['Q8646', 'Q148'], '澳門': ['Q14773', 'Q148'],
 '中國': ['Q148'], '大陸': ['Q148'], '台灣': ['Q865'], '杜拜': ['Q878'], '埃及': ['Q79'], '土耳其': ['Q43'], '摩洛哥': ['Q1028'], '印度': ['Q668'], '斯里蘭卡': ['Q854'], '馬爾地夫': ['Q826'],
 '美國': ['Q30'], '加拿大': ['Q16'], '澳洲': ['Q408'], '紐西蘭': ['Q664'], '關島': ['Q16635', 'Q30'], '帛琉': ['Q695'], '蒙古': ['Q711'], '尼泊爾': ['Q837'], '烏茲別克': ['Q265'],
}
EUROPE = ['Q39', 'Q183', 'Q142', 'Q38', 'Q40', 'Q213', 'Q28', 'Q224', 'Q215', 'Q33', 'Q34', 'Q20', 'Q35', 'Q189', 'Q145', 'Q29', 'Q45', 'Q41', 'Q43', 'Q218', 'Q219', 'Q403', 'Q225', 'Q236', 'Q222', 'Q221', 'Q55', 'Q31', 'Q32', 'Q347', 'Q36', 'Q214', 'Q191', 'Q211', 'Q37', 'Q27', 'Q233', 'Q228', 'Q235', 'Q238', 'Q217', 'Q212', 'Q184', 'Q159', 'Q230', 'Q399', 'Q227', 'Q1246']
def allowed_countries(cat, text):
    s = set()
    for k, v in COUNTRY.items():
        if k in (cat or ''): s.update(v)
    if '長程' in (cat or '') or '歐' in (cat or ''): s.update(EUROPE); s.update(['Q30', 'Q16', 'Q408', 'Q664', 'Q79', 'Q878', 'Q1028', 'Q43', 'Q668'])
    if '東南亞' in (cat or ''): s.update(['Q869', 'Q881', 'Q833', 'Q334', 'Q252', 'Q928', 'Q424', 'Q819', 'Q836', 'Q921'])
    if '長程' in (cat or '') or not s:   # 長程團（多國）才把行程表常提到的國家加進來；台灣、大陸不算（報名須知常寫「台灣」）
        for k, v in COUNTRY.items():
            if k not in ('台灣', '中國', '大陸', '香港', '澳門') and text.count(k) >= 3: s.update(v)
    s.discard('Q865')
    return s

UA = {'User-Agent': 'zhaodaole-itinerary/1.0 (+https://zhaodaole.com.tw/privacy.html)'}
class Wiki:
    def __init__(self, cache_path):
        import requests
        self.rq = requests.Session(); self.rq.headers.update(UA)
        self.cache_path = cache_path
        try: self.cache = json.load(open(cache_path))
        except Exception: self.cache = {}
        self.calls = 0
    def save(self):
        json.dump(self.cache, open(self.cache_path, 'w'), ensure_ascii=False)
    def get(self, url, params):
        for t in range(3):
            try:
                self.calls += 1; time.sleep(0.15)
                r = self.rq.get(url, params=params, timeout=20)
                if r.status_code == 200: return r.json()
                if r.status_code in (429, 503): time.sleep(5 * (t + 1))
            except Exception: time.sleep(2)
        return None
    def s2(self, x):
        try:
            if not hasattr(self, '_cc'):
                import opencc; self._cc = opencc.OpenCC('t2s')
            return self._cc.convert(x)
        except Exception: return x
    def qids_ok(self, ids, countries):
        e = self.get('https://www.wikidata.org/w/api.php', {'action': 'wbgetentities', 'ids': '|'.join(ids), 'props': 'claims', 'format': 'json'})
        out = []
        for qid in ids:
            cl = (((e or {}).get('entities') or {}).get(qid) or {}).get('claims') or {}
            p18 = [c['mainsnak']['datavalue']['value'] for c in cl.get('P18', []) if c.get('mainsnak', {}).get('datavalue')]
            p17 = {c['mainsnak']['datavalue']['value'].get('id') for c in cl.get('P17', []) if c.get('mainsnak', {}).get('datavalue')}
            if p17 & countries: out.append((qid, p18))
        return out
    def photo(self, name, countries, hint=''):
        key = 'w3|' + (hint or '') + '|' + name + '|' + ','.join(sorted(countries))
        if key in self.cache: return self.cache[key]
        res = None
        if hint and hint not in name: res = self.wp(hint + ' ' + name, name, countries)   # 先加地名找（例：濟州 東門市場），避免找到別的城市的同名景點
        # ① 維基數據：繁體、簡體名稱都找
        ids = []
        for q in (dict.fromkeys([name, self.s2(name)]) if not res else []):
            d = self.get('https://www.wikidata.org/w/api.php', {'action': 'wbsearchentities', 'search': q, 'language': 'zh', 'uselang': 'zh-tw', 'limit': 5, 'format': 'json', 'type': 'item'})
            ids += [x['id'] for x in (d or {}).get('search', []) if x['id'] not in ids]
        if ids and not res:
            for qid, p18 in self.qids_ok(ids[:8], countries):
                if p18:
                    info = self.commons(p18[0])
                    if info: res = dict(info, q=qid); break
        if not res: res = self.wp(name, name, countries)
        self.cache[key] = res
        return res
    def wp(self, query, name, countries):
        d = self.get('https://zh.wikipedia.org/w/api.php', {'action': 'query', 'list': 'search', 'srsearch': query, 'srlimit': 4, 'format': 'json'})
        titles = [x['title'] for x in ((d or {}).get('query') or {}).get('search', [])]
        ns = self.s2(name)
        def near(t):
            ts = self.s2(re.sub(r'\s*[（(].*$', '', t))
            if len(ts) < 2: return False
            if ts in ns or ns in ts: return True
            common = sum(1 for c in set(ts) if c in ns)
            return common >= max(2, int(0.7 * min(len(set(ts)), len(set(ns)))))
        titles = [t for t in titles if near(t)]
        if not titles: return None
        p = self.get('https://zh.wikipedia.org/w/api.php', {'action': 'query', 'titles': '|'.join(titles), 'prop': 'pageprops|pageimages', 'piprop': 'name', 'ppprop': 'wikibase_item', 'redirects': 1, 'format': 'json'})
        pages = list((((p or {}).get('query') or {}).get('pages') or {}).values())
        pages.sort(key=lambda g: titles.index(g.get('title')) if g.get('title') in titles else 9)
        cand = [(g.get('pageprops', {}).get('wikibase_item'), g.get('pageimage')) for g in pages if g.get('pageimage') and g.get('pageprops', {}).get('wikibase_item')]
        okq = {q for q, _ in self.qids_ok([q for q, _ in cand], countries)} if cand else set()
        for q, img in cand:
            if q in okq:
                info = self.commons(img)   # 只用維基共享資源上的自由授權照片
                if info: return dict(info, q=q)
        return None
    def commons(self, fname):
        d = self.get('https://commons.wikimedia.org/w/api.php', {'action': 'query', 'titles': 'File:' + fname, 'prop': 'imageinfo', 'iiprop': 'url|extmetadata', 'iiurlwidth': 960, 'format': 'json'})
        try:
            pg = next(iter(d['query']['pages'].values())); ii = pg['imageinfo'][0]; md = ii.get('extmetadata', {})
            artist = re.sub(r'<[^>]+>', '', (md.get('Artist') or {}).get('value', '')).strip()[:60]
            lic = (md.get('LicenseShortName') or {}).get('value', '').strip()[:30]
            return {'u': ii.get('thumburl') or ii['url'], 'src': 'wiki', 'by': artist, 'lic': lic, 'page': ii.get('descriptionshorturl') or ii.get('descriptionurl', '')}
        except Exception: return None

SKIP_NAME = re.compile(r'自費|推薦|建議|註|飯店|酒店|機場|空港|免稅|購物|特產|專賣|名店|OUTLET|午餐|晚餐|早餐|自由活動|DIY|體驗|轉機|溫暖的家|^家$|保養品|彩妝')
def candidates(day):
    names = []
    for p in day['desc']:
        for m in re.finditer(r'【([^】]{2,24})】', p): names.append(m.group(1))
        m = re.match(r'^◎\s*([^\s，。:：]{2,14})', p)
        if m: names.append(m.group(1))
    names += re.split(r'→|-\s*\d+\s*[kK][mM]\s*-|(?<=】)\s*-\s*|\+{3}|-{2,}|、', day['route'])
    out = []
    for n in names:
        n = re.split(r'[~～]', n)[-1]   # 「米蘭的精神地標物~米蘭大教堂」→ 米蘭大教堂
        n = re.sub(r'[（(][^）)]*[）)]', ' ', n)
        n = re.sub(r'[【】『』「」《》〝〞★☆◎＋]|\+.*$', ' ', n)
        n = re.sub(r'(含|搭乘|安排|前往|特別|入內|下車|途經|車經|遠眺|參觀|散策|巡禮|漫步|之旅)', ' ', n)
        n = re.sub(r'^\s*\d+\s*', '', n).strip(' -~:：')
        if re.search(r'[一-鿿]', n): n = re.split(r'\s+', n)[0]
        if re.fullmatch(r'[A-Za-z]{1,8}', n): continue
        if 2 <= len(n) <= 14 and not SKIP_NAME.search(n) and n not in out: out.append(n)
    return out[:8]

REJECT = {}
def save_wiki_img(wiki, url, dn, outdir, rel):
    """維基共享資源的照片下載下來自己放（附作者與授權），檔名用內容雜湊，人工確認名單才對得上"""
    from PIL import Image
    try:
        r = wiki.rq.get(url, timeout=30)
        if r.status_code != 200: return None
        im = Image.open(io.BytesIO(r.content)).convert('RGB')
    except Exception: return None
    if im.width < 300 or im.height < 180: return None
    im.thumbnail((960, 960))
    fn = f'w{dn}-' + hashlib.sha1(im.tobytes()).hexdigest()[:10] + '.webp'
    loc = f'{rel}/{fn}'
    if REJECT.get(loc) == 0: return None   # 人工看過、判定放錯的圖不再用
    os.makedirs(outdir, exist_ok=True); im.save(os.path.join(outdir, fn), 'WEBP', quality=68, method=4)
    return loc

def fill_wiki(days, photos, wiki, countries, want=2, hint='', outdir='', rel=''):
    for d in days:
        if photos.get(d['n']): continue
        got = []
        for n in candidates(d):
            r = wiki.photo(n, countries, hint)
            if not r or r['u'] in [g['orig'] for g in got]: continue
            loc = save_wiki_img(wiki, r['u'], d['n'], outdir, rel)
            if loc: got.append(dict(r, u=loc, orig=r['u'], name=n))
            if len(got) >= want: break
        if got: photos[d['n']] = got

# ---------- 一份 PDF ----------
def build_one(pdf_path, file_id, meta, out_root, wiki=None):
    doc = pymupdf.open(pdf_path); rows = rows_of(doc)
    text = '\n'.join(row_text(r) for r in rows)
    days = parse_days(doc, rows)
    k0 = first_day_index(rows)
    flights = parse_flights(rows, k0)
    inc, exc, single = parse_fees(rows, k0)
    opt = parse_optional(rows, k0)
    probs = []
    want = meta.get('days')
    bad = [q for q, d in enumerate(days) if d['n'] != q + 1]
    if want and len(days) == want and len(bad) == 1 and bad[0] and days[bad[0]]['n'] == days[bad[0] - 1]['n']: days[bad[0]]['n'] = bad[0] + 1   # 行程表打錯一個天數（例：第4天寫了兩次）
    if not days: probs.append('抓不到每天的行程')
    if want and days and len(days) != want and not (len(days) == want - 1 and '機上' in days[-1].get('hotel', '')): probs.append(f'天數 {len(days)}≠{want}')   # 夜宿機上、隔天才到 → 行程表少寫一天是正常的
    nums = [d['n'] for d in days]
    if nums and nums != list(range(1, len(nums) + 1)): probs.append('天數不連續')
    for d in days:
        if not d['route']: probs.append(f"第{d['n']}天沒有路線")
        if len(d['meals']) < 2: probs.append(f"第{d['n']}天三餐不完整")
        if not d['hotel']: probs.append(f"第{d['n']}天沒有住宿")
    ok = not probs
    photos = {}
    if ok:
        rel = f'itin/img/{file_id}'; outdir = os.path.join(out_root, 'img', file_id)
        if os.path.isdir(outdir):
            for f in os.listdir(outdir): os.remove(os.path.join(outdir, f))
        photos = pdf_photos(doc, rows, outdir, rel)
        if wiki is not None: fill_wiki(days, photos, wiki, allowed_countries(meta.get('category', ''), text), hint=re.sub(r'[（(].*$', '', meta.get('dest', '') or '').strip(), outdir=outdir, rel=rel)
    for d in days: d['img'] = photos.get(d['n'], [])
    return {'v': V, 'file': file_id, 'name': meta.get('name', ''), 'version': meta.get('version', ''), 'ok': ok, 'probs': probs[:6],
            'days': days if ok else [], 'flights': flights, 'incl': inc, 'excl': exc, 'single': single, 'optional': opt}

# ---------- 全部（GitHub Actions）----------
def main():
    import requests
    api = os.environ['API_URL']; out_root = os.environ.get('OUT', 'itin'); limit = int(os.environ.get('LIMIT', '0') or 0)
    budget = time.time() + float(os.environ.get('MINUTES', '300')) * 60
    os.makedirs(out_root, exist_ok=True)
    idx_path = os.path.join(out_root, 'index.json')
    try: REJECT.update(json.load(open(os.path.join(out_root, 'photo_ok.json'))))
    except Exception: pass
    try: idx = json.load(open(idx_path))
    except Exception: idx = {}
    pub = requests.get(api, timeout=180).json()
    need = {}
    for t in pub.get('tours', []):
        p = t.get('pdf') or {}; fid = p.get('fileId')
        if not fid or fid in need: continue
        need[fid] = {'name': p.get('name', ''), 'version': str(p.get('version', '')), 'days': t.get('days'), 'category': t.get('category', ''), 'dest': t.get('dest', '')}
    wiki = Wiki(os.path.join(out_root, 'photo_cache.json'))
    todo = [f for f, m in need.items() if (idx.get(f) or {}).get('version') != m['version'] or (idx.get(f) or {}).get('v') != V or (not idx[f].get('ok') and idx[f].get('fx') != FX)]
    print(f'網站用到 {len(need)} 份行程表，這次要讀 {len(todo)} 份', flush=True)
    done = 0
    for fid in todo:
        if time.time() > budget or (limit and done >= limit): break
        m = need[fid]
        try:
            r = requests.get('https://drive.usercontent.google.com/download', params={'id': fid, 'export': 'download', 'confirm': 't'}, timeout=180)
            if not r.content.startswith(b'%PDF'):
                idx[fid] = {'version': m['version'], 'v': V, 'fx': FX, 'ok': False, 'why': '下載不到'}; done += 1; continue
            path = '/tmp/itin.pdf'; open(path, 'wb').write(r.content)
            res = build_one(path, fid, m, out_root, wiki)
            json.dump(res, open(os.path.join(out_root, fid + '.json'), 'w'), ensure_ascii=False, separators=(',', ':'))
            idx[fid] = {'version': m['version'], 'v': V, 'fx': FX, 'ok': res['ok'], 'why': '、'.join(res['probs'][:2]), 'name': m['name'][:40],
                        'photos': sum(len(d['img']) for d in res['days']), 'days': len(res['days'])}
        except Exception as e:
            idx[fid] = {'version': m['version'], 'v': V, 'fx': FX, 'ok': False, 'why': '錯誤：' + str(e)[:80]}
        done += 1
        if done % 10 == 0:
            json.dump(idx, open(idx_path, 'w'), ensure_ascii=False, indent=0); wiki.save()
            print(f'{done}/{len(todo)}  維基查詢 {wiki.calls} 次', flush=True)
    for fid in list(idx):   # 已經沒在賣的行程表拿掉
        if fid not in need:
            idx.pop(fid, None)
            p = os.path.join(out_root, fid + '.json')
            if os.path.exists(p): os.remove(p)
            d = os.path.join(out_root, 'img', fid)
            if os.path.isdir(d):
                for f in os.listdir(d): os.remove(os.path.join(d, f))
                os.rmdir(d)
    json.dump(idx, open(idx_path, 'w'), ensure_ascii=False, indent=0); wiki.save()
    ok = sum(1 for v in idx.values() if v.get('ok'))
    print(f'完成：這次讀 {done} 份；目前 {len(idx)} 份裡 {ok} 份拆成功', flush=True)

if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == 'test':
        for p in sys.argv[2:]:
            res = build_one(p, os.path.basename(p)[:-4], {}, '/tmp/itin_out', None)
            print('=====', p, 'ok' if res['ok'] else res['probs'])
            print(' 航班', json.dumps(res['flights'], ensure_ascii=False)[:400])
            print(' 含', res['incl'][:4]); print(' 不含', res['excl'][:3]); print(' 單房', res['single'])
            print(' 自費', json.dumps(res['optional'], ensure_ascii=False)[:500])
            print(' 照片', {d['n']: len(d['img']) for d in res['days']})
            print(' 候選', [candidates(d)[:4] for d in res['days']][:3])
    else: main()
