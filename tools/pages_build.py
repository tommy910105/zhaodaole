# 行程表圖片版（1/2）：少數行程表排版特別、拆不出每天的文字。以前直接嵌 Google 雲端硬碟，
# 但客人從 LINE、FB 點進來時 Google 會跳「允許 Cookie」擋住。這裡把那幾份轉成圖片放自己網站：itin/pg/<檔案ID>/1.webp…
import io, json, os, shutil, time
import requests, pymupdf
from PIL import Image
W, Q = 1100, 62

def render(data, out):
    doc = pymupdf.open(stream=data, filetype='pdf'); os.makedirs(out, exist_ok=True); size = []
    for f in os.listdir(out): os.remove(os.path.join(out, f))
    for i, pg in enumerate(doc):
        if i >= 40: break
        z = W / pg.rect.width; pix = pg.get_pixmap(matrix=pymupdf.Matrix(z, z), alpha=False)
        Image.open(io.BytesIO(pix.tobytes('png'))).convert('RGB').save(os.path.join(out, f'{i + 1}.webp'), 'WEBP', quality=Q, method=6)
        size.append([pix.width, pix.height])
    return size

def main():
    api = os.environ['API_URL']; out = os.environ.get('OUT', 'itin'); root = os.path.join(out, 'pg'); os.makedirs(root, exist_ok=True)
    it = json.load(open(os.path.join(out, 'index.json'))); ip = os.path.join(root, 'index.json')
    try: idx = json.load(open(ip))
    except Exception: idx = {}
    need = {}
    for t in requests.get(api, timeout=180).json().get('tours', []):
        p = t.get('pdf') or {}; f = p.get('fileId'); ver = str(p.get('version', ''))
        e = it.get(f) or {}
        if f and not (e.get('ok') and str(e.get('version')) == ver): need[f] = ver
    if len(it) < 20 or len(need) > 150: print('資料怪怪的，這次跳過', len(it), len(need)); return
    made = 0; end = time.time() + 1500
    for f, ver in need.items():
        if (idx.get(f) or {}).get('v') == ver or time.time() > end: continue
        try:
            d = requests.get('https://drive.usercontent.google.com/download', params={'id': f, 'export': 'download', 'confirm': 't'}, timeout=180)
            if not d.content.startswith(b'%PDF'): print('下載不到', f); continue
            idx[f] = {'v': ver, 's': render(d.content, os.path.join(root, f))}; made += 1; print('轉好', f, len(idx[f]['s']), '頁')
        except Exception as e: print('略過', f, str(e)[:80])
    for f in [f for f in idx if f not in need]: idx.pop(f)
    for f in os.listdir(root):
        if f != 'index.json' and f not in idx: shutil.rmtree(os.path.join(root, f), ignore_errors=True)
    json.dump(idx, open(ip, 'w'), separators=(',', ':'), sort_keys=True)
    print(f'圖片版：需要 {len(need)} 份，這次轉 {made} 份')

if __name__ == '__main__': main()
