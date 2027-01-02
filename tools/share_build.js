// 每團的分享頁 /t/團號.html：LINE、FB 分享時顯示這團的名稱、日期、團費和目的地照片，點開轉到主站那一團
// 只做公開的團（大陸團不做）；內容有變才改檔案；下架的團刪掉。t/index.json＝{團號: 團費}，主站用它決定要不要用短網址
process.env.TZ = 'Asia/Taipei';
const fs = require('fs'), path = require('path');
const ROOT = process.env.ROOT || '.', DIR = path.join(ROOT, 't'), API = process.env.API_URL, SITE = 'https://zhaodaole.com.tw';
const esc = s => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
// 挑照片的規則：標題寫到的景點優先，再來照 STAR 的順序；SKIP＝不適合當封面（商店街、市場…）；ONLY＝只有這些地區才當代表
const SKIP = new Set('myeongdong,odori,nijo_market,gukje,ikseondong,hongdae,starfield,old_quarter,asiatique,kokusai,strawberry,sg_chinatown,kl_merdeka,syntagma,kumamon,tsutenkaku,cheonggyecheon,saigon,gamcheon2,naminoue'.split(','));
const STAR = 'zao,aurora,icebreaker,glass_igloo,shirakawago,ginzan,fuji,oishi_park,itsukushima,churaumi,golden_bridge,halong,santorini,cappadocia,machu,hallstatt,plitvice,dubrovnik,bled,jungfrau,matterhorn,neuschwanstein,milford,tekapo,sydney_opera,egypt,masai_mara,geiranger,lofoten,niagara,grand_canyon,colosseum,venice,dolomites,budapest_parl,krumlov,prague_bridge,prague_square,paris_eiffel,amsterdam,london,meteora,acropolis,sagrada,alhambra,istanbul_blue,mostar,ohrid,tallinn,riga,krakow,stockholm,bergen,iceland_jokul,skogafoss,nyc,golden_gate,quebec,amanohashidate,ine,himeji,kiyomizu,fushimi,takachiho,aso,yufuin,kumamoto_castle,otaru,hakodate_night,shirahige,toya,kouri,manzamo,shurijo,tottori,kurashiki,matsue,seongsan,udo,hallasan,haedong,gamcheon,haeundae,gyeongbokgung,nseoul,bulguksa,wat_arun,floating_market,white_temple,blue_temple,doi_suthep,ubud,tanah_lot,bali_ulun,moalboal,cebu_island,phu_quoc_sunset,pq_cable,pq_beach,hoian,trang_an,sapa,mbs,petronas,batu,malacca,georgetown,omar_ali,kampong_ayer,proboscis'.split(',');
const ONLY = { milan_duomo: '義大利 北義', kumamoto_castle: '九州', petronas: '吉隆坡', himeji: '大阪', golden_bridge: '峴港 越南 中越秘境', budapest_parl: '小東歐 歐洲河輪' };
function pickPic(ts, it, sig) {
  const t = ts[0], r = sig.cat[t.category], T = (t.title || '') + ' ' + t.pdf.name, R = ((it && it.days) || []).map(d => d.route || '').join(' '), ms = [...new Set(ts.map(x => +x.date.slice(5, 7)))], all = f => ms.every(f);
  if (/泗水|日惹/.test(T)) return '-';   // 印尼團放在汶萊分類，不能用汶萊的照片
  const src = e => String(e.p || e.x), get = k => src(sig.items.find(e => e.k === k)); if (!r) return '';
  if (t.category === '韓國' && /滑雪/.test(T)) return get('ski_kr');
  const cold = /霧冰|玩雪|樹冰/.test(T); let best = null, bs = 0;
  for (const e of sig.items) {
    if (e.r !== r || !(e.p || e.x) || SKIP.has(e.k) || (e.no || []).some(n => R.includes(n))) continue;
    const inT = e.a.some(a => T.includes(a)), inR = e.a.some(a => R.includes(a)); if (!inT && !inR) continue;
    if (ONLY[e.k] && !ONLY[e.k].split(' ').includes(t.dest)) continue;
    if (e.k === 'zao' && !/樹冰/.test(T + R)) continue;   // 照片是樹冰
    if (e.k === 'shirahige' && !all(m => m >= 9 && m <= 11)) continue;   // 照片是紅葉
    if (e.k === 'shirakawago' && !all(m => m >= 3 && m <= 6)) continue;   // 照片是櫻花
    if (cold && (e.k === 'aso' || e.k === 'takachiho')) continue;   // 照片是夏天的草原、綠葉
    const i = STAR.indexOf(e.k), s = (inT ? 1000 : 0) + (i >= 0 ? 500 - i : 1); if (s > bs) { bs = s; best = e; }
  }
  if (best) return src(best);
  // 仙台、名古屋的地區照片是雪景，不是冬天的團換一張
  if (!all(m => m === 12 || m <= 2)) { if (t.dest === '仙台') return get('matsushima'); if (t.dest === '名古屋') return get('takayama'); }
  return '';
}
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
<script>try{sessionStorage.setItem('zdl-ref',document.referrer);sessionStorage.setItem('zdl-tt',document.title)}catch(e){}location.replace('/'+location.search+'${to.slice(1)}')</script></head><body><p><a href="${to}">${esc(ti)}</a></p></body></html>
`;
    if (!fs.existsSync(f) || fs.readFileSync(f, 'utf8') !== out) { fs.writeFileSync(f, out); n++; }
  }
  for (const f of fs.readdirSync(DIR)) if (/\.html$/.test(f) && !(f.slice(0, -5) in idx)) { fs.unlinkSync(path.join(DIR, f)); del++; }
  fs.writeFileSync(path.join(DIR, 'index.json'), JSON.stringify(idx, Object.keys(idx).sort()));
  console.log(`分享頁 ${T.length} 頁，更新 ${n}，刪除 ${del}，沒照片 ${[...new Set(T.filter(t => !ph(t.dest)).map(t => t.dest))].join('、') || '無'}`);
  // 12/24 本週推薦的照片：每份行程表挑一張「這個行程真的會去的景點」（itin/sights.json，都是人工看過、不用標作者的照片）→ t/pics.json＝{行程表: 照片}
  try {
    const sig = JSON.parse(fs.readFileSync(path.join(ROOT, 'itin', 'sights.json'), 'utf8')), by = {}, out = {}; let k = 0;
    for (const t of T) if (t.pdf && t.pdf.fileId) (by[t.pdf.fileId] = by[t.pdf.fileId] || []).push(t);
    for (const id of Object.keys(by).sort()) { let it = null; try { it = JSON.parse(fs.readFileSync(path.join(ROOT, 'itin', id + '.json'), 'utf8')); } catch (e) {} const p = pickPic(by[id], it, sig); if (p) { out[id] = p; k++; } }
    if (k > 100) fs.writeFileSync(path.join(DIR, 'pics.json'), JSON.stringify(out));
    console.log('推薦照片 ' + k + '／' + Object.keys(by).length + ' 份行程表');
  } catch (e) { console.log('推薦照片失敗：' + e.message); }
  // 地區頁：把行程先寫進網頁（Google 不用等程式跑就讀得到）；跟客人看到的用同一支 area.js 產生
  try {
    const vm = require('vm'), code = fs.readFileSync(path.join(ROOT, 'area.js'), 'utf8'), ser = JSON.parse(fs.readFileSync(path.join(ROOT, 'series.json'), 'utf8')); let k = 0; const empty = [];
    for (const f of fs.readdirSync(ROOT)) { if (!/\.html$/.test(f)) continue; const h0 = fs.readFileSync(path.join(ROOT, f), 'utf8'), m = h0.match(/<div id="list" ([^>]*data-pre="1"[^>]*)>([\s\S]*?)<\/div>\n<noscript>/); if (!m) continue;
      const ds = {}; m[1].replace(/data-(\w+)="([^"]*)"/g, (_, a, b) => { ds[a] = b.replace(/&quot;/g, '"').replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&amp;/g, '&'); });
      const el = { dataset: ds, innerHTML: '' }, J = x => Promise.resolve({ ok: true, json: () => Promise.resolve(JSON.parse(JSON.stringify(x))) });
      vm.runInNewContext(code, { document: { getElementById: () => el }, fetch: u => J(/series/.test(u) ? ser : j), Promise, Date, RegExp, encodeURIComponent, console });
      await new Promise(r => setTimeout(r, 60)); if (!el.innerHTML || el.innerHTML.includes('載不出來')) continue; if (!el.innerHTML.includes('class="card"')) empty.push(f);
      const h1 = h0.slice(0, m.index) + `<div id="list" ${m[1]}>${el.innerHTML}</div>\n<noscript>` + h0.slice(m.index + m[0].length); if (h1 !== h0) { fs.writeFileSync(path.join(ROOT, f), h1); k++; } }
    console.log('地區頁更新 ' + k + ' 頁，沒有團：' + (empty.join('、') || '無'));
  } catch (e) { console.log('地區頁失敗：' + e.message); }
})().catch(e => { console.log('分享頁失敗：' + e.message); });
