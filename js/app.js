/* ぶんしんだん：診断の画面（質問 → 結果 → なぜこの分子？ → 反応）。計算は logic.js。 */
(function(){
"use strict";
var $=function(i){return document.getElementById(i)};
var B=window.Bunshin;
var Q=[],AX=[],SC=1,M=[],R=[],E={},cur=0,pick=[];
var params=new URLSearchParams(location.search);
var partner=(params.get("a")||"").trim().toLowerCase()||null;
var shownAt=0;

function esc(s){return String(s).replace(/[&<>"']/g,function(c){return{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]})}
function fml(f){return esc(f).replace(/(\d+)/g,"<sub>$1</sub>")}
function parse(f){var t=f.match(/[A-Z][a-z]?|\(|\)|\d+/g)||[],st=[{}],i=0;function add(o,k,v){o[k]=(o[k]||0)+v}
while(i<t.length){var x=t[i];if(x==="("){st.push({})}else if(x===")"){var g=st.pop(),n=1;if(/^\d+$/.test(t[i+1]||"")){n=+t[i+1];i++}for(var k in g)add(st[st.length-1],k,g[k]*n)}else{var m=1;if(/^\d+$/.test(t[i+1]||"")){m=+t[i+1];i++}add(st[st.length-1],x,m)}i++}return st[0]}
function byId(id){for(var i=0;i<M.length;i++)if(M[i].id===id)return M[i];return null}
function side(s){return s.map(function(x){return(x[0]>1?x[0]:"")+fml(x[1])}).join(" + ")}
function decode(u){try{return decodeURIComponent(u)}catch(e){return u}}
function srcText(u){return decode(u.replace(/^https:\/\//,""))}

// 5段階の答え方。左の答え（a[0]）と右の答え（a[1]）のどちらにどれくらい近いかを選ぶ。
var LV=[["とても近い",0],["やや近い",0],["どちらともいえない",-1],["やや近い",1],["とても近い",1]];
function levelLabel(q,k){var l=LV[k];return l[1]<0?l[0]:"「"+q.a[l[1]][0]+"」に"+l[0]}
function choose(idx,k){
// ダブルタップで次の質問まで答えてしまわないよう、表示直後の入力と古い質問への入力は無視する
if(idx!==cur||cur>=Q.length||Date.now()-shownAt<350)return;pick[cur]=k;cur++;history.pushState({q:cur},"");if(cur>=Q.length)finish();else render(true)}
function render(focus){
var q=Q[cur],idx=cur;$("pbar").style.width=((cur+1)/Q.length*100)+"%";$("qn").textContent="Q"+(cur+1)+" / "+Q.length;$("qt").textContent=q.q;
$("prog").setAttribute("aria-valuemax",Q.length);$("prog").setAttribute("aria-valuenow",cur+1);
var h='<div class="poles" aria-hidden="true"><p class="pole l">'+esc(q.a[0][0])+'</p><p class="pole r">'+esc(q.a[1][0])+'</p></div><div class="scale" role="group" aria-labelledby="qt">';
LV.forEach(function(l,k){h+='<button class="lv lv'+k+(pick[cur]===k?" was":"")+'" type="button" data-k="'+k+'" aria-label="'+esc(levelLabel(q,k))+(pick[cur]===k?"（前に選んだ答え）":"")+'"><i></i><span>'+esc(l[1]<0?"どちらとも":l[0])+"</span></button>"});
$("opts").innerHTML=h+"</div>";
[].forEach.call($("opts").querySelectorAll(".lv"),function(b){b.onclick=function(){choose(idx,+b.dataset.k)}});
$("hint").hidden=false;$("back").hidden=cur===0;shownAt=Date.now();
if(focus){$("live").textContent="Q"+(cur+1)+" / "+Q.length;$("qt").focus({preventScroll:true})}}
// 数字キー 1〜5 でも答えられる（入力欄やボタン以外にフォーカスがあるとき）
document.addEventListener("keydown",function(e){if(e.ctrlKey||e.metaKey||e.altKey||$("quiz").hidden||!Q.length)return;var k="12345".indexOf(e.key);if(k>=0&&e.key.length===1){e.preventDefault();choose(cur,k)}});

// 傾向の言い方（-1〜1）
function lean(v,ax){var w=Math.abs(v);if(w<0.1)return"まんなか";var deg=w>=0.8?"とても":w>=0.4?"":"少し";return deg+'<span class="nw">'+esc(v>0?ax.pos:ax.neg)+"寄り</span>"}
// 長い化学式は、画面からはみ出さない大きさまで文字を小さくする
function fitFormula(){var f=$("rformula");f.style.fontSize="";var px=parseFloat(getComputedStyle(f).fontSize);while(f.scrollWidth>f.clientWidth&&px>18){px-=2;f.style.fontSize=px+"px"}}
function pos(v){return((1-v)/2*100).toFixed(1)+"%"}

function finish(){
var ranked=B.rank(M,Q,pick,AX.length,SC),top=ranked[0],me=top.m;
var t=B.tendency(B.tally(Q,pick,AX.length));
$("quiz").hidden=true;$("back").hidden=true;$("hint").hidden=true;
$("rformula").innerHTML=fml(me.formula);$("rname").textContent=me.ja;
var atoms=parse(me.formula);
$("relems").innerHTML=Object.keys(atoms).map(function(k){var e=E[k];return'<div class="el"><small>'+e.number+'</small><b>'+esc(k)+'</b><span>'+esc(e.ja)+'</span><em>×'+atoms[k]+'</em></div>'}).join("");
$("rfact").textContent=me.fact;$("rpage").href="m/"+encodeURIComponent(me.id)+"/";$("rsrc").href=me.src;$("rsrc").textContent=srcText(me.src);
$("rtags").innerHTML=t.map(function(v,i){return"<li>"+(Math.abs(v)<0.1?esc(AX[i].pos)+"と"+esc(AX[i].neg)+"のまんなか":esc(v>0?AX[i].pos:AX[i].neg))+"</li>"}).join("");
$("result").hidden=false;fitFormula();
showWhy(ranked,t);showReaction(me);showPartners(me);
// 共有するのは分子ページ（SNS に分子の絵つきのカードが出る）。入るのは分子の ID だけ。
var url=new URL("m/"+encodeURIComponent(me.id)+"/?from=share",location.href.split(/[?#]/)[0]).href;
var txt="ぶんしんだんの結果、わたしの分身は「"+me.ja+"」("+me.formula+")でした。\nわたしと混ぜたら何が起きる？\n#ぶんしんだん";
$("share").href="https://x.com/intent/post?text="+encodeURIComponent(txt)+"&url="+encodeURIComponent(url);
$("copy").dataset.url=url;$("shareBox").hidden=false;$("copied").textContent="";
$("result").scrollIntoView({behavior:"smooth",block:"start"});$("result").focus({preventScroll:true});}

// 「なぜこの分子？」：回答の傾向と分子に付けた傾向の比べ方、軸を動かした回答、2位・3位
function showWhy(ranked,t){
var top=ranked[0],me=top.m;
var sum="あなたの回答の傾向と、"+me.ja+"に付けた傾向の一致度は "+top.sim+"% で、"+M.length+"種の分子の中でいちばん近い分子でした。";
var ties=ranked.filter(function(r){return r.d===top.d}).length;
if(ties>1)sum+=(ties===2?"2位の"+ranked[1].m.ja+"と":"ほかに"+(ties-1)+"種の分子と")+"まったく同じ近さだったので、回答の並びで決めています（同じ答え方なら、いつも同じ結果になります）。";
else if(ranked[1].sim>=top.sim-3)sum+="2位の"+ranked[1].m.ja+"とも近く、答えが少し変わると入れかわるかもしれません。下の「ほかの分身候補」も見てみてください。";
$("wsum").textContent=sum;
$("waxes").innerHTML=AX.map(function(ax,i){
var moved=[],asked=0;Q.forEach(function(q,qi){var x=q.a[0][1][i];if(!x)return;asked++;var w=B.WEIGHTS[pick[qi]]*x;
moved.push("<li>Q"+(qi+1)+" "+esc(levelLabel(q,pick[qi]))+" → "+(w?esc(w>0?ax.pos:ax.neg)+(Math.abs(w)>1?"に強く":"に少し"):"動かさない")+"</li>")});
return'<div class="ax"><div class="axh"><span>'+esc(ax.pos)+"</span><b>あなた："+lean(t[i],ax)+"<br>"+esc(me.ja)+"："+lean(me.axes[i]/SC,ax)+"</b><span>"+esc(ax.neg)+"</span></div>"+
'<div class="bar"><i class="mol" style="left:'+pos(me.axes[i]/SC)+'"></i><i class="you" style="left:'+pos(t[i])+'"></i></div>'+
"<details><summary>この軸にかかわる回答（"+asked+"問）</summary><ul>"+moved.join("")+"</ul></details></div>"}).join("");
$("wnext").innerHTML=ranked.slice(1,3).map(function(r){return"<li><b>"+esc(r.m.ja)+"</b>（"+fml(r.m.formula)+"）一致度 "+r.sim+"%</li>"}).join("");
$("why").hidden=false;}

function showReaction(me){
var box=$("react");box.hidden=true;var p=partner&&byId(partner);if(!p)return;
var r=reactionFor(me.id,p.id);
$("xhead").textContent="あなた（"+me.ja+"）と友だち（"+p.ja+"）を混ぜると";
if(r){$("xeq").innerHTML=side(r.lhs)+" → "+side(r.rhs);
$("xkind").innerHTML='<span class="kind">'+esc(r.ja)+"｜"+esc(r.kind)+"</span>";
$("xnote").textContent=r.note+(r.needs?"（"+byId(r.needs).ja+"も必要です）":"");
$("xsrc").href=r.src;$("xsrc").textContent=srcText(r.src);$("xsrcwrap").hidden=false;}
else{var noble=me.noble?me:p.noble?p:null;
$("xeq").innerHTML=fml(me.formula)+" + "+fml(p.formula)+" → ？";$("xkind").innerHTML='<span class="kind" style="background:var(--sub)">記録された反応はありません</span>';
$("xnote").textContent=noble?noble.ja+"は貴ガスの仲間で、ほとんど反応しません。おだやかな関係です。":"このサイトに登録した反応の中には、2人の組み合わせはありませんでした。下の「反応する相手」を見てみてください。";
if(noble){$("xsrc").href="https://en.wikipedia.org/wiki/Chemically_inert";$("xsrc").textContent="en.wikipedia.org/wiki/Chemically_inert";$("xsrcwrap").hidden=false}else{$("xsrcwrap").hidden=true}}
box.hidden=false;}
function reactionFor(a,b){for(var i=0;i<R.length;i++){var p=R[i].pair;if((p[0]===a&&p[1]===b)||(p[0]===b&&p[1]===a))return R[i]}return null}

function showPartners(me){
var list=R.filter(function(r){return r.pair.indexOf(me.id)>=0});
if(!list.length){$("plist").innerHTML='<p class="fact">登録した反応の中には、'+esc(me.ja)+"が出てくるものはありません。"+(me.noble?"貴ガスなので、ほとんど反応しません。":"")+"</p>";$("partners").hidden=false;return}
$("plist").innerHTML=list.map(function(r){var o=r.pair[0]===me.id?r.pair[1]:r.pair[0];var om=byId(o);
return'<p class="fact" style="margin-bottom:8px"><b>'+(o===me.id?"同じ分子どうし":esc(om.ja)+"（"+fml(om.formula)+"）")+"</b>：「"+esc(r.ja)+"」"+esc(r.note)+"</p>"}).join("");
$("partners").hidden=false;}

function showQuiz(){["result","why","react","partners","shareBox"].forEach(function(i){$(i).hidden=true});$("quiz").hidden=false}
// ブラウザの「戻る」でも1問前に戻れるよう、答えるたびに履歴を1つ積む
$("back").onclick=function(){if(cur>0)history.back()};
window.addEventListener("popstate",function(e){if(!Q.length)return;var q=e.state&&typeof e.state.q==="number"?e.state.q:0;
if(q>=Q.length&&pick.length>=Q.length){cur=Q.length;finish();return}
cur=Math.min(q,Q.length-1,pick.length);showQuiz();render(true)});
window.addEventListener("resize",function(){if(!$("result").hidden)fitFormula()});
$("retry").onclick=function(){cur=0;pick=[];history.pushState({q:0},"");showQuiz();render(true);$("quiz").scrollIntoView({behavior:"smooth"})};
$("copy").onclick=function(){var u=$("copy").dataset.url;if(navigator.share){navigator.share({title:"ぶんしんだん",text:"わたしと混ぜたら何が起きる？",url:u}).catch(function(){})}else if(navigator.clipboard){navigator.clipboard.writeText(u).then(function(){$("copied").textContent="リンクをコピーしました。友だちに送ると、2人の分子の反応が見られます。"},function(){$("copied").textContent="このリンクを友だちに送ってください："+u})}else{$("copied").textContent="このリンクを友だちに送ってください："+u}};

Promise.all(["molecules","reactions","elements","questions"].map(function(n){return fetch("data/"+n+".json").then(function(r){if(!r.ok)throw new Error(n);return r.json()})}))
.then(function(d){M=d[0];R=d[1];d[2].forEach(function(e){E[e.symbol]=e});Q=d[3].questions;AX=d[3].axes;SC=d[3].scale;
var p=partner&&byId(partner);if(p){$("invite").textContent="友だちの分身は「"+p.ja+"」でした。あなたも診断すると、2人の反応がわかります。";$("invite").hidden=false}else partner=null;
history.replaceState({q:0},"");$("quiz").removeAttribute("aria-busy");render()})
.catch(function(){$("qt").textContent="データを読み込めませんでした。ページを開き直してください。";$("opts").innerHTML="";$("qn").textContent="";$("prog").hidden=true;$("quiz").removeAttribute("aria-busy")});
})();
