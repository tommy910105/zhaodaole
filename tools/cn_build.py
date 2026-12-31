# 大陸行程（給客人看的版本，12/30 吳頡霖：可以讓客人看行程，但不能看到價錢）
# 讀公司資料 → cn.json（行程、出發地、出發日）＋ cn-it.json（每日行程重點）。兩個檔都不含團費、團號、名額、行程表檔案連結。
# 業務模式和頡霖傳給客人的連結（#t=團號）不走這裡，照舊看得到團費。
import os, re, io, json, sys, time, hashlib, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from itin_core import pymupdf, rows_of, parse_days
V = 2
SP = re.compile(r'[（(][^（）()]*[)）]')
AIR = r'(?:CZ|MU|CA|HO|HU|JX|NX|CX|BR|CI|ZH|MF|3U|FM|SC)'
PLACE = {'烏鎮': '江南', '江西': '江西', '山東': '山東', '黃山': '黃山', '松花季': '黃山', '上海賞花': '江南', '賞花': '', '快閃': '江南', '樂活': '江南'}
DEST = {'昆大麗': '雲南', '內蒙': '內蒙古', '廣珠': '廣東・珠海', '北疆': '新疆', '南疆': '新疆', '北極村': '哈爾濱', '三峽': '長江三峽', '金廈': '廈門・金門', '上海': '江南', '江南': '江南'}
NAME = {('張家界', '超值'): '超值張家界', ('張家界', '快閃'): '快閃張家界', ('張家界', '精彩'): '精彩張家界', ('上海', '松花季'): '黃山松花季', ('上海', '上海賞花'): '江南賞花', ('上海', '樂活'): '樂活江南', ('上海', '快閃'): '快閃大江南', ('江南', '快閃'): '快閃江南',
        ('上海', '烏鎮'): '江南烏鎮、拈花灣', ('江南', '烏鎮'): '江南烏鎮、拈花灣', ('上海', '黃山'): '精彩黃山', ('上海', '江西'): '精彩江西', ('上海', '山東'): '精彩山東', ('廣珠', '精彩'): '廣珠小三峽、玻璃大峽谷', ('昆大麗', '精彩'): '精彩昆明、大理、麗江',
        ('昆大麗', '香格'): '香格里拉', ('昆大麗', '西雙'): '西雙版納', ('昆大麗', '全覽'): '昆大麗、中甸、瀘沽湖', ('昆大麗', '高瀘沽湖'): '昆大麗、瀘沽湖', ('金廈', '精彩'): '精彩金門、廈門', ('金廈', '賞花'): '金門、廈門賞花', ('金廈', '潮汕'): '潮汕美食', ('金廈', '武夷山'): '精彩武夷山',
        ('北極村', '精彩'): '精彩漠河北極村', ('北極村', '超值'): '超值漠河北極村', ('哈爾濱', '長白山'): '長白山', ('哈爾濱', '雪鄉'): '哈爾濱雪鄉', ('九寨溝', '亞丁'): '稻城亞丁', ('桂林', '南寧'): '精彩南寧', ('江南', '賞花'): '江南賞花', ('江南', '樂活'): '樂活江南', ('西安', '華山'): '西嶽華山', ('南疆', '胡楊林'): '南疆胡楊林', ('貴州', '梵淨山'): '貴州梵淨山', ('貴州', '全覽'): '貴州全覽', ('貴州', '油菜花'): '貴州油菜花', ('貴州', '杜鵑花'): '貴州杜鵑花', ('北京', '冰雪'): '冰雪北京', ('北京', '賞花'): '北京賞花', ('三峽', '精彩'): '精彩長江三峽', ('內蒙', '歡樂'): '歡樂內蒙古', ('內蒙', '超值'): '超值內蒙古', ('內蒙', '精彩'): '精彩內蒙古'}
def dest_of(t): return re.sub(r'^[高中桃松北]／', '', re.sub(r'[＝=].*$', '', str(t.get('dest') or ''))).strip()
def place_of(d, ty): return (PLACE.get(ty) if d == '上海' and PLACE.get(ty) else None) or ({'香格': '雲南', '亞丁': '四川', '武夷山': '福建', '潮汕': '廣東・珠海', '長白山': '長白山'}.get(ty)) or DEST.get(d, d)
def name_of(d, ty):
    if (d, ty) in NAME: return NAME[(d, ty)]
    return (ty + d) if ty and ty not in d else d
def no_money(s):   # 金額一律拿掉（餐標、加價、門票）
    s = re.sub(r'(?:RMB|NT\$?|人民幣|[￥¥$＄])\s*\d[\d,]*\s*(?:元)?', '', s, flags=re.I)
    return re.sub(r'\s*[\(（]?\d[\d,]*\s*(?:RMB|元(?!寶|陽|朝|代))\s*(?:/\s*人|／\s*人)?[\)）]?', '', s, flags=re.I)
try:
    from opencc import OpenCC
    _cc = OpenCC('s2t')
except Exception: _cc = None
def _big5(c):
    try: c.encode('big5'); return True
    except UnicodeEncodeError: return False
def S2T(s):   # 只換繁體沒有的簡體字，正常的字不動（整句轉會把「板」變「闆」）
    s = s.replace('裏', '里').replace('啓', '啟').replace('准五', '準五').replace('✈', '')
    return ''.join(c if ord(c) < 0x4e00 or _big5(c) or not _cc else _cc.convert(c) for c in s)
def tidy(s): return re.sub(r'(.{2,4})\1', r'\1', re.sub(r'\s+', ' ', s)).strip(' 　、,，~～-－→+＋)）')
def split_spots(s):
    s = SP.sub('', s); s = re.sub(r'[（(][^（）()]*$', '', s)
    out = []
    for x in re.split(r'[、，,＋+《》〈〉;；：:☆★]|→|~|～', s):
        x = tidy(no_money(x)); x = re.sub(r'^(?:特別贈送|獨家贈送|贈送|特別安排|特别安排|獨家安排|車遊|漫步|遊覽|途經|遠觀|外觀|參觀|打卡|前往)+', '', x); x = re.split(r'[\-－]', x)[0].strip(' 「」『』"“”')
        x = re.sub(r'[「」『』“”"]', '', x)
        if 2 <= len(x) <= 14 and x not in out and not re.search(r'入住|酒店|飯店|早餐|自理|不含|小時|公里|加價|視頻|體驗一次|單間|無法|費|^網紅$|距離|公園含|米其林', x): out.append(x)
    return out
def day_view(d):
    r = S2T(d['route'] or ''); d0 = S2T((d['desc'] or [''])[0])
    m = re.search(r'早餐後|早起|早上|帶著|今天|今日|用完|於機場|集合', d0); m = m if m and m.start() < 400 else re.search(r'(?<=.{12})(?:驅車)?前往', d0); head = d0[:m.start()] if m else (d0 if len(d0) < 260 else '')
    if r.count('】') > r.count('【') or r[:1] in '】）)' or head.count('【') > head.count('】'): full = head + r
    elif head and (head.startswith('【') or not r): full = r + head
    else: full = r
    full = re.sub(r'機場\s*(?:→\s*)?[/／]', '機場／', re.sub(r'(?:推薦|建議)行程\s*[：:]?|(?:前往)?入住(?:酒店|飯店).*$', '', full))
    spots = []
    for b in re.findall(r'【([^【】]*)(?:】|$)', full):
        for x in split_spots(b):
            if x not in spots: spots.append(x)
    ti = SP.sub('', re.sub(r'【[^【】]*(?:】|$)', ' → ', full)); ti = re.sub(r'\d+(?:\.\d+)?\s*[Hh](?![A-Za-z])', ' → ', ti)
    ti = re.sub(r'(機場|口岸)(?=[^\s→、~～)）])', r'\1 → ', ti); ti = re.sub(r'(?:搭乘)?(?:動車|高鐵)|途[經徑](?:遠觀)?|返回', ' → ', ti); ti = re.sub(r'[~～]+|特[別别](?:贈送|安排).*$', ' → ', ti)
    seen = []
    for x in re.split(r'→|\s{2,}', ti):
        x = tidy(no_money(x)); x = re.sub(r'約$', '', x); x = re.sub(r'^(?:前往|搭乘|返回|途經|沿途|驅車前往|遊覽|高速|入住)+', '', x).strip()
        if 2 <= len(x) <= 26 and x not in ('酒店', '飯店', '入住') and (not seen or seen[-1] != x) and '】' not in x and '【' not in x: seen.append(x)
    title = ' → '.join(seen[:6])
    if not title: title = tidy(no_money(SP.sub('', re.sub(r'【.*$', '', full))))[:36] or (spots[0] if spots else '')
    meal = {}
    for k, v in (d.get('meals') or {}).items():
        v = tidy(SP.sub('', no_money(S2T(v)))); v = '自理' if re.fullmatch(r'[\sXxＸｘ×]*', v) else re.sub(r'\s+', '', v); meal[k] = v[:16]
    h = re.sub(r'\*.*$|※.*$|[★☆]+', '', re.sub(r'準[★☆]+', '', re.sub(r'準五[★☆]+', '準五星', no_money(S2T(d.get('hotel') or ''))))); h = tidy(SP.sub('', h))[:60]
    if '溫暖的家' in h: h = ''
    return {'t': title, 's': [x for x in spots if x not in title][:9], 'm': [meal.get(k, '') for k in 'bld'], 'h': h}
def read_pdf(path, want):
    doc = pymupdf.open(path); days = parse_days(doc, rows_of(doc))
    st = [i for i, d in enumerate(days) if d['n'] == 1]
    if st: days = days[st[-1]:]   # 前面的「第一天／第八天」是航班表，不是行程
    if not days or days[0]['n'] != 1: return None
    N = want or days[-1]['n']; by = {}
    for d in days: by.setdefault(d['n'], d)
    if max(by) > N or len(by) < N - 1 or [d['n'] for d in days] != sorted(by): return None   # 最多容許一天沒讀到
    for n in sorted(by):   # 住宿欄後面黏到隔天的路線 → 還給隔天
        ho = by[n].get('hotel') or ''; m = re.search(r'(?:或)?同(?:等)?級', ho); i = re.search(r'(?:推薦|建議)行程', ho); cut = m.end() if m else i.start() if i else len(ho); tail = ho[cut:].strip(' 　')
        by[n]['hotel'] = ho[:cut]
        if len(tail) > 5 and '【' in tail:
            if n + 1 in by: by[n + 1]['route'] = tail + (by[n + 1]['route'] or '')
            elif n < N: by[n + 1] = {'n': n + 1, 'route': tail, 'desc': [''], 'meals': {}, 'hotel': ''}
    out = [day_view(by[n]) if n in by else {'t': '這天的內容請用 LINE 索取', 's': [], 'm': ['', '', ''], 'h': ''} for n in range(1, N + 1)]
    for x in out:
        if not x['t']: x['t'] = '、'.join(x['s'][:2]) or '行程請見行程表'
    return out
# 客人常搜的景點：行程表裡（路線、景點）真的有寫才列，給網站搜尋用
KNOWN = '外灘 西湖 烏鎮 周庄 西塘 拈花灣 迪士尼 黃果樹 千戶苗寨 荔波 梵淨山 鎮遠 天門山 芙蓉鎮 鳳凰古城 袁家界 漓江 陽朔 龍脊梯田 兵馬俑 華山 龍門石窟 少林寺 洱海 玉龍雪山 香格里拉 瀘沽湖 大理古城 麗江古城 布達拉宮 羊卓雍措 納木措 莫高窟 鳴沙山 青海湖 茶卡鹽湖 張掖 嘉峪關 長城 故宮 頤和園 天壇 冰雪大世界 雪鄉 北極村 喀納斯 天山天池 賽里木湖 吐魯番 那拉提 禾木 鼓浪嶼 土樓 武夷山 黃龍 都江堰 樂山大佛 峨眉山 稻城 亞丁 熊貓 三峽大壩 洪崖洞 武隆 德天瀑布 趵突泉 泰山 蓬萊 婺源 廬山 景德鎮 三清山 長隆 廣州塔 小蠻腰 長白山 天池'.split()
def known(g, it):
    txt = ''.join(x['t'] + '，' + '，'.join(x['s']) + '，' for h in {x[2] for r in g['dp'].values() for x in r if x[2]} for x in (it.get(h) or []))
    txt = re.sub(r'(香格里拉|西湖|故宮)[^，]{0,3}(酒店|飯店|宴|館)|九城宮冰雪大世界|小布達拉宮', '', txt)
    return ' '.join(w for w in KNOWN if w in txt)
def build(tours, old, getpdf):
    G = {}; P = {}
    for t in tours:
        if not t.get('cn') or t.get('hid') != 'cn' or not t.get('bookable') or not t.get('date') or not t.get('days'): continue
        d, ty = dest_of(t), str(t.get('tourType') or ''); k = (name_of(d, ty), t['days'])
        g = G.setdefault(k, {'t': k[0], 'n': t['days'], 'p': place_of(d, ty), 'dp': {}})
        p = t.get('pdf') or {}; h = ''
        if p.get('fileId'):
            h = hashlib.sha1((p['fileId'] + '|' + str(p.get('version')) + '|' + str(V)).encode()).hexdigest()[:10]; P[h] = (p['fileId'], t['days'])
        row = g['dp'].setdefault({'台北': '桃園', None: '桃園', '': '桃園'}.get(t.get('depart'), t.get('depart')), {})
        cur = row.get(t['date'])
        if not cur or (cur[0] and not t.get('waitlist')) or (not cur[1] and h): row[t['date']] = [1 if t.get('waitlist') else 0, h]
    it = {}
    for h, (fid, n) in P.items():
        if h in old: it[h] = old[h]; continue
        try: it[h] = getpdf(fid, n) or 0
        except Exception as e: print('讀不到', h, str(e)[:60]); 
    gs = []
    for g in G.values():
        dp = {}
        for dep, r in sorted(g['dp'].items(), key=lambda q: ['台中', '桃園', '松山', '高雄', '台南'].index(q[0]) if q[0] in ('台中', '桃園', '松山', '高雄', '台南') else 9):
            dp[dep] = [[dt, w, h if it.get(h) else ''] for dt, (w, h) in sorted(r.items())]
        g['dp'] = dp
        cnt = collections.Counter(x[2] for r in dp.values() for x in r if x[2]); g['r'] = cnt.most_common(1)[0][0] if cnt else ''   # 沒有行程表的日期先看這一份（畫面上寫「參考」）
        sp = []
        for x in (it.get(g['r']) or [])[1:-1]:
            for s in x['s'][:2]:
                if s not in sp: sp.append(s)
        g['s'] = sp[:6]; g['k'] = known(g, it); gs.append(g)
    gs.sort(key=lambda g: -sum(len(r) for r in g['dp'].values()))
    return gs, it
def check(txt):   # 最後把關：有任何金額就不發布
    b = re.search(r'NT\$|RMB|[￥¥]|團費|price|\d{4,}\s*元|\d{2},\d{3}', txt)
    if b: raise SystemExit('裡面有疑似金額，不發布：' + txt[max(0, b.start() - 40):b.end() + 20])
def main():
    import requests
    api = os.environ['API_URL']; r = None
    for i in range(3):
        try: r = requests.get(api, params={'hid': '1'}, timeout=180).json(); break
        except Exception as e: print('讀取失敗', e); time.sleep(15)
    tours = (r or {}).get('tours') or []
    try: old = json.load(open('cn-it.json', encoding='utf8'))
    except Exception: old = {}
    def getpdf(fid, n):
        q = requests.get('https://drive.usercontent.google.com/download', params={'id': fid, 'export': 'download', 'confirm': 't'}, timeout=180)
        if not q.content.startswith(b'%PDF'): return None
        open('/tmp/cn.pdf', 'wb').write(q.content); return read_pdf('/tmp/cn.pdf', n)
    gs, it = build(tours, old, getpdf); n = sum(len(x) for g in gs for x in g['dp'].values())
    if n < 100: print('大陸團太少（%d），這次不更新' % n); return
    a = json.dumps({'at': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), 'g': gs}, ensure_ascii=False, separators=(',', ':')); b = json.dumps(it, ensure_ascii=False, separators=(',', ':'), sort_keys=True)
    check(a); check(b)
    try: same = json.load(open('cn.json', encoding='utf8'))['g'] == json.loads(a)['g']
    except Exception: same = False
    if not same: open('cn.json', 'w', encoding='utf8').write(a)
    open('cn-it.json', 'w', encoding='utf8').write(b)
    print('大陸行程 %d 個、%d 個出發日；行程表 %d 份，讀成功 %d 份' % (len(gs), n, len(it), sum(1 for x in it.values() if x)))
if __name__ == '__main__': main()
