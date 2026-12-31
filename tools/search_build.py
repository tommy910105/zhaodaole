# 搜尋資料（12/31 吳頡霖：搜下龍灣跑出峴港）：以前直接拿整份 PDF 的字，注意事項、簽證、電壓都混進去，字太多還會被切掉
# 現在：讀得到每日行程的 → 只用每天的路線、景點、飯店、餐；讀不到的 → 用 PDF 的字，但拿掉注意事項的字
# 輸出 sx.json：{"v":1,"junk":"…","t":{行程表ID:"景點 景點 …"}}
import json, os, re, sys
from collections import defaultdict
API = os.environ.get('API_URL', ''); ITIN = os.environ.get('OUT', 'itin')

def load():
    if os.environ.get('TOURS_FILE'):
        return json.load(open(os.environ['TOURS_FILE'], encoding='utf-8')), json.load(open(os.environ['KW_FILE'], encoding='utf-8'))['kw']
    import requests
    ts = requests.get(API, timeout=180).json().get('tours', [])
    for k in ('hid', 'cn'):
        try: ts += requests.get(API, params={k: '1'}, timeout=180).json().get('tours', [])
        except Exception as e: print(k, '讀不到（不影響）：', e)
    return ts, requests.get(API, params={'kw': '1'}, timeout=240).json().get('kw') or {}

sq = lambda s: re.sub(r'\s', '', s)
CJK = r'\u4e00-\u9fff'
def days(fid):
    try: j = json.load(open(os.path.join(ITIN, fid + '.json'), encoding='utf-8'))
    except Exception: return None
    return j['days'] if j.get('ok') and j.get('days') else None

def optional(fid):   # 自費行程：搜得到，但網站會寫「可以自費去」
    try: o = json.load(open(os.path.join(ITIN, fid + '.json'), encoding='utf-8')).get('optional')
    except Exception: return ''
    return sq(json.dumps(o, ensure_ascii=False)) if o else ''

def words(ds):
    W = {}
    def add(s):
        for w in re.findall(r'[A-Za-z][A-Za-z0-9&\'’.\- ]{2,28}[A-Za-z0-9]|[' + CJK + r'0-9]*[' + CJK + r'][' + CJK + r'0-9]*', s):
            w = w.strip()
            if 2 <= len(w) <= 30: W[w] = 1
    for d in ds:
        add(d.get('route') or '')
        for x in d.get('desc') or []:
            for m in re.findall(r'【([^】]{2,60})】|◎\s*([^\s，,。：:（(]{2,24})|★\s*([^\s，,。：:（(]{2,24})|「([^」]{2,16})」|『([^』]{2,16})』|《([^》]{2,16})》', x): add(' '.join(m))
        add(d.get('hotel') or '')
        for v in (d.get('meals') or {}).values(): add(str(v or ''))
    return W

def main():
    ts, KW = load()
    info = {}
    for t in ts:
        p = t.get('pdf') or {}
        if p.get('fileId'): info.setdefault(p['fileId'], re.sub(r'^[中高]／|＝.*$', '', str(t.get('dest') or '')))
    D = {f: days(f) for f in info}; txt = {f: sq(json.dumps(d, ensure_ascii=False)) for f, d in D.items() if d}
    OP = {f: optional(f) for f in info}
    seen = defaultdict(int); real = defaultdict(int); ds = defaultdict(int); dr = defaultdict(int)
    for f, s in txt.items():
        for w in set((KW.get(f) or '').split()):
            hit = sq(w) in s or (len(w) >= 3 and w in OP[f]); seen[w] += 1; real[w] += hit; ds[(info[f], w)] += 1; dr[(info[f], w)] += hit
    junk = sorted(w for w in seen if seen[w] >= 3 and real[w] / seen[w] < .15)
    J = set(junk); out = {}; opt = {}
    for f in info:
        kw = (KW.get(f) or '').split()
        if D[f]:
            W = words(D[f])
            for w in kw:
                if sq(w) in txt[f]: W[w] = 1
        else: W = {w: 1 for w in kw if w not in J and not (ds[(info[f], w)] >= 2 and dr[(info[f], w)] == 0)}
        op = OP[f]
        if op:
            O = {m for m in re.findall(r'"name":"([^"]{2,24})"', op)} | {w for w in kw if len(w) >= 3 and sq(w) in op and (not D[f] or sq(w) not in txt[f])}
            O = {re.sub(r'[（(].*$', '', w) for w in O}
            O = sorted({w for w in O if re.search('[' + CJK + ']{2}', w) and not re.search(r'第\d|套餐|食宿|費用|小費|台幣|^宿|帶著不捨|按摩|洗頭|說明|分鐘$', w) and not (D[f] and w in txt[f])})
            if O: opt[f] = ' '.join(O)
            if not D[f]:   # 讀不到每日行程的：自費清單才出現的詞，不算行程裡有
                for w in O: W.pop(w, None)
        W.pop('飯店', None)
        # 已經包在別的詞裡的短詞不用重複放（清水寺 ⊂ 清水寺周邊散策）
        ks = sorted(W, key=len, reverse=True); big = ''; keep = []
        for w in ks:
            if w in big: continue
            keep.append(w); big += ' ' + w
        if keep: out[f] = ' '.join(keep)
    if len(out) < 100: print('資料太少，不覆蓋'); return
    json.dump({'v': 1, 'junk': ' '.join(junk), 't': out, 'o': opt}, open('sx.json', 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'), sort_keys=True)
    print(f'搜尋資料：{len(out)} 份（每日行程 {len(txt)}、PDF 文字 {len(out) - len(txt)}），拿掉注意事項用字 {len(junk)} 個')

if __name__ == '__main__': main()
