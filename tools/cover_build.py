# 行程表封面備援（12/22）：網站卡片的封面平常用 Google 雲端硬碟的縮圖；偶爾 Google 沒替某份 PDF 產生縮圖，卡片就沒有圖。
# 這裡檢查每份行程表有沒有縮圖，沒有的就自己把第一頁轉成 itin/cover/<檔案ID>.webp，網站抓不到縮圖時會改用它。
import io, json, os, time
import requests, pymupdf
from PIL import Image

def render(data, out, width=600):
    doc = pymupdf.open(stream=data, filetype='pdf'); pg = doc[0]
    pix = pg.get_pixmap(matrix=pymupdf.Matrix(width / pg.rect.width, width / pg.rect.width), alpha=False)
    Image.open(io.BytesIO(pix.tobytes('png'))).convert('RGB').save(out, 'WEBP', quality=80)

def main():
    api = os.environ['API_URL']; root = os.path.join(os.environ.get('OUT', 'itin'), 'cover'); os.makedirs(root, exist_ok=True)
    ip = os.path.join(root, 'index.json')
    try: idx = json.load(open(ip))
    except Exception: idx = {}
    need = {}
    for u in (api, api + '?hid=1'):
        for t in requests.get(u, timeout=180).json().get('tours', []):
            p = t.get('pdf') or {}
            if p.get('fileId'): need[p['fileId']] = str(p.get('version', ''))
    if len(need) < 20: print('清單太少，這次跳過'); return
    made = odd = 0; end = time.time() + 900
    for fid, ver in need.items():
        if (idx.get(fid) or {}).get('version') == ver: continue
        if made >= 40 or odd >= 5 or time.time() > end: break
        try:
            r = requests.get('https://drive.google.com/thumbnail', params={'id': fid, 'sz': 'w300'}, timeout=30)
            if r.status_code in (429, 503): odd += 1; time.sleep(5); continue   # 被限流：不記錄，下次再查
            if r.ok and r.headers.get('content-type', '').startswith('image/'):
                idx[fid] = {'version': ver, 'own': False}; continue
            d = requests.get('https://drive.usercontent.google.com/download', params={'id': fid, 'export': 'download', 'confirm': 't'}, timeout=180)
            if not d.content.startswith(b'%PDF'): print('下載不到', fid); odd += 1; continue
            render(d.content, os.path.join(root, fid + '.webp')); idx[fid] = {'version': ver, 'own': True}; made += 1; print('補封面', fid)
        except Exception as e: print('略過', fid, str(e)[:80])
    for fid in [f for f in idx if f not in need]:
        idx.pop(fid); p = os.path.join(root, fid + '.webp')
        if os.path.exists(p): os.remove(p)
    json.dump(idx, open(ip, 'w'), indent=0, sort_keys=True)
    print(f'封面檢查：共 {len(need)} 份，已查 {len(idx)} 份，這次補 {made} 張')

if __name__ == '__main__': main()
