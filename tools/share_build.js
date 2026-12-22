// 每團的分享頁 /t/團號.html：LINE、FB 分享時顯示這團的名稱、日期、團費和目的地照片，點開轉到主站那一團
// 只做公開的團（大陸團不做）；內容有變才改檔案；下架的團刪掉。t/index.json＝{團號: 團費}，主站用它決定要不要用短網址
const fs = require('fs'), path = require('path');
const ROOT = process.env.ROOT || '.', DIR = path.join(ROOT, 't'), API = process.env.API_URL, SITE = 'https://zhaodaole.com.tw';
const esc = s => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
(async () => {
  const html = fs.readFileSync(path.join(ROOT, 'index.html'), 'utf8');
  const grab = re => { const m = html.match(re); if (!m) throw new Error('index.html 找不到 ' + re); return Function('return (' + m[1] + ')')(); };
  const SUB = grab(/const SUB_PH = (\{[\s\S]*?\});/), DEST = grab(/const DEST_PH = (\{[\s\S]*?\});/);
  const ph = d => SUB[d] || DEST[d] || (d === '奧地利・捷克' ? DEST['奧捷'] : '') || DEST[Object.keys(DEST).find(k => String(d).includes(k))] || '';
  let j = null;
  for (let i = 0; i < 3 && !j; i++) try { const r = await fetch(API); j = await r.json(); } catch (e) { console.log('讀取失敗', e.message); await new Promise(r => setTimeout(r, 15000)); }
  const T = ((j && j.tours) || []).filter(t => !/中國|大陸/.test(t.category || '') && /^[A-Za-z0-9]+$/.test(t.id) && t.price > 0);
  if (T.length < 300) { console.log('團數太少（' + T.length + '），這次不更新'); return; }   // 讀不完整時不要把頁面刪光
  fs.mkdirSync(DIR, { recursive: true });
  const W = '日一二三四五六', idx = {}; let n = 0, del = 0;
  for (const t of T) {
    const [y, m, d] = t.date.split('-').map(Number), w = W[new Date(Date.UTC(y, m - 1, d)).getUTCDay()], dep = t.depart === '台北' ? '台北／桃園' : t.depart || '';
    const p = ph(t.dest), img = p ? `https://images.unsplash.com/${p}?w=1200&h=630&fit=crop&fm=jpg&q=75` : SITE + '/og.jpg', price = 'NT$' + Number(t.price).toLocaleString('en-US');
    const ti = `${t.title}｜${m}/${d}（${w}）出發 ${price}`, de = [t.days ? t.days + ' 天' : '', dep ? dep + '出發' : '', '每人 ' + price, '免小費'].filter(Boolean).join('・') + '。最新團費、名額以網站為準，點進來看完整行程。';
    const to = '/#t=' + encodeURIComponent(t.id), f = path.join(DIR, t.id + '.html'); idx[t.id] = t.price;
    const out = `<!DOCTYPE html><html lang="zh-Hant-TW"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex"><title>${esc(ti)}</title>
<meta name="description" content="${esc(de)}"><meta property="og:title" content="${esc(ti)}"><meta property="og:description" content="${esc(de)}"><meta property="og:type" content="website"><meta property="og:site_name" content="找到了旅遊"><meta property="og:url" content="${SITE}/t/${t.id}"><meta property="og:image" content="${esc(img)}"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630"><meta name="twitter:card" content="summary_large_image">
<script>try{sessionStorage.setItem('zdl-ref',document.referrer)}catch(e){}location.replace('/'+location.search+'${to.slice(1)}')</script></head><body><p><a href="${to}">${esc(ti)}</a></p></body></html>
`;
    if (!fs.existsSync(f) || fs.readFileSync(f, 'utf8') !== out) { fs.writeFileSync(f, out); n++; }
  }
  for (const f of fs.readdirSync(DIR)) if (/\.html$/.test(f) && !(f.slice(0, -5) in idx)) { fs.unlinkSync(path.join(DIR, f)); del++; }
  fs.writeFileSync(path.join(DIR, 'index.json'), JSON.stringify(idx, Object.keys(idx).sort()));
  console.log(`分享頁 ${T.length} 頁，更新 ${n}，刪除 ${del}，沒照片 ${[...new Set(T.filter(t => !ph(t.dest)).map(t => t.dest))].join('、') || '無'}`);
})().catch(e => { console.log('分享頁失敗：' + e.message); });
