import pymupdf, re, json, sys, os, io, time, hashlib

CJK = r'[㐀-鿿＀-￯　-〿]'
def clean(s):
    s = re.sub('[\ue000-\uf8ff\ufffd]', '', s)   # PDF 裡的小圖示字
    s = re.sub(r'\s+', ' ', s).strip()
    s = re.sub(rf'(?<={CJK}) (?={CJK})', '', s)
    return s
CN = {'一':1,'二':2,'三':3,'四':4,'五':5,'六':6,'七':7,'八':8,'九':9,'十':10}
def cnum(s):
    if s.isdigit(): return int(s)
    if len(s)==1: return CN.get(s,0)
    if s[0]=='十': return 10+CN.get(s[1],0)
    if len(s)>1 and s[1]=='十': return CN[s[0]]*10+(CN.get(s[2],0) if len(s)>2 else 0)
    return 0
DAY = re.compile(r'^第\s*([0-9０-９一二三四五六七八九十]{1,3})\s*天$')
DAY_PRE = re.compile(r'^第\s*([0-9０-９一二三四五六七八九十]{1,3})\s*天\s+(\S.+)$')
DAYX = 66   # 「第8 天」有時會往右歪一點（1/2）
def lab_of(i):
    return DAY.match(i[3].strip()) or DAY.match(i[3].replace(' ', '')) or (DAY_PRE.match(i[3].strip()) if i[1] < 62 else None)
def mark_pre(rows):
    # 航班表也會寫「第1天、第14天」（1/2）：真正的每日行程是最後一段從第 1 天連著編下去的，前面的都不算
    L = [(k, cnum(m.group(1))) for k, r in enumerate(rows) for i in r['items'] if i[1] < DAYX for m in [lab_of(i)] if m]
    ones = [q for q, (k, n) in enumerate(L) if n == 1]
    if len(ones) < 2: return
    def run(q):
        c = 1
        while q + c < len(L) and L[q + c][1] == c + 1: c += 1
        return c
    best = max(ones, key=lambda q: (run(q), q))
    for r in rows[:L[best][0]]: r['pre'] = True
def rows_of(doc):
    out = []
    for pno, pg in enumerate(doc):
        L = []
        for b in pg.get_text('dict')['blocks']:
            for l in b.get('lines', []):
                t = re.sub(r'\s*\uf051\s*', '→', ''.join(s['text'] for s in l['spans'])).strip()   # 小飛機圖示 → 箭頭
                if t: L.append([l['bbox'][1], l['bbox'][0], l['bbox'][3], t])
        L.sort()
        rows = []
        for it in L:
            if rows and abs(rows[-1]['y'] - it[0]) < 5: rows[-1]['items'].append(it)
            else: rows.append({'p': pno, 'y': it[0], 'y1': it[2], 'items': [it]})
        for r in rows:
            r['items'].sort(key=lambda i: i[1]); r['y1'] = max(i[2] for i in r['items'])
        H = pg.rect.height
        rows = [r for r in rows if not (len(r['items']) == 1 and re.fullmatch(r'[-－\s]*\d{1,3}[-－\s]*|第?\s*\d+\s*頁|\d+\s*/\s*\d+', r['items'][0][3].strip()) and (r['y'] > H - 60 or r['y1'] < 50))]   # 頁碼
        out += rows
    mark_pre(out)
    return out
def parse_days(doc, rows):
    LABX = 56
    # 標籤
    for r in rows:
        r['lab'] = None; r['right'] = [i for i in r['items'] if i[1] >= LABX]; r['left'] = [i for i in r['items'] if i[1] < LABX]
        for i in [i for i in r['right'] if i[1] < DAYX and DAY.match(i[3].replace(' ', ''))]: r['right'].remove(i); r['left'].append(i)
        for i in r['left']:
            if r.get('pre'): break
            t = i[3].replace(' ', '')
            m = DAY.match(i[3].strip()) or DAY.match(t)
            if m: r['lab'] = ('day', cnum(m.group(1)), i); r['left'].remove(i); break
            m = DAY_PRE.match(i[3].strip())   # 「第1 天 台北---峇里島…」標籤和路線在同一段
            if m:
                lab = [i[0], i[1], i[2], '第' + m.group(1) + '天']; rest = [i[0], LABX + 1, i[2], m.group(2)]
                r['items'][r['items'].index(i)] = lab; r['items'].append(rest); r['items'].sort(key=lambda q: q[1])
                r['left'].remove(i); r['right'].append(rest); r['right'].sort(key=lambda q: q[1])
                r['lab'] = ('day', cnum(m.group(1)), lab); break
            m2 = re.match(r'^(食|宿)\s+(\S.*)$', i[3].strip())   # 「宿 升等峴港五星 Alan Sea…」標籤和內容在同一段
            if m2:
                lab = [i[0], i[1], i[2], m2.group(1)]; rest = [i[0], LABX + 1, i[2], m2.group(2)]
                r['items'][r['items'].index(i)] = lab; r['items'].append(rest); r['items'].sort(key=lambda q: q[1])
                r['left'].remove(i); r['right'].append(rest); r['right'].sort(key=lambda q: q[1]); i = lab; t = m2.group(1)
            if t in ('食', '餐', '餐食'): r['lab'] = ('meal', 0, i); r['left'].remove(i) if i in r['left'] else None; break
            if t in ('宿', '住宿', '住'): r['lab'] = ('stay', 0, i); r['left'].remove(i) if i in r['left'] else None; break
        if r['lab'] and r['lab'][0] in ('meal', 'stay') and r['left'] and all(i[1] > 45 for i in r['left']): r['right'] = sorted(r['right'] + r['left'], key=lambda q: q[1]); r['left'] = []   # 住宿內容離「宿」字很近
    # 右欄連續的一串＝一格
    def cluster_around(k):
        r = rows[k]; ly = (r['lab'][2][0] + r['lab'][2][2]) / 2
        idx = [j for j in range(len(rows)) if rows[j]['p'] == r['p'] and rows[j]['right'] and not rows[j]['left'] and j not in used]
        if not idx: return []
        near = min(range(len(idx)), key=lambda q: 0 if rows[idx[q]]['y'] - 6 <= ly <= rows[idx[q]]['y1'] + 6 else abs((rows[idx[q]]['y'] + rows[idx[q]]['y1']) / 2 - ly))
        j0 = idx[near]
        if not (rows[j0]['y'] - 6 <= ly <= rows[j0]['y1'] + 6) and abs((rows[j0]['y'] + rows[j0]['y1']) / 2 - ly) > 30: return []
        s = e = near
        stop = lambda j: rows[j]['lab'] is not None and rows[j]['lab'][0] != r['lab'][0]
        while s > 0 and rows[idx[s]]['y'] - rows[idx[s - 1]]['y1'] < 14 and not stop(idx[s - 1]): s -= 1
        while e + 1 < len(idx) and rows[idx[e + 1]]['y'] - rows[idx[e]]['y1'] < 14 and not stop(idx[e + 1]): e += 1
        return idx[s:e + 1]
    days = []; cur = None; used = set(); phase = None; mealrows = set()
    for k, r in enumerate(rows):
        if r['lab'] and r['lab'][0] == 'day':
            cl = cluster_around(k); used.update(cl)
            rl, spill = [], []
            for j in sorted(set(cl) | {k}):
                its = rows[j]['right']; t = ''
                for q, i in enumerate(its):   # 同一行分兩格（例：桃園國際機場｜濟州機場→…）→ 中間補箭頭
                    if q and not re.search(r'[→\-~～]$', t.strip()) and not re.match(r'^\s*[→\-~～]', i[3]) and i[1] - (its[q - 1][1]) > 30: t += ' → '
                    else: t += ' ' if q else ''
                    t += i[3]
                if not t: continue
                if re.search(r'[。，；]', t) and '→' not in t: spill.append(t)
                else: rl.append(t)
            if not rl and spill and '。' not in ''.join(spill) and len(''.join(spill)) < 160: rl, spill = spill, []   # 整格都是用「，」隔開的景點（1/2）
            route = clean(' '.join(rl))
            m = re.search(r'【[^【】→]*】[^→\-~～]{6,}$', route)   # 「→飯店【人氣景點小樽運河】北海道的…」：從【開始是說明
            if m and m.start() > 0: spill.insert(0, route[m.start():]); route = route[:m.start()].strip()
            cur = {'n': r['lab'][1], 'route': route, 'desc': spill[:], 'meals': {}, 'hotel': ''}; days.append(cur); phase = 'desc'; continue
        if cur is None or k in used: continue
        txt = ' '.join(i[3] for i in r['items'] if not (r['lab'] and i is r['lab'][2]))
        if phase == 'desc' and re.search(r'(^|\s)(早|午|晚)餐?\s*[：:]', txt) and not r['left']:
            # 三餐格：每一餐的字可能換好幾行、還會上下置中 → 先抓整塊，再依「早／午／晚」的位置分欄
            win = []; j = k; bx = None
            while j < len(rows):
                rr = rows[j]
                if rr['left'] or (rr['lab'] and rr['lab'][0] in ('day', 'stay')): break
                if win and (rr['p'] != rows[win[-1]]['p'] or rr['y'] - rows[win[-1]]['y1'] > 14): break
                its = [i for i in rr['items'] if not (rr['lab'] and i is rr['lab'][2])]
                haslab = any(re.match(r'(早|午|晚)餐?\s*[：:]', i[3]) for i in its)
                for i in its:
                    if re.match(r'午餐?\s*[：:]', i[3]): bx = i[1]
                if not haslab and its and min(i[1] for i in its) < ((bx - 12) if bx else 150): break   # 住宿那幾行（比「午」欄更靠左）
                win.append(j); j += 1
            labx = {}; parts = []
            for j in win:
                rr = rows[j]
                for i in rr['items']:
                    if rr['lab'] and i is rr['lab'][2]: continue
                    for part in re.split(r'\s+(?=(?:早|午|晚)餐?\s*[：:])', i[3]):
                        m = re.match(r'(早|午|晚)餐?\s*[：:]\s*(.*)$', part.strip())
                        if m:
                            key = {'早': 'b', '午': 'l', '晚': 'd'}[m.group(1)]; labx.setdefault(key, i[1]); parts.append((rr['y'], i[1], key, m.group(2)))
                        else: parts.append((rr['y'], i[1], None, part))
            xs = sorted(labx.items(), key=lambda q: q[1])
            def col(x):
                c = xs[0][0] if xs else 'l'
                for key, lx in xs:
                    if x >= lx - 6: c = key
                return c
            for y, x, key, t in sorted(parts):
                key = key or col(x)
                cur['meals'][key] = (cur['meals'].get(key, '') + ('' if key not in cur['meals'] else ' ') + t.strip()).strip()
            for j in win: used.add(j); mealrows.add(j)
            # 住宿：三餐下面接著的那幾行（「宿」字可能是圖片、或在中間那行），遇到下一天的路線（有 →）就停
            hl = []; j = win[-1] + 1 if win else k + 1; prev = rows[win[-1]] if win else r
            while j < len(rows):
                rr = rows[j]
                if rr['left'] or (rr['lab'] and rr['lab'][0] == 'day'): break
                if rr['p'] != prev['p'] or rr['y'] - prev['y1'] > 22: break
                t = ' '.join(i[3] for i in rr['items'] if not (rr['lab'] and i is rr['lab'][2]))
                if '→' in t or re.match(r'^飯店\s*[→\-]', t): break
                nx = rows[j + 1] if j + 1 < len(rows) else None
                if nx and nx['lab'] and nx['lab'][0] == 'day' and nx['p'] == rr['p'] and nx['y'] < rr['y1']: break   # 下一天的路線（和「第N天」同一列，只是字比較高）
                if t: hl.append(t)
                used.add(j); prev = rr; j += 1
            cur['hotel'] = clean(' '.join(hl))
            phase = 'done'; continue
        if r['lab'] and r['lab'][0] == 'stay' and cur is not None and not cur['hotel']:
            cl = cluster_around(k); used.update(cl)
            cur['hotel'] = clean(' '.join(' '.join(i[3] for i in rows[j]['right']) for j in sorted(set(cl) | {k}) if j not in mealrows)); phase = 'done'; continue
        if phase == 'meal' and r['right'] and not r['left']:   # 宿 標籤可能在旁邊那行
            continue
        if phase == 'desc': cur['desc'].append(txt)
    # 描述：合併成段落（【】開頭或句號結尾換段）
    for d in days:
        paras = []; buf = ''
        for line in d['desc']:
            if line.startswith(('【', '※', '★', '◎', '●')) and buf: paras.append(buf); buf = ''
            buf += line
            if buf.endswith(('。', '！', '）')) and len(buf) > 0 and False: pass
        if buf: paras.append(buf)
        d['desc'] = [clean(p) for p in paras]
        d['meals'] = {k: clean(v) for k, v in d['meals'].items()}
        d.pop('_mcols', None); d.pop('_my', None)
    return days
