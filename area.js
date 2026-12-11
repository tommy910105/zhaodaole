(function(){var API='https://script.google.com/macros/s/AKfycbwsW3FBWyJ-yZiw6OrHiQSr2edNOTff7XGFr_6hNVi038vHfvYbj422yn2ewPud1sb2Jw/exec';
var el=document.getElementById('list'),m=new RegExp(el.dataset.m),x=el.dataset.x?new RegExp(el.dataset.x):null,by=el.dataset.by,nm=el.dataset.name;
var esc=function(s){return String(s==null?'':s).replace(/[&<>"]/g,function(c){return{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]})};
var money=function(n){return 'NT$'+Number(n).toLocaleString('en-US')},W='日一二三四五六';
var dep=function(d){return d==='台北'?'台北／桃園':d||''};
var today=(function(){var n=new Date();return n.getFullYear()+'-'+('0'+(n.getMonth()+1)).slice(-2)+'-'+('0'+n.getDate()).slice(-2)})();
var noShop=function(t){return /長程/.test(t.category||'')&&!/土耳其/.test((t.dest||'')+(t.title||''))||/無購物/.test(t.title+(t.feature||''))};
fetch(API).then(function(r){return r.json()}).then(function(p){
 var ts=(p.tours||[]).filter(function(t){var k=by==='c'?t.category:t.dest;return t.bookable&&t.date>=today&&m.test(k||'')&&!(x&&x.test(t.dest||''))});
 var g={},order=[];ts.sort(function(a,b){return a.date<b.date?-1:1}).forEach(function(t){var k=[t.title,t.dest,t.depart,t.airline].join('|');if(!g[k]){g[k]=[];order.push(k)}g[k].push(t)});
 if(!order.length){el.innerHTML='<p class="ld">目前沒有可以報名的'+esc(nm)+'行程，<a href="https://lin.ee/x6VSrWYN">LINE 問我</a>有沒有新團。</p>';return}
 var h='<p class="sum">目前 '+order.length+' 個行程、'+ts.length+' 個出發日可以報名</p>';
 order.forEach(function(k){var a=g[k],f=a[0],mn=Math.min.apply(null,a.map(function(t){return t.price}));
  h+='<article class="card"><h2>'+esc(f.title)+'</h2><div class="tg">'+(f.days?'<span>'+f.days+' 天</span>':'')+(f.airline?'<span>'+esc(f.airline)+'</span>':'')+(f.depart?'<span>'+esc(dep(f.depart))+'出發</span>':'')+(noShop(f)?'<span class="ns">✓ 無購物</span>':'')+'<span class="ns">✓ 免小費</span></div>';
  h+='<p class="pr">團費 <b>'+money(mn)+'</b> 起／人</p><div class="ds">';
  a.slice(0,6).forEach(function(t){var d=new Date(t.date+'T00:00:00'),st=(t.waitlist||t.seats!=null&&t.seats<=0)?'<span class="lo">額滿可候補</span>':t.departed?'<span class="go">已成團</span>':t.seats!=null&&t.seats<=8?'<span class="lo">剩 '+t.seats+' 位</span>':'可報名';
   h+='<a href="/#t='+encodeURIComponent(t.id)+'"><b>'+(d.getMonth()+1)+'/'+d.getDate()+'</b>（'+W[d.getDay()]+'）<small>'+money(t.price)+'・'+st+'</small></a>'});
  if(a.length>6)h+='<a href="/#t='+encodeURIComponent(a[6].id)+'"><b>還有 '+(a.length-6)+' 個日期</b><small>看全部日期 ›</small></a>';
  h+='</div></article>'});
 el.innerHTML=h;
}).catch(function(){el.innerHTML='<p class="ld">行程暫時載不出來，<a href="'+esc(el.dataset.all)+'">到主網站看</a>或 <a href="https://lin.ee/x6VSrWYN">LINE 問我</a>。</p>'});
})();
