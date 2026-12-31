(function(){var API='https://script.google.com/macros/s/AKfycbwsW3FBWyJ-yZiw6OrHiQSr2edNOTff7XGFr_6hNVi038vHfvYbj422yn2ewPud1sb2Jw/exec';
var el=document.getElementById('list'),m=new RegExp(el.dataset.m),x=el.dataset.x?new RegExp(el.dataset.x):null,by=el.dataset.by,nm=el.dataset.name;
var esc=function(s){return String(s==null?'':s).replace(/[&<>"]/g,function(c){return{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]})};
var money=function(n){return 'NT$'+Number(n).toLocaleString('en-US')},W='日一二三四五六';
var dep=function(d){return d==='台北'?'台北／桃園':d||''};
var today=(function(){var n=new Date();return n.getFullYear()+'-'+('0'+(n.getMonth()+1)).slice(-2)+'-'+('0'+n.getDate()).slice(-2)})();
var noShop=function(t){return /長程/.test(t.category||'')&&!/土耳其/.test((t.dest||'')+(t.title||''))||/無購物/.test(t.title+(t.feature||''))};
/* 12/22：分組、團費、名額說法都跟主站一樣（series.json：同一個行程不同航空、出發地算一張） */
var TT=/^(精彩|豪華|超值|樂活|經典|特惠|全覽|歡樂|快閃|高:精彩|精彩Ｎ)$/,SER={},ALL=[];
var gk=function(t){return [t.category,t.dest,t.tourType,t.feature,t.airline,t.pdf?'':t.days,t.depart,t.pdf?t.pdf.name:''].join('|')};
var q=function(t){return '「'+t.tourType+'」'};
var sk=function(t){if(t.tourType&&!/結團/.test(t.tourType)&&(String(t.title).indexOf(q(t))>=0||(!t.pdf&&/｜/.test(t.title)&&!TT.test(t.tourType)&&ALL.some(function(x){return x.dest===t.dest&&x.tourType===t.tourType&&String(x.title).indexOf(q(t))>=0}))))return 'S|'+t.category+'|'+t.dest+'|'+t.tourType;return t.pdf?'C|'+(SER[t.pdf.name]||[t.dest,t.tourType,t.pdf.name].join('|')):null};
var uniq=function(a){return a.filter(function(x,i){return x&&a.indexOf(x)===i})},rng=function(a){a=uniq(a).sort(function(x,y){return x-y});return a.length>1?a[0]+'～'+a[a.length-1]:a[0]||''};
var dc=function(s){return String(s).replace(/^\s*(高出|中出|北出|桃出|高雄出發|台中出發|台北出發)\s*[*＊~～\-－]?\s*/,'').replace(/[（(](高雄|台中|台北|桃園)(出發)?[）)]/g,'').trim()};
var ttl=function(a,k){var multi=uniq(a.map(function(t){return t.depart})).length>1,c={},best=a[0].title,n=0;if(!k)return a[0].title;a.forEach(function(t){if(/｜/.test(t.title))return;var x=multi?dc(t.title):t.title;c[x]=(c[x]||0)+1;if(c[x]>n){n=c[x];best=x}});
 var r=rng(a.map(function(t){return t.days}));if(String(r).indexOf('～')<0)return best;if(/\dD\dN/.test(best))return best.replace(/\dD\dN/,r+'日');return /\d+\s*[日天]/.test(best)?best.replace(/\d+(\s*[日天])/,r+'$1'):best.replace(/[一二三四五六七八九十]{1,2}(日|天)/,r+'$1')};
var st=function(t){return t.waitlist?'<span class="lo">可問名額</span>':t.seats!=null&&t.seats<=3&&t.hold>0?'<span class="lo">名額不多・請先問</span>':(t.departed?'<span class="go">已成團</span>':'可報名')+(t.seats!=null&&t.seats<=8?'・<span class="lo">剩 '+t.seats+' 位</span>':'')};
var ds=function(a,g){var mx=g&&uniq(g.map(function(t){return t.days})).length>1;return a.map(function(t){var d=new Date(t.date+'T00:00:00');return '<a href="/#t='+encodeURIComponent(t.id)+'"><b>'+(d.getMonth()+1)+'/'+d.getDate()+'</b>（'+W[d.getDay()]+'）<small>'+(mx&&t.days?t.days+' 天・':'')+money(t.price)+'・'+st(t)+'</small></a>'}).join('')};
var G=[];
Promise.all([fetch(API).then(function(r){return r.json()}),fetch('/series.json',{cache:'no-cache'}).then(function(r){return r.ok?r.json():{}}).catch(function(){return {}})]).then(function(z){var p=z[0];SER=z[1]||{};
 ALL=(p.tours||[]).filter(function(t){return !/中國|大陸/.test(t.category||'')});
 var ts=ALL.filter(function(t){var k=by==='c'?t.category:by==='p'?t.depart:by==='s'?[t.title,t.tourType,t.feature].join(' '):t.dest,ok=by==='r'?t.date>=el.dataset.m.split('~')[0]&&t.date<=el.dataset.m.split('~')[1]:m.test(k||'');return ok&&t.bookable&&t.date>=today&&!(x&&x.test(t.dest||''))});
 var g={},order=[];ts.sort(function(a,b){return a.date<b.date?-1:a.date>b.date?1:a.price-b.price}).forEach(function(t){var k=sk(t)||gk(t);if(!g[k]){g[k]=[];order.push(k)}g[k].push(t)});
 if(!order.length){el.innerHTML='<p class="ld">目前沒有可以報名的'+esc(nm)+'行程，<a href="https://lin.ee/x6VSrWYN">LINE 問我</a>有沒有新團。</p>';return}
 var h='<p class="sum">目前 '+order.length+' 個行程、'+ts.length+' 個出發日可以報名</p>';
 order.forEach(function(k,gi){var a=g[k],f=a[0],s=/^[SC]\|/.test(k),ok=a.filter(function(t){return !t.waitlist}),mn=Math.min.apply(null,(ok.length?ok:a).map(function(t){return t.price}));G[gi]=a;
  h+='<article class="card"><h2>'+esc(ttl(a,s))+'</h2><div class="tg"><span>'+rng(a.map(function(t){return t.days}))+' 天</span><span>'+esc(uniq(a.map(function(t){return t.airline})).join('・'))+'</span><span>'+esc(uniq(a.map(function(t){return dep(t.depart)})).join('、'))+'出發</span>'+(noShop(f)?'<span class="ns">✓ 無購物</span>':'')+'<span class="ns">✓ 免小費</span></div>';
  h+='<p class="pr">團費 <b>'+money(mn)+'</b> 起／人</p>';
  if(a.length<=8)h+='<div class="ds">'+ds(a,a)+'</div>';
  else{var ms=uniq(a.map(function(t){return t.date.slice(0,7)})),c=(ok[0]||f).date.slice(0,7);
   h+='<p class="ml">共 '+a.length+' 個出發日，點月份看那個月全部日期</p><div class="ms">'+ms.map(function(v){return '<button type="button" data-g="'+gi+'" data-v="'+v+'" aria-pressed="'+(v===c)+'">'+(+v.slice(5))+'月<small>'+a.filter(function(t){return t.date.slice(0,7)===v}).length+' 個日期</small></button>'}).join('')+'</div><div class="ds">'+ds(a.filter(function(t){return t.date.slice(0,7)===c}),a)+'</div>'}
  h+='</article>'});
 el.innerHTML=h;
 el.onclick=function(e){var b=e.target.closest&&e.target.closest('[data-v]');if(!b)return;[].forEach.call(b.parentNode.children,function(x){x.setAttribute('aria-pressed',x===b)});b.parentNode.nextElementSibling.innerHTML=ds(G[+b.dataset.g].filter(function(t){return t.date.slice(0,7)===b.dataset.v}),G[+b.dataset.g])};
}).catch(function(){if(el.querySelector&&el.querySelector('.card'))return;el.innerHTML='<p class="ld">行程暫時載不出來，<a href="'+esc(el.dataset.all)+'">到主網站看</a>或 <a href="https://lin.ee/x6VSrWYN">LINE 問我</a>。</p>'});
})();
