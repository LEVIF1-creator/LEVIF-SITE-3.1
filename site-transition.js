/* LEVIF V5 — viewport-driven binary / ink transitions. */
(function cinematicEngine(){
"use strict";
const carickat=new Set(["/index-carickat.html","/a-propos.html","/animaux.html","/boutique.html","/caricatures.html","/commande.html","/contact.html","/expression-corporelle.html","/galerie.html","/heros.html","/originaux.html","/process.html","/projet-le-chat.html","/soutien.html"]);
const flux=new Set(["/catalogue-flux.html","/flux/","/flux/programme/","/flux/metiers/","/flux/sites/","/flux/offres/","/flux/recherche/","/flux/produits/","/flux/relation-client/","/flux/machine/","/flux/marketplace/","/flux/marketplace/produit.html","/flux/marketplace/compte.html","/flux/marketplace/commande.html","/flux/titan-catalogue/","/flux/industrial/","/flux/telechargements/"]);
const normal=p=>{p=p.toLowerCase();if(p==="/index.html")return "/";if(p.startsWith("/flux/")&&p.endsWith("/index.html"))return p.slice(0,-10);if(p==="/flux")return "/flux/";if(p.startsWith("/flux/")&&!p.endsWith("/")&&!p.split("/").pop().includes("."))return p+"/";return p};
const branch=p=>{p=normal(p);return flux.has(p)||p.startsWith("/flux/")?"flux":carickat.has(p)||p.startsWith("/carickat/")?"carickat":/^\/(?:index-yoss[yi]\.html|yoss[yi](?:\/|$)|yossi-lab-v2\.html)/.test(p)?"yossi":p==="/index-beb.html"||p.startsWith("/beb/")?"beb":"portal"};
const supported=p=>flux.has(normal(p))||carickat.has(normal(p));
const reduced=matchMedia("(prefers-reduced-motion: reduce)");
const disabled=()=>reduced.matches||document.body.classList.contains("motion-off")||document.documentElement.classList.contains("motion-reduced");
const key="levif-cinematic-v5";
const clamp=x=>Math.max(0,Math.min(1,x));
const smooth=x=>{x=clamp(x);return x*x*(3-2*x)};
const hash=(x,y,s)=>{let n=Math.imul(x+1,374761393)^Math.imul(y+1,668265263)^s;n=Math.imul(n^(n>>>13),1274126177);return ((n^(n>>>16))>>>0)/4294967296};
let locked=false,canvas=null,raf=0,timer=0,legacy=null;
function reset(){cancelAnimationFrame(raf);clearTimeout(timer);canvas?.remove();canvas=null;legacy?.classList.remove("is-active");locked=false}
function color(s){const m=s.match(/[\d.]+/g);return m&&m.length>=3?[+m[0],+m[1],+m[2],m.length>3?+m[3]:1]:[0,0,0,0]}
function luminance(c){return (.2126*c[0]+.7152*c[1]+.0722*c[2])/255}
function inside(r,x,y){return x>=r.left&&x<=r.right&&y>=r.top&&y<=r.bottom}
function capture(w,h,step,seed,mode){
 const cache=new WeakMap(),imageCache=new WeakMap(),cells=[];
 const rootBg=color(getComputedStyle(document.body).backgroundColor);
 function info(el){
  if(cache.has(el))return cache.get(el);
  const cs=getComputedStyle(el),r=el.getBoundingClientRect(),bg=color(cs.backgroundColor),fg=color(cs.color),rects=[];
  if(!["SCRIPT","STYLE","NOSCRIPT"].includes(el.tagName)){
   for(const node of el.childNodes){
    if(node.nodeType!==3||!node.textContent.trim())continue;
    const range=document.createRange();range.selectNodeContents(node);
    for(const box of range.getClientRects()){if(box.bottom>0&&box.top<h&&box.right>0&&box.left<w)rects.push(box);if(rects.length>=48)break}
    if(rects.length>=48)break;
   }
  }
  const v={r,bg,fg,rects,graphic:cs.backgroundImage!=="none"||!!el.closest("svg")||["VIDEO","CANVAS","INPUT","SELECT","TEXTAREA","BUTTON","IFRAME"].includes(el.tagName),border:parseFloat(cs.borderTopWidth)||parseFloat(cs.borderLeftWidth)||0};cache.set(el,v);return v;
 }
 function imageWeight(el,r,x,y){
  if(!imageCache.has(el)){let pixels=null;try{const c=document.createElement("canvas");c.width=c.height=40;const g=c.getContext("2d",{willReadFrequently:true});g.drawImage(el,0,0,40,40);pixels=g.getImageData(0,0,40,40).data}catch{}imageCache.set(el,pixels)}
  const data=imageCache.get(el);if(!data)return .85;
  const ix=Math.max(0,Math.min(39,Math.floor((x-r.left)/Math.max(1,r.width)*40))),iy=Math.max(0,Math.min(39,Math.floor((y-r.top)/Math.max(1,r.height)*40))),i=(iy*40+ix)*4;
  return data[i+3]/255*(.35+.65*Math.max(luminance([data[i],data[i+1],data[i+2]]),1-luminance([data[i],data[i+1],data[i+2]])));
 }
 const cols=Math.ceil(w/step),rows=Math.ceil(h/step);
 for(let j=0;j<rows;j++)for(let i=0;i<cols;i++){
  const x=i*step,y=j*step,cx=Math.min(w-1,x+step/2),cy=Math.min(h-1,y+step/2),noise=hash(i,j,seed),el=document.elementFromPoint(cx,cy);let weight=.12;
  if(el){
   const v=info(el),r=v.r;
   if(v.rects.some(box=>inside(box,cx,cy)))weight=1;
   else if(el.tagName==="IMG")weight=imageWeight(el,r,cx,cy);
   else if(v.graphic)weight=.78;
   else if(v.border&&Math.min(Math.abs(cx-r.left),Math.abs(cx-r.right),Math.abs(cy-r.top),Math.abs(cy-r.bottom))<step*.8)weight=.88;
   else if(v.bg[3]>.15&&el!==document.body&&el!==document.documentElement)weight=.25+.45*Math.abs(luminance(v.bg)-luminance(rootBg));
   else if(el.parentElement&&info(el.parentElement).rects.some(box=>inside(box,cx,cy)))weight=.9;
  }
  const wave=mode==="flux"?.42*(cy/h)+.10*(cx/w)+.14*noise:.42*(cx/w)+.10*Math.sin(cy/h*6.28)+.15*noise;
  cells.push({x,y,i,j,weight,noise,threshold:clamp(wave)*.9});
 }
 return cells;
}
function paint(mode,arrival,seed,done){
 const w=Math.max(1,innerWidth),h=Math.max(1,innerHeight),step=Math.max(w<700?12:14,Math.ceil(Math.sqrt(w*h/(w<700?1600:2800))));
 const cells=capture(w,h,step,seed,mode),c=document.createElement("canvas"),g=c.getContext("2d",{alpha:true});if(!g)throw Error("Canvas unavailable");
 const dpr=Math.min(devicePixelRatio||1,1.5);c.width=Math.round(w*dpr);c.height=Math.round(h*dpr);g.setTransform(dpr,0,0,dpr,0,0);
 c.className="levif-cinematic-v5";c.setAttribute("aria-hidden","true");
 Object.assign(c.style,{position:"fixed",inset:"0",width:"100%",height:"100%",zIndex:"2147483647",pointerEvents:"auto",display:"block",margin:"0",padding:"0",border:"0"});
 const binary=mode==="flux",duration=arrival?660:740;
 function draw(amount,t){
  g.clearRect(0,0,w,h);
  for(const p of cells){
   const k=smooth((amount-p.threshold)/.42);if(k<=0)continue;
   g.globalAlpha=k;g.fillStyle=binary?"#020805":"#eee9df";g.fillRect(p.x,p.y,step+.5,step+.5);
  }
  g.font=(binary?"500 ":"")+Math.max(9,Math.floor(step*.85))+"px ui-monospace,monospace";g.textAlign="center";g.textBaseline="middle";
  for(const p of cells){
   const k=smooth((amount-p.threshold)/.42);if(k<=.05)continue;
   const bridge=smooth((amount-.78)/.22),intensity=(p.weight*(1-bridge)+(.42+.30*p.noise)*bridge)*(.72+.28*p.noise),phase=bridge>.98?0:Math.floor(t/110);
   if(binary){
    const shift=Math.sin(p.i*.53+p.noise*5)*step*.35*k;
    const fall=(p.noise-.35)*step*2.4*Math.sin(k*Math.PI);
    g.globalAlpha=k*(.12+.86*intensity);
    g.fillStyle=intensity>.65?"#c3ffcf":intensity>.35?"#49c875":"#176b37";
    g.fillText(hash(p.i,p.j,seed+phase)<.5?"0":"1",p.x+step*.5+shift,p.y+step*.5+fall);
   }else if(intensity>.16||p.noise>.72){
    g.globalAlpha=k*(.15+.7*intensity);g.strokeStyle=intensity>.65?"#22201d":"#625c50";g.lineWidth=.55+intensity*1.1;
    const bend=(p.noise-.5)*step,dx=step*(.35+.55*intensity),dy=step*(.3+.5*p.noise);
    g.beginPath();g.moveTo(p.x+step*.12,p.y+step*.82+bend*.2);g.quadraticCurveTo(p.x+dx*.5,p.y+step*.5+bend,p.x+dx,p.y+step*.82-dy);g.stroke();
    if(intensity>.65){g.globalAlpha*=.55;g.beginPath();g.moveTo(p.x+step*.2,p.y+step*.45);g.lineTo(p.x+step*.82,p.y+step*.78);g.stroke()}
   }
  }
  g.globalAlpha=1;
 }
 canvas=c;draw(arrival?1:0,0);document.body.append(c);
 const start=performance.now();
 function frame(now){if(canvas!==c)return;const t=clamp((now-start)/duration);draw(arrival?1-t:t,now-start);if(t<1)raf=requestAnimationFrame(frame);else done()}
 raf=requestAnimationFrame(frame);
}
function defaultTransition(dest){
 if(!legacy){legacy=document.createElement("div");legacy.id="transition-signal";legacy.setAttribute("aria-hidden","true");legacy.innerHTML='<div class="transition-static"></div><div class="transition-word">CONNECTING...</div><div class="transition-progress"></div>';document.body.append(legacy)}
 legacy.dataset.mode="default";legacy.classList.add("is-active");timer=setTimeout(()=>location.assign(dest),620);
}
function arrival(){
 let a;try{a=JSON.parse(sessionStorage.getItem(key)||"null");sessionStorage.removeItem(key)}catch{}
 if(!a||disabled()||Date.now()-a.time>30000||!supported(location.pathname)||a.mode!==branch(location.pathname))return;
 let u;try{u=new URL(a.url)}catch{return}
 if(u.origin!==location.origin||normal(u.pathname)!==normal(location.pathname)||u.search!==location.search)return;
 locked=true;
 try{paint(a.mode,true,a.seed,reset);timer=setTimeout(reset,1200)}catch{reset()}
}
function click(e){
 const link=e.target.closest?.("a[href]");if(!link||e.defaultPrevented||e.button!==0||e.ctrlKey||e.metaKey||e.shiftKey||e.altKey||link.hasAttribute("download")||link.hasAttribute("data-no-transition")||(link.target&&link.target!=="_self"))return;
 let dest;try{dest=new URL(link.href,location.href)}catch{return}
 if(dest.origin!==location.origin||!["http:","https:"].includes(dest.protocol)||normal(dest.pathname)===normal(location.pathname)||link.closest("[contenteditable=true]"))return;
 if(branch(location.pathname)==="portal"&&link.matches(".choice"))return;
 const from=branch(location.pathname),to=branch(dest.pathname),mode=from===to&&supported(location.pathname)&&supported(dest.pathname)?from:null;
 if(!mode&&from===to)return;
 if(!mode&&!(supported(dest.pathname)||["/","/index-beb.html","/index-yossi.html","/index-yossy.html","/yossi-lab-v2.html"].includes(normal(dest.pathname))))return;
 e.preventDefault();e.stopImmediatePropagation();if(locked)return;
 if(disabled()||document.hidden){location.assign(dest.href);return}
 locked=true;
 if(!mode){defaultTransition(dest.href);return}
 sound(mode);
 const seed=(Math.random()*2147483647)|0;
 try{sessionStorage.setItem(key,JSON.stringify({url:dest.href,mode,seed,time:Date.now()}))}catch{}
 let sent=false;const go=()=>{if(sent)return;sent=true;location.assign(dest.href)};
 try{paint(mode,false,seed,go);timer=setTimeout(go,1200)}catch{go()}
}
window.addEventListener("pageshow",e=>{if(e.persisted)reset()});
window.addEventListener("pagehide",()=>{cancelAnimationFrame(raf);clearTimeout(timer)});
reduced.addEventListener?.("change",e=>{if(e.matches&&canvas){canvas.style.visibility="hidden"}});
document.addEventListener("click",click,true);
function sound(mode){try{if(localStorage.getItem("levif-fx-muted")==="1")return;const A=window.AudioContext||window.webkitAudioContext;if(!A)return;const a=new A(),t=a.currentTime,d=.48,b=a.createBuffer(1,Math.floor(a.sampleRate*d),a.sampleRate),v=b.getChannelData(0);for(let i=0;i<v.length;i++)v[i]=(Math.random()*2-1)*(1-i/v.length);const n=a.createBufferSource(),f=a.createBiquadFilter(),gain=a.createGain();n.buffer=b;f.type="bandpass";f.frequency.setValueAtTime(mode==="carickat"?1800:650,t);f.frequency.exponentialRampToValueAtTime(mode==="carickat"?450:2600,t+d);gain.gain.setValueAtTime(.035,t);gain.gain.exponentialRampToValueAtTime(.001,t+d);n.connect(f).connect(gain).connect(a.destination);n.start();const o=a.createOscillator(),og=a.createGain();o.type=mode==="carickat"?"sine":"triangle";o.frequency.setValueAtTime(mode==="carickat"?160:240,t);o.frequency.exponentialRampToValueAtTime(mode==="carickat"?70:1100,t+.2);og.gain.setValueAtTime(.018,t);og.gain.exponentialRampToValueAtTime(.001,t+.25);o.connect(og).connect(a.destination);o.start();o.stop(t+.26);n.onended=()=>a.close().catch(()=>{});a.resume().catch(()=>{})}catch{}}
function audioControl(){if(!["flux","carickat"].includes(branch(location.pathname)))return;const b=document.createElement("button");b.type="button";b.className="levif-fx-audio";function refresh(){let muted=false;try{muted=localStorage.getItem("levif-fx-muted")==="1"}catch{}b.textContent=muted?"Son FX : OFF":"Son FX : ON";b.setAttribute("aria-pressed",String(!muted))}b.onclick=()=>{try{localStorage.setItem("levif-fx-muted",localStorage.getItem("levif-fx-muted")==="1"?"0":"1")}catch{}refresh()};refresh();document.body.append(b)}

function accessibility(){
 document.documentElement.dataset.levifUniverse=branch(location.pathname);
 if(document.querySelector("a.skip,a.skip-link,a.levif-skip"))return;
 const main=document.querySelector("main,[role=main]")||document.querySelector(".hero")||document.querySelector("h1");if(!main)return;
 if(!main.id)main.id="levif-main";if(!main.hasAttribute("tabindex"))main.tabIndex=-1;
 const skip=document.createElement("a");skip.className="levif-skip";skip.href="#"+main.id;skip.textContent="Aller au contenu";document.body.prepend(skip);
 skip.addEventListener("click",()=>main.focus({preventScroll:true}));
}
accessibility();
arrival();
audioControl();
})();
