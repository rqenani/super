
const API = location.origin + "/api";
function fmtDate(iso){ const d=new Date(iso); return d.toLocaleDateString("sq-AL",{day:"2-digit",month:"2-digit",year:"numeric"}); }
function card(a,big=false){ const cls=big?"md:col-span-2":""; return `<article class="bg-white border rounded-xl overflow-hidden shadow ${cls}"><a href="/article/${a.id}">${a.image_url?`<img src="${a.image_url}" class="w-full ${big?'h-72':'h-44'} object-cover">`:""}<div class="p-4"><div class="text-xs text-gray-500 mb-1">${a.category} • ${fmtDate(a.created_at)}</div><h3 class="text-lg font-semibold mb-1">${a.title}</h3><p class="text-sm text-gray-600 line-clamp-3">${a.summary || a.content.slice(0,160)}</p></div></a></article>`; }
async function fetchJSON(u){ const r=await fetch(u); return r.json(); }
async function init(){
  document.getElementById("year").textContent=new Date().getFullYear();
  const cats=await fetchJSON(`${API}/categories`);
  document.getElementById("navCats").innerHTML=cats.map(c=>`<a class="hover:text-orange-600" href="#" onclick="filterCat('${c.name}');return false;">${c.name}</a>`).join("");
  const latest=await fetchJSON(`${API}/articles?status=published&limit=20`);
  document.getElementById("ticker").innerHTML=`<div>${latest.map(a=>`<span class="mx-3">• ${a.title}</span>`).join("")}</div>`;
  const pinned=latest.filter(a=>a.pinned).slice(0,4);
  const hero=(pinned.length?pinned:latest.slice(0,4));
  document.getElementById("hero").innerHTML=hero.map((a,i)=>card(a,i===0)).join("");
  document.getElementById("latest").innerHTML=latest.slice(0,8).map(a=>card(a)).join("");
  document.getElementById("world").innerHTML=latest.filter(a=>a.category==="Botë").slice(0,8).map(a=>card(a)).join("");
}
window.filterCat=async (cat)=>{
  const items=await fetchJSON(`${API}/articles?status=published&category=${encodeURIComponent(cat)}`);
  document.getElementById("latest").innerHTML=items.slice(0,8).map(a=>card(a)).join("");
  document.getElementById("world").innerHTML="";
}
window.doSearch=async ()=>{
  const q=document.getElementById("q").value.trim(); if(!q) return;
  const items=await fetchJSON(`${API}/articles?status=published&q=${encodeURIComponent(q)}`);
  document.getElementById("latest").innerHTML=items.slice(0,8).map(a=>card(a)).join("");
  document.getElementById("world").innerHTML="";
}
init().catch(console.error);
