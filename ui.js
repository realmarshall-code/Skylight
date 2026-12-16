sessionStorage.removeItem("keySky"); const $ = s => document.querySelector(s);
let current, busy=false, timer, sequence=0;
const form=$("#control"), button=$("#apply"), output=$("output");
function preview() {
  const action=$("#action").value;
  for(const label of document.querySelectorAll("[data-op]")){
    label.hidden = label.dataset.op!==action;
    label.lastElementChild.disabled=label.hidden||busy;
  }
  const raw=$("#"+action).value;
  const value=action==="rgb"?raw.slice(1).match(/../g).map(v=>parseInt(v,16)):Number(raw);
  const label=action==="power"?(value?"On":"Off"):action==="brightness"?raw+"%":action==="white"?raw+" K":raw.toUpperCase();
  const target="all";
  $("#preview").textContent="Preview · "+(target==="all"?"All lights":target)+" → "+label;
  return {target,action,value,revision:current?.revision};
}
form.oninput=()=>{output.textContent="";preview()};
form.onsubmit=e=>e.preventDefault(); button.onclick=async e=>{
  e.preventDefault();
  if(!current||busy||!form.reportValidity())return;
  const request=preview(), summary=$("#preview").textContent.slice(10);
  busy=true;sequence++;clearTimeout(timer);
  for(const el of form.elements)el.disabled=true;
  output.textContent="Applying…";
  try{
    const response=await fetch("/api/apply",{method:"POST",headers:{"Content-Type":"application/json","X-SkyLight":"apply"},body:JSON.stringify(request),signal:AbortSignal.timeout(55000)});
    if(!response.ok){
      output.textContent=response.status===423?"Controller check in progress. Try again.":response.status===409?"Mode changed. Review the preview and try again.":"Request rejected. Check the settings.";
      return;
    }
    const results=await response.json();
    output.textContent=summary+"\n"+Object.entries(results).map(([n,r])=>n+" · "+r).join("\n");
  }catch{output.textContent="Outcome unknown. Check status before applying again."}
  finally{busy=false;$("#action").disabled=false;preview();update()}
};
function render(data) {
  if(current && current.revision!==data.revision) output.textContent="Mode or settings changed. Review before applying.";
  scheduleView(data);
  studioStatus(data);
  renderHouse(data);
  current=data;
  button.disabled=busy;
  $("#badge").textContent=data.mode==="live"?"Live · changes lights":"Simulation only";
  $("section").hidden = false;
  $("[role=alert]").textContent = "";
  $("#mode").textContent = data.mode === "live" ? "Live · reported" : "Simulation · sample data";
  $("#group").textContent = data.group;
  $("#count").textContent = data.available + " of 2 " + (data.mode === "live" ? "verified" : "simulated");
  $("#refresh").textContent = "Polling interval " + data.interval + "s · Local time";
  $("#cards").replaceChildren();
  for (const [name, row] of Object.entries(data.devices)) {
    const card = $("template").content.firstElementChild.cloneNode(true);
    const valid = ["verified", "simulated"].includes(row.state);
    card.querySelector("small").textContent = row.state;
    if (!valid) card.querySelector("small").className = "bad";
    card.querySelector("h2").textContent = name + " · H805A";
    card.querySelector("strong").textContent = valid ? (row.power ? "On" : "Off") : "Unknown";
    const fields = card.querySelectorAll("dd");
    fields[0].textContent = valid ? row.brightness + "%" : "—";
    fields[1].textContent = valid ? row.color : "—";
    fields[2].textContent = row.checked ? new Date(row.checked*1000).toLocaleTimeString() : "—";
    $("#cards").append(card);
  }
}

async function update(){
  const id=++sequence;
  try{
    const response=await fetch("/api/status",{signal:AbortSignal.timeout(5000)});
    if(!response.ok)throw Error();
    const data=await response.json();
    if(id===sequence)render(data);
  }catch{
    if(id!==sequence)return;
    current=null;button.disabled=true;
    $("section").hidden=true;
    $("[role=alert]").textContent="Dashboard unavailable. Retrying…";
  }
  if(id===sequence)timer=setTimeout(update,5000);
}

const val=id=>$("#"+id).value;
const set=(id,v)=>$("#"+id).value=v;
const txt=(id,t)=>$("#"+id).textContent=t;
const show=(id,visible)=>$("#"+id).hidden=!visible;
const click=(id,fn)=>$("#"+id).onclick=fn;
let loaded, editing, editRevision, month, toast, palette=[];
function message(t){
  txt("notice",t);show("notice",true);clearTimeout(toast);
  toast=setTimeout(()=>show("notice",false),6000);
}
function element(tag,text){
  const el=document.createElement(tag);el.textContent=text;return el;
}
function timeLabel(s){
  const [h,m]=s.slice(-5).split(":");return (+h%12||12)+":"+m+(+h>=12?" PM":" AM");
}
function describe(n){
  const color=n.design?effectLabel(n.design.effect):n.colors.length>1?"Static repeat · preview only":n.colors[0]||n.kelvin+" K";
  return timeLabel(n.start)+" – "+timeLabel(n.end)+(n.start.slice(0,10)!==n.end.slice(0,10)?" next day":"")+(n.name===n.scheme?"":" · "+n.scheme)+" · "+color+" · "+n.brightness+"%";
}
function scheduleView(data){
  const n=data.today,u=data.upcoming;
  txt("toggle",data.mode==="live"?"Switch to simulation":"Switch to live");
  txt("enable",data.enabled?"Pause schedule":"Enable schedule");
  txt("tonight","Tonight · "+n.name);
  txt("night",describe(n));
  txt("next","Sunset "+timeLabel(n.sunset)+" · "+(data.enabled?"Next":"Paused · Next planned")+" "+u.action+" · "+u.at.slice(0,10)+" at "+timeLabel(u.at));
  txt("last",data.outcome);
  if(loaded!==data.revision){
    loaded=data.revision;
    const p=data.plan;
    schemeOptions("defaultScheme",p,p.defaultScheme);set("off",p.off);set("offset",p.offset);
    set("source",p.start==="sunset"?"sunset":"fixed");
    if(p.start!=="sunset")set("on",p.start);
    $("#source").onchange();
    if(!month){set("day",n.day);month=n.day.slice(0,7)}
    $("#picker").close();show("event",false);
    calendar(data);
    if(!$("#calendar").hidden)sampleDay(data)
  }
}
async function post(path,body){
  const response=await fetch("/api/"+path,{method:"POST",headers:{"Content-Type":"application/json","X-SkyLight":"apply"},body:JSON.stringify(body),signal:AbortSignal.timeout(10000)});
  if(!response.ok)throw Error(response.status===423?"Lights are busy. Try again shortly.":response.status===409?"Settings changed. Reload before saving.":"Check times, event dates and overlaps. Confirm each experimental effect before enabling live schedules.");
  return response.json();
}
async function save(change){
  if(!current||busy)return;
  busy=true;sequence++;clearTimeout(timer);button.disabled=true;
  try{
    const data=await post("settings",{revision:current.revision,...change});
    render(data);message("Saved · "+(data.enabled?"Schedule enabled":"Schedule paused"));return true;
  }catch(error){message(error.message)}
  finally{busy=false;update()}
}
click("toggle",()=>{
  const mode=current.mode==="live"?"simulation":"live";
  if(confirm("Switch both strands to "+mode+" for all users? This pauses scheduled actions and leaves the lights unchanged."))save({mode});
});
click("enable",()=>{
  if(!current.enabled && current.mode==="live" && !confirm("Enable automatic live changes on both strands? First disable competing Govee schedules. The next scheduled action will run."))return;
  save({enabled:!current.enabled});
});
$("#source").onchange=()=>{
  const sun=val("source")==="sunset";show("adjust",sun);show("fixed",!sun);
  $("#offset").disabled=!sun;$("#on").disabled=sun;
};
$("#settings").onsubmit=e=>{
  e.preventDefault();
  save({plan:{...current.plan,defaultScheme:val("defaultScheme"),start:val("source")==="sunset"?"sunset":val("on"),offset:+val("offset"),off:val("off")}});
};
for(const b of document.querySelectorAll("nav button"))b.onclick=()=>{
  if(!$("#event").hidden && !b.classList.contains("selected")){
    if(!confirm("Discard unsaved event edits?"))return;
    show("event",false);
  }
  for(const page of document.querySelectorAll(".page"))page.hidden=page.id!==b.dataset.page;
  for(const other of document.querySelectorAll("nav button"))other.classList.toggle("selected",other===b);
  if(b.dataset.page==="calendar")sampleDay(current);
};
function strip(id,colors){
  const box=element("div","");box.className="strip";
  for(let i=0;i<72;i++){
    const dot=element("i","");dot.style.backgroundColor=colors[i%colors.length];box.append(dot);
  }
  $("#"+id).append(box);
}
async function sampleDay(data){
  const day=val("day");if(!day)return;
  try{
    const n=await post("preview",{revision:data.revision,day});
    if(day!==val("day")||loaded!==data.revision)return;
    txt("sample",n.name+" · "+describe(n));
    strip("sample",n.design?designColors(n.design):n.colors.length?n.colors:["#fff0d0"]);
  }catch(e){message(e.message)}
}
function includesDay(e,day){
  if(!e.enabled||day<e.first)return false;
  if(!e.annual)return day<=e.last;
  const a=e.first.slice(5),b=e.last.slice(5),x=day.slice(5);
  return a<=b?x>=a&&x<=b:x>=a||x<=b;
}
function calendar(data){
  const grid=$("#grid"),list=$("#list");
  grid.replaceChildren();list.replaceChildren();
  const first=new Date(month+"-01T12:00:00");
  txt("month",first.toLocaleString("en-US",{month:"long",year:"numeric"}));
  for(const day of ["Sun","Mon","Tue","Wed","Thu","Fri","Sat"])grid.append(element("span",day));
  for(let i=0;i<first.getDay();i++)grid.append(element("span",""));
  const count=new Date(first.getFullYear(),first.getMonth()+1,0).getDate();
  for(let i=1;i<=count;i++){
    const iso=month+"-"+String(i).padStart(2,"0"),b=element("button",i);
    const event=data.plan.events.find(e=>includesDay(e,iso));
    if(event){b.classList.add("holiday");b.title=event.name}
    if(iso===val("day"))b.classList.add("chosen");
    b.onclick=()=>{set("day",iso);$("#day").onchange()};grid.append(b);
  }
  if(!data.plan.events.length)list.append(element("p","No events yet. Add an event to override the default routine."));
  Object.entries(data.plan.events).sort((a,b)=>a[1].first.localeCompare(b[1].first)).forEach(([index,e])=>{
    const i=Number(index);
    const row=element("article","");row.className="bar";
    const info=element("div",e.name+(e.enabled?"":" · disabled"));
    info.append(element("p",pretty(e.first)+(e.first===e.last?"":" – "+pretty(e.last)))); 
    info.append(element("p",e.scheme+(e.annual?" · yearly":"")));
    const edit=element("button","Edit");edit.onclick=()=>editor(i);row.append(info,edit);list.append(row);
  });
}
$("#day").onchange=()=>{
  if(!val("day")||!$("#day").validity.valid)return;
  month=val("day").slice(0,7);calendar(current);sampleDay(current);
};
for(const [id,d] of [["prev",-1],["forward",1]])click(id,()=>{
  const date=new Date(month+"-01T12:00:00Z");date.setUTCMonth(date.getUTCMonth()+d);
  if(date.getUTCFullYear()<2007||date.getUTCFullYear()>2099)return;
  set("day",date.toISOString().slice(0,10));$("#day").onchange();
});
function pattern(){
  const d=current.plan.library[val("eventDesign")];
  txt("pattern","");strip("pattern",designColors(d));
  txt("limit",summaryOf(d)+" · "+effectState(d,current));
}
function editor(i){
  if(!$("#event").hidden&&!confirm("Discard unsaved event edits?"))return;
  if(!val("day")||!$("#day").validity.valid)return message("Select a valid calendar date.");
  editing=i;editRevision=current.revision;
  const e=current.plan.events[i]||{name:"",first:val("day"),last:val("day"),enabled:true,annual:false,scheme:current.plan.defaultScheme};
  txt("editTitle",i<0?"New event":"Edit event");
  set("name",e.name);set("first",e.first);set("end",e.last);updateDates();
  $("#annual").checked=e.annual;$("#enabled").checked=e.enabled;schemeOptions("eventDesign",current.plan,e.scheme);pattern();
  show("delete",i>=0);show("event",true);$("#name").focus({preventScroll:true});$("#event").scrollIntoView({block:"start"});
}
click("newEvent",()=>{set("day",current.today.day);month=val("day").slice(0,7);calendar(current);editor(-1)});
click("add",()=>editor(-1));click("cancel",()=>show("event",false));
function saveEvent(e){
  if(editRevision!==current.revision)return message("Reopen this event before saving.");
  const events=[...current.plan.events];
  if(!e)events.splice(editing,1);else if(editing<0)events.push(e);else events[editing]=e;
  return save({plan:{...current.plan,events}});
}
$("#event").onsubmit=e=>{
  e.preventDefault();saveEvent({name:val("name").trim(),first:val("first"),last:val("end"),scheme:val("eventDesign"),annual:$("#annual").checked,enabled:$("#enabled").checked});
};
click("delete",()=>{if(editing>=0&&confirm("Delete this event?"))saveEvent(null)});

// Store local calendar dates as ISO strings. UTC arithmetic avoids DST shifts.
const dateFormat=new Intl.DateTimeFormat("en-US",{weekday:"short",month:"short",day:"numeric",year:"numeric",timeZone:"UTC"});
function pretty(iso){return dateFormat.format(new Date(iso+"T12:00:00Z"))}
const picker=$("#picker");
let field,viewMonth;
for(let m=0;m<12;m++)$("#pickMonth").add(new Option(new Date(2024,m,1).toLocaleString("en-US",{month:"long"}),m));
for(let y=2007;y<=2099;y++)$("#pickYear").add(new Option(y,y));
function updateDates(){
  for(const id of ["first","end"]){
    const label=pretty(val(id));
    txt(id+"Button",label);
    $("#"+id+"Button").setAttribute("aria-label",(id==="first"?"First":"Last")+" evening, "+label);
  }
  const count=1+(Date.parse(val("end"))-Date.parse(val("first")))/86400000;
  txt("duration",count+(count===1?" evening":" evenings")+" · Includes the last evening");
}
function choose(iso){
  const before=val("first");
  if(field==="first" && (val("end")===before || iso>val("end") || Date.parse(val("end"))-Date.parse(iso)>364*86400000))set("end",iso);
  set(field,iso);updateDates();picker.close();
}
function eligible(iso){
  return field==="first" || (iso>=val("first") && Date.parse(iso)-Date.parse(val("first"))<=364*86400000);
}
function drawPicker(focusDay){
  const y=viewMonth.getUTCFullYear(),m=viewMonth.getUTCMonth();
  set("pickMonth",m);set("pickYear",y);
  $("#backMonth").disabled=y===2007&&m===0;
  $("#nextMonth").disabled=y===2099&&m===11;
  const days=$("#days");days.replaceChildren();
  for(const s of ["Sun","Mon","Tue","Wed","Thu","Fri","Sat"])days.append(element("span",s));
  for(let i=0;i<viewMonth.getUTCDay();i++)days.append(element("span",""));
  const last=new Date(Date.UTC(y,m+1,0)).getUTCDate();
  for(let d=1;d<=last;d++){
    const iso=new Date(Date.UTC(y,m,d)).toISOString().slice(0,10);
    const dayButton=element("button",d);dayButton.type="button";
    dayButton.setAttribute("aria-label",pretty(iso));
    dayButton.setAttribute("aria-pressed",String(iso===val(field)));
    if(iso>=val("first")&&iso<=val("end"))dayButton.classList.add("range");
    if(iso===current.today.day)dayButton.setAttribute("aria-current","date");
    dayButton.disabled=!eligible(iso);
    dayButton.onclick=()=>choose(iso);
    days.append(dayButton);
    if(iso===focusDay)dayButton.focus();
  }
}
function openPicker(id){
  field=id;viewMonth=new Date(val(id).slice(0,7)+"-01T00:00:00Z");
  txt("pickerTitle",id==="first"?"First evening":"Last evening");
  txt("pickHint",id==="first"?"A single evening uses the same start and end date.":"Starts "+pretty(val("first"))+" · Up to 365 evenings");
  show("same",id==="end");$("#today").disabled=!eligible(current.today.day);
  picker.showModal();drawPicker(val(id));
}
for(const id of ["first","end"])click(id+"Button",()=>openPicker(id));
click("closePicker",()=>picker.close());
click("same",()=>choose(val("first")));
click("today",()=>choose(current.today.day));
for(const [id,delta] of [["backMonth",-1],["nextMonth",1]])click(id,()=>{
  viewMonth.setUTCMonth(viewMonth.getUTCMonth()+delta);drawPicker();
});
$("#pickMonth").onchange=$("#pickYear").onchange=()=>{
  viewMonth=new Date(Date.UTC(+val("pickYear"),+val("pickMonth"),1));drawPicker();
};
preview();window.addEventListener("DOMContentLoaded",update);
