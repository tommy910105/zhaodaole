# 行程系列自動檢查（12/18 吳頡霖）：網站「主題瀏覽」把同一個行程的不同版本合成一張卡
# 每次 GitHub 讀完行程表後跑一次：
#   逐份比對每日行程的景點（◎、★ 後面的景點名稱），同目的地、同團型、同等級（樂活／超值／精彩／豪華…）才比
#   ・天數一樣、景點 85% 以上相同 → 合併（名稱不同的要 95%）
#   ・差 1 天、多出來的景點 ≤ 2 個（多半是轉機、航班跨日）→ 合併
#   ・沒有行程表可比：名稱（去掉航空代碼、出發地、日期限定）完全一樣、天數一樣 → 合併
#   ・12/31 吳頡霖（連自己都漏看）：同目的地、同團型、同等級、名稱一樣 → 天數差 2 天以內就合併，進出點、景點差一點也合併（卡片上每個日期會標天數和差別）
#   ・等級不同、名稱不同、天數差 3 天以上 → 不合併
# 人工規則：tools/series_rules.json  {"split": [["行程表A.pdf","行程表B.pdf"]], "join": [["行程表C.pdf","行程表D.pdf"]]}
# 輸出：series.json（行程表檔名 → 系列編號）、tools/series_report.md（合併名單＋這次新合併的）
import json, os, re, sys, datetime
from collections import defaultdict

API = os.environ.get('API_URL', '')
ITIN = os.environ.get('OUT', 'itin')
TIER = re.compile(r'樂活|超值|精彩|豪華|經典|特惠|頂級|奢華|小資|輕旅')

def load_tours():
    if os.environ.get('TOURS_FILE'):
        return json.load(open(os.environ['TOURS_FILE'], encoding='utf-8'))
    import requests
    ts = requests.get(API, timeout=180).json().get('tours', [])
    try: ts += requests.get(API, params={'hid': '1'}, timeout=180).json().get('tours', [])
    except Exception as e: print('隱藏團讀不到（不影響）：', e)
    return ts

def sights(fid):
    f = os.path.join(ITIN, fid + '.json')
    if not fid or not os.path.exists(f): return None, None
    try: j = json.load(open(f, encoding='utf-8'))
    except Exception: return None, None
    days = j.get('days') or []
    if not days: return None, None
    S = set()
    for d in days:
        for x in d.get('desc', []) or []:
            for m in re.finditer(r'[◎★]\s*([^\s◎★，,。、:：【】（）()<>《》「」~～]{2,14})', x):
                w = re.sub(r"[A-Za-z0-9'’ .\-&]+$", '', m.group(1)).strip()
                if len(w) >= 2: S.add(w)
    return (S or None), len(days)

def norm(name):
    n = re.sub(r'\.pdf$', '', name, flags=re.I)
    n = re.sub(r'^(NEW\s*)?適用[^\[]*', '', n)
    n = re.sub(r'\([^)]*\)|（[^）]*）|\*[^*\[]*$|＊[^\[]*$', '', n)
    n = re.sub(r'[一二三四五六七八九十\d]+\s*[日天](遊)?', '', n)
    n = re.sub(r'晚去晚回|早去早回|午晚班機|早午班機|[A-Z]{2,3}\b|台北出發|台中出發|高雄出發|^\d+\.?\s*', '', n)
    n = re.sub(r'\d+國', '', n)
    n = re.sub(r'台中|高雄|台北|桃園|高出|進出', '', n)   # 出發地寫在名稱裡（台中東京進出～、6.高雄東京～）
    return re.sub(r'[\s\[\]［］*＊.\-－_~～]', '', n)

def norm2(name):
    # 12/31：比「是不是同一個行程」用：再拿掉航空公司、限定日期、6D4N（航空、出發地不同本來就放同一張卡）
    n = re.sub(r'^\s*(\([^)]*\)|（[^）]*）)?\s*限?[\d.~～、\s]*(過年)?(限定)?\s*[_=]', '', name)
    n = re.sub(r'^\s*(\([^)]*\)|（[^）]*）)?\s*\d+\s*[.．]\s*', '', n)
    n = re.sub(r'\dD\dN', '', n).replace('泰精彩', '精彩泰國')
    n = re.sub(r'(越南旅遊|越捷|星宇|台灣虎|太陽富國|泰越捷|泰亞|亞洲|華|亞|酷)航空?|越旅|泰越捷|越捷|星宇|台灣虎航|太陽富國|台南出發|直飛', '', n)
    return norm(n)

def main():
    tours = load_tours()
    rules = {}
    rp = os.path.join(os.path.dirname(__file__), 'series_rules.json')
    if os.path.exists(rp): rules = json.load(open(rp, encoding='utf-8'))
    split = {frozenset(p) for p in rules.get('split', [])}
    prods = {}
    for t in tours:
        pdf = (t.get('pdf') or {})
        name = pdf.get('name')
        if not name or not t.get('bookable', True) and not t.get('hid'): continue
        dest = re.sub(r'^[中高]／|＝.*$', '', str(t.get('dest') or ''))
        p = prods.setdefault(name, dict(name=name, fid=pdf.get('fileId') or '', cn=bool(re.search('大陸|中國', str(t.get('category') or ''))), dest=dest, tt=str(t.get('tourType') or ''), keys=set(), days=set(), air=set()))
        p['keys'].add((dest, str(t.get('tourType') or '')))   # 同一份行程表可能出現在好幾個團型
        if t.get('days'): p['days'].add(int(t['days']))
        if t.get('airline'): p['air'].add(t['airline'])
    groups = defaultdict(list)
    for p in prods.values():
        p['S'], p['D'] = sights(p['fid']); p['tier'] = tuple(sorted(set(TIER.findall(p['name'])))); p['nm'] = norm(p['name']); p['n2'] = norm2(p['name'])
        for k in p['keys']: groups[k].append(p)
    par = {n: n for n in prods}
    def F(x):
        while par[x] != x: par[x] = par[par[x]]; x = par[x]
        return x
    why = {}; maybe = []
    for ps in groups.values():
        for i in range(len(ps)):
            for j in range(i + 1, len(ps)):
                a, b = ps[i], ps[j]
                if a['tier'] != b['tier'] or frozenset((a['name'], b['name'])) in split: continue
                r = None
                same_nm = a['nm'] == b['nm'] or (a['nm'] and b['nm'] and (a['nm'] in b['nm'] or b['nm'] in a['nm']))
                da = max(a['days'] or {a['D'] or 0}); db = max(b['days'] or {b['D'] or 0})
                if a['S'] and b['S']:
                    A, B = a['S'], b['S']; jac = len(A & B) / len(A | B); dd = abs(da - db)
                    if not same_nm:   # 名稱不一樣（例：京阪合掌村 vs 玩雪樹冰）就算景點很像也不自動合，列出來給人確認
                        if jac >= 0.85 and dd <= 1: maybe.append((a['name'], b['name'], f'景點 {jac:.0%} 相同、天數差 {dd}'))
                        continue
                    if dd == 0 and jac >= 0.85: r = f'景點相同 {jac:.0%}'
                    elif dd == 1:
                        longer, shorter = (A, B) if da > db else (B, A)
                        if len(longer - shorter) <= 2 and len(shorter - longer) <= 3 and jac >= 0.8:
                            r = f'景點相同 {jac:.0%}，差 1 天（多半是轉機／航班）'
                elif a['nm'] and a['nm'] == b['nm'] and a['days'] == b['days']:
                    r = '名稱、天數相同（只差航空／出發地／限定日期）'
                if not r and not a['cn'] and not b['cn'] and a['n2'] and a['n2'] == b['n2'] and abs(da - db) <= 2 and '河輪' not in a['name']:
                    r = '名稱相同，天數、進出點不同'   # 河輪：多瑙河、萊茵河的檔名一樣，不能合
                if r: par[F(a['name'])] = F(b['name']); why[(a['name'], b['name'])] = r
    # 12/31：同目的地、名稱等級一樣，只是動態的團型代碼寫法不同（賞櫻／豪賞櫻）→ 也放同一張卡
    byn = defaultdict(list)
    for p in prods.values():
        if not p['cn'] and p['n2'] and '河輪' not in p['name'] and '結團' not in p['dest']: byn[(p['dest'], p['tier'], p['n2'])].append(p)
    for ps in byn.values():
        for a in ps:
            for b in ps:
                if a is b or F(a['name']) == F(b['name']) or frozenset((a['name'], b['name'])) in split: continue
                if abs(max(a['days'] or {a['D'] or 0}) - max(b['days'] or {b['D'] or 0})) <= 2: par[F(a['name'])] = F(b['name']); why[(a['name'], b['name'])] = '名稱相同，只是團型代碼不同'
    for a, b in rules.get('join', []):
        if a in par and b in par: par[F(a)] = F(b); why[(a, b)] = '人工指定合併'
    cl = defaultdict(list)
    for n in prods: cl[F(n)].append(n)
    clusters = sorted([sorted(v) for v in cl.values() if len(v) > 1])
    old = {}
    if os.path.exists('series.json'):
        try: old = json.load(open('series.json', encoding='utf-8'))
        except Exception: old = {}
    # 系列編號盡量沿用舊的（用成員裡最小的檔名當基準），網站網址、收藏都不受影響
    out = {}; used = set()
    for c in sorted(clusters, key=len, reverse=True):   # 大的組先拿舊編號；拆開的組換新編號，不會又黏在一起
        olds = [old[n] for n in c if n in old and old[n] not in used]
        sid = max(set(olds), key=olds.count) if olds else 'n' + __import__('hashlib').md5(c[0].encode()).hexdigest()[:8]
        used.add(sid)
        for n in c: out[n] = sid
    new_members = [n for n in out if n not in old]
    with open('series.json', 'w', encoding='utf-8') as f: json.dump(out, f, ensure_ascii=False, separators=(',', ':'), sort_keys=True)
    now = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).strftime('%Y/%m/%d %H:%M')
    L = [f'# 行程系列（主題瀏覽合併名單）', '', f'更新：{now}（台灣時間）・{len(clusters)} 組・{len(out)} 份行程表', '',
         '不該合併的兩份：寫進 tools/series_rules.json 的 "split"；該合併卻沒合的：寫進 "join"。', '']
    if new_members: L += ['## 這次新合併的', ''] + [f'- {n}' for n in sorted(new_members)] + ['']
    maybe = [m for m in maybe if F(m[0]) != F(m[1])]
    if maybe: L += ['## 可能是同一個行程，名稱不同所以沒有自動合併（要合併就寫進 "join"）', ''] + [f'- {a}\n  {b}\n  （{w}）' for a, b, w in sorted(maybe)] + ['']
    L += ['## 全部合併名單', '']
    for c in clusters:
        p0 = prods[c[0]]
        L.append(f'### {p0["dest"]}｜{p0["tt"]}')
        for n in c: L.append(f'- {n}（{"、".join(sorted(prods[n]["air"]))}・{"／".join(map(str, sorted(prods[n]["days"])))} 天）')
        rs = sorted({v for (a, b), v in why.items() if a in c})
        L.append('  - 原因：' + '；'.join(rs)); L.append('')
    open(os.path.join(os.path.dirname(__file__), 'series_report.md'), 'w', encoding='utf-8').write('\n'.join(L) + '\n')
    print(f'行程系列：{len(clusters)} 組、{len(out)} 份；新合併 {len(new_members)} 份')

if __name__ == '__main__':
    main()
