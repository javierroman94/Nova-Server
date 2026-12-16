"use strict";
const el=id=>document.getElementById(id);
const buttons=[...document.querySelectorAll("[data-action]")];
let token="", busy=false, allowed=[];
function controls(enabled){buttons.forEach(b=>b.disabled=!enabled||!allowed.includes(b.dataset.action));}
async function request(path,method="GET"){
  const response=await fetch(path,{method,headers:{Authorization:"Bearer "+token},cache:"no-store",credentials:"omit",redirect:"error"});
  if(!response.ok)throw new Error("Request failed: "+response.status);
  return response.json();
}
async function refresh(){
  const caps=await request("/capabilities");
  allowed=Array.isArray(caps.actions)?caps.actions:[];
  el("mode").textContent="Mode: "+caps.mode;
  el("players-section").hidden=!caps.players;
  el("logs-section").hidden=!caps.logs;
  if(caps.logs){try{const logs=await request("/logs");el("logs").textContent=logs.text||"No output yet";}catch{el("logs").textContent="Unavailable";}}
  const routes=["status","mods","metrics",...(caps.players?["players"]:[])];
  const values=await Promise.allSettled(routes.map(route=>request("/"+route)));
  const data=i=>values[i]?.status==="fulfilled"?values[i].value:null;
  const display=v=>v===null?"Unavailable":JSON.stringify(v,null,2);
  const status=data(0),mods=data(1),metrics=data(2);
  if(caps.mode==="horizon"){
    el("status").textContent=display(status);
    el("metrics").textContent=display(metrics);
    const li=document.createElement("li");li.textContent=display(mods);
    el("mods").replaceChildren(li);
    el("players").textContent=display(data(3));
  }else{
    el("status").textContent=typeof status?.running==="boolean"?(status.running?"Running (PID "+status.pid+")":status.external_lock?"Stopped in panel; external or stale lock present":("Stopped"+(Number.isInteger(status.exit_code)?" (exit "+status.exit_code+")":""))):"Unavailable";
    el("metrics").textContent="RAM: "+(Number.isFinite(metrics?.rss_bytes)?(metrics.rss_bytes/1048576).toFixed(1)+" MiB":"Unavailable")+" | CPU time: "+(Number.isFinite(metrics?.cpu_seconds)?metrics.cpu_seconds.toFixed(2)+" s":"Unavailable");
    el("mods").replaceChildren(...(Array.isArray(mods?.mods)?mods.mods:["Unavailable"]).map(name=>{const li=document.createElement("li");li.textContent=name;return li;}));
    if(status?.running!==false)allowed=allowed.filter(a=>a!=="backup");
  }
}
async function operate(action){
  if(busy||(action&&!allowed.includes(action)))return;
  busy=true; controls(false); el("connect").disabled=true; el("disconnect").disabled=true;
  try{if(action){const result=await request("/"+action,"POST");if(action==="backup")el("backup-result").textContent="Created: "+result.archive;}await refresh();el("message").textContent="Connected";controls(true);}
  catch(error){el("message").textContent=error.message;el("status").textContent="Unavailable";el("metrics").textContent="Unavailable";el("mods").replaceChildren();el("logs").textContent="";el("logs-section").hidden=true;token="";}
  finally{busy=false;el("connect").disabled=false;el("disconnect").disabled=false;}
}
el("connect").addEventListener("click",()=>{if(busy)return;const supplied=el("token").value;if(supplied)token=supplied;el("token").value="";if(token)operate();});
el("disconnect").addEventListener("click",()=>{token="";allowed=[];el("mode").textContent="Mode: unknown";el("players").textContent="";el("players-section").hidden=true;el("logs").textContent="";el("logs-section").hidden=true;el("token").value="";controls(false);el("status").textContent="Not connected";el("metrics").textContent="Not connected";el("backup-result").textContent="";el("mods").replaceChildren();el("message").textContent="Disconnected";});
buttons.forEach(b=>b.addEventListener("click",()=>{if(b.dataset.action!=="start"&&!window.confirm("Confirm "+b.dataset.action+"?"))return;operate(b.dataset.action);}));
