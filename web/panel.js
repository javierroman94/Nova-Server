"use strict";
const el=id=>document.getElementById(id);
const buttons=[...document.querySelectorAll("[data-action]")];
let token="", busy=false;
function controls(enabled){buttons.forEach(b=>b.disabled=!enabled);}
async function request(path,method="GET"){
  const response=await fetch(path,{method,headers:{Authorization:"Bearer "+token},cache:"no-store",credentials:"omit",redirect:"error"});
  if(!response.ok)throw new Error("Request failed: "+response.status);
  return response.json();
}
async function refresh(){
  const [status,mods,metrics]=await Promise.all([request("/status"),request("/mods"),request("/metrics")]);
  el("metrics").textContent="RAM: "+(metrics.rss_bytes===null?"Unavailable":(metrics.rss_bytes/1048576).toFixed(1)+" MiB")+" | CPU time: "+(metrics.cpu_seconds===null?"Unavailable":metrics.cpu_seconds.toFixed(2)+" s");
  el("status").textContent=status.running?"Running (PID "+status.pid+")":"Stopped";
  el("mods").replaceChildren(...mods.mods.map(name=>{const li=document.createElement("li");li.textContent=name;return li;}));
}
async function operate(action){
  if(busy)return;
  busy=true; controls(false); el("connect").disabled=true; el("disconnect").disabled=true;
  try{if(action){const result=await request("/"+action,"POST");if(action==="backup")el("backup-result").textContent="Created: "+result.archive;}await refresh();el("message").textContent="Connected";controls(true);}
  catch(error){el("message").textContent=error.message;el("status").textContent="Unavailable";el("metrics").textContent="Unavailable";el("mods").replaceChildren();token="";}
  finally{busy=false;el("connect").disabled=false;el("disconnect").disabled=false;}
}
el("connect").addEventListener("click",()=>{if(busy)return;const supplied=el("token").value;if(supplied)token=supplied;el("token").value="";if(token)operate();});
el("disconnect").addEventListener("click",()=>{token="";el("token").value="";controls(false);el("status").textContent="Not connected";el("metrics").textContent="Not connected";el("backup-result").textContent="";el("mods").replaceChildren();el("message").textContent="Disconnected";});
buttons.forEach(b=>b.addEventListener("click",()=>{if(b.dataset.action!=="start"&&!window.confirm("Confirm "+b.dataset.action+"?"))return;operate(b.dataset.action);}));
