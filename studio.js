const bands=["#ffffff","#155aff","#ed2939"];
const holidayColors=["#ed2939","#ffffff","#155aff"];
const factoryColors=["#ff0000","#0cad40","#ffbd34","#fffefa","#20a650","#fd1a1a"];
let pixels=Array.from({length:72},(_,i)=>bands[Math.floor(i/12)%3]);
let historyPixels=[],motion=null,eventCopies=[],savedKey="",trialStart=0;
const lamps=[],paintButtons=[];
const designColors=d=>d.effect==="white"?[d.kelvin<3500?"#ffdaaa":d.kelvin<5200?"#fff1da":"#f4faff"]:d.effect==="solid"?[d.color]:d.effect==="christmas"?factoryColors:d.pixels;
const effectLabel=e=>Array.from($("#effect").options).find(o=>o.value===e)?.text||e;
function effectState(d,state){
  if(d.effect==="white")return "Native white request · 2700–6500 K · RGB channels set to zero";
  if(d.effect==="solid")return "Single RGB colour across both strands";
  if(d.effect==="christmas")return "Factory scene 11271 · recorded on LowerRun. The colours shown are illustrative.";
  if(state?.verified.includes(d.effect))return "Visually confirmed for scheduling · RGB only";
  return "Experimental H805A drawing · test visually before scheduling. Motion previews are approximate.";
}
function design(){
  const effect=val("effect");
  if(effect==="white")return {effect,kelvin:+val("schemeTemp")};
  if(effect==="solid")return {effect,color:val("solidColor")};
  return effect==="christmas"?{effect}:{effect,speed:+val("speed"),pixels:[...pixels]};
}
function summaryOf(d){
  return (d.effect==="white"?d.kelvin+" K · Native white":d.effect==="solid"?"RGB "+d.color:effectLabel(d.effect))+" · "+d.brightness+"%";
}
function schemeOptions(id,p,name){
  $("#"+id).replaceChildren(...Object.entries(p.library).map(([n,d])=>new Option(n+" · "+summaryOf(d),n)));
  set(id,name);
}
click("resume",()=>{
  if(current.mode==="live"&&!confirm("Resume automatic scheduling and immediately request "+(current.due?"scheme “"+current.due+"”":"power off")+" on both strands? Unconfirmed experimental effects will be skipped."))return;
  submitDesign("resume",{due:current.due});
});
function tiles(data){
  const box=$("#tiles");box.replaceChildren();
  Object.entries(data.plan.library).forEach(([name,d],i)=>{
    const card=element("article",""),edit=element("button","Edit"),apply=element("button","Apply");
    card.id="tile"+i;
    const blocked=data.mode==="live"&&!["white","solid","christmas",...data.verified].includes(d.effect);
    card.append(element("h2",name),element("p",summaryOf(d)));box.append(card);
    strip(card.id,designColors(d));
    const row=element("div","");row.className="checks";edit.className="ghost";
    edit.onclick=()=>{$("nav [data-page=studio]").click();if(!$("#studio").hidden)openScheme(name)};
    apply.disabled=blocked||!!data.trial;
    apply.onclick=()=>{
      if(current.mode==="live"&&!confirm("Turn both strands on with “"+name+"”? The schedule stays "+(current.enabled?"enabled":"paused")+"."))return;
      submitDesign("scheme",{name});
    };
    row.append(apply,edit);card.append(row);
    if(blocked)card.append(element("small","Test and confirm in Light designer first"));
  });
}
$("#eventDesign").onchange=pattern;
function studioStatus(data){
  const lib=data.plan.library||{};
  txt("due","Scheduled now · "+(data.due||"Off")+(data.canResume?"":" · Needs visual confirmation"));
  $("#resume").disabled=!data.canResume||!!data.trial;
  const key=JSON.stringify([lib,data.mode,data.verified,!!data.trial]);
  if(key!==savedKey){
    savedKey=key;tiles(data);
    const sel=$("#saved"),old=sel.value;
    sel.replaceChildren(new Option("Select a scheme",""));
    for(const name of Object.keys(lib))sel.add(new Option(name,name));
    if(Object.hasOwn(lib,old))sel.value=old;
  }
  schemeUsage(data.plan);txt("sceneState",data.requested);
  txt("protocol",effectState(design(),data));
  show("noticeTrial",!!data.trial);
  if(data.trial){
    trialStart=Date.now()+data.trial.remaining*1000;
    txt("stopTrial",data.trial.phase==="Waiting"?"Cancel test":"Restore white");
    txt("timerLabel",data.trial.phase+" · "+data.trial.remaining+" s");
  }
  show("approve",!!data.pending&&!data.trial);
  if(data.pending)txt("approve","Confirm "+effectLabel(data.pending)+" visually");
  $("#trial").disabled=!!data.trial||data.enabled;
  $("#sendDesign").disabled=!!data.trial;
  txt("sendDesign",data.mode==="live"?"Test pattern":"Simulate pattern");
}
setInterval(()=>{
  if(current?.trial)txt("timerLabel",current.trial.phase+" · "+Math.max(0,Math.ceil((trialStart-Date.now())/1000))+" s");
},500);
function remember(){
  historyPixels.push(pixels.slice());
  if(historyPixels.length>40)historyPixels.shift();
}
function paint(index,segment=false){
  if(motion||val("effect")==="christmas")return;
  remember();
  const size=segment?12:+val("brush"),start=Math.floor(index/size)*size;
  pixels.fill(val("ink"),start,start+size);
  txt("podInfo",(size===12?"Segment "+(start/12+1):"Light "+(index+1))+" · "+val("ink").toUpperCase());
  drawLamps();
}
for(let s=0;s<6;s++){
  const row=element("div","");row.className="segment";
  const b=element("button",s+1);b.setAttribute("aria-label","Paint segment "+(s+1));b.onclick=()=>paint(s*12,true);
  row.append(b);paintButtons.push(b);
  for(let n=0;n<12;n++){
    const i=s*12+n,cell=element("button",""),dot=element("i","");
    cell.onclick=()=>paint(i);cell.append(dot);lamps.push(dot);paintButtons.push(cell);row.append(cell);
  }
  $("#pods").append(row);
}
for(const [label,color] of Object.entries({Red:"#ed2939","RGB white":"#ffffff",Blue:"#155aff",Green:"#00ae53",Amber:"#ff9f10",Purple:"#9032ff",Cyan:"#00e2e8",Black:"#000000"})){
  const b=element("button","");b.title=label;b.setAttribute("aria-label",label);b.style.backgroundColor=color;
  b.onclick=()=>{set("ink",color);$("#ink").oninput()};$("#swatch").append(b);b.dataset.color=color;
}
$("#ink").oninput=()=>document.querySelectorAll("#swatch button").forEach(b=>b.classList.toggle("selected",b.dataset.color===val("ink")));
function drawLamps(step=0){
  const d=design(),fx=d.effect,colors=designColors(d);
  const shift=fx==="reverse"?step:-step;
  const pool=[...new Set(colors)];
  lamps.forEach((dot,i)=>{
    let c=colors[i%colors.length],light=1;
    if(step){
      if(["forward","reverse","christmas"].includes(fx))c=colors[(i+shift%colors.length+colors.length)%colors.length];
      if(fx==="cycle")c=pool[Math.floor(step/6)%pool.length];
      if(fx==="breathe")light=.22+.78*(1+Math.cos(step*.22))/2;
      if(fx==="twinkle")light=.18+.82*Math.pow((Math.sin(step*.32+i*4.32)+1)/2,3);
    }
    dot.style.backgroundColor=c;dot.style.setProperty("--glow",c+"70");dot.style.opacity=light;
    if(!step){
      dot.parentElement.title="Light "+(i+1)+" · "+c.toUpperCase();
      dot.parentElement.setAttribute("aria-label",dot.parentElement.title);
    }
  });
}
function pauseMotion(){
  clearInterval(motion);motion=null;
  const fx=val("effect"),fixed=fx==="static",factory=fx==="christmas";
  txt("animate","Preview motion");$("#animate").disabled=fixed;
  $("#speed").disabled=fixed||factory;
  txt("speedNum",factory?"Factory":fixed?"Still":val("speed"));
  const plain=["white","solid"].includes(fx);
  show("tempField",fx==="white");show("solidField",fx==="solid");
  for(const id of ["speedField","animate","pods","podInfo","testHelp","sendDesign","trial"])show(id,!plain);
  show("tools",!factory&&!plain);
  for(const b of paintButtons)b.disabled=factory;
  $("#pods").classList.remove("playing");
  txt("protocol",effectState(design(),current));
  txt("podInfo",factory?"Factory preview · illustrative only":"72 RGB lights · segment 1 starts at light 1");
  drawLamps();
}
$("#effect").onchange=pauseMotion;
$("#speed").oninput=()=>{const playing=!!motion;pauseMotion();if(playing)$("#animate").click()};
click("animate",()=>{
  if(motion)return pauseMotion();
  let step=0;
  motion=setInterval(()=>drawLamps(++step),val("effect")==="christmas"?220:500-4.5*Number(val("speed")));
  txt("animate","Pause preview");$("#pods").classList.add("playing");
  for(const b of paintButtons)b.disabled=true;
});
for(const [id,color] of [["flood",()=>val("ink")],["blocks",i=>bands[Math.floor(i/12)%3]],["dots",i=>holidayColors[i%3]]]){
  click(id,()=>{remember();pixels=pixels.map((_,i)=>color(i));pauseMotion()});
}
click("undo",()=>{if(historyPixels.length)pixels=historyPixels.pop();pauseMotion()});
let selected="",baseline="",original="";
function draft(){
  return {...design(),brightness:+val("schemeBrightness")};
}
function fingerprint(){return JSON.stringify([val("designName"),draft()])}
function schemeUsage(p){
  const refs=[];
  if(selected===p.defaultScheme)refs.push("Default routine");
  for(const ev of p.events)if(ev.scheme===selected)refs.push(ev.name);
  $("#removeScheme").disabled=!selected||refs.length>0;
  $("#copyScheme").disabled=!selected;
  txt("schemeUsage",!selected?"New scheme · Choose an effect and enter a name to save.":refs.length?"Used by "+refs.join(", ")+". Reassign before deleting.":"Editing "+selected+" · No scheduled uses");
}
function openScheme(name,force=false){
  if(!current||busy)return;
  if(!force&&baseline&&baseline!==fingerprint()&&!confirm("Discard unsaved scheme changes?")){
    set("saved",selected);return;
  }
  const d=current.plan.library[name];
  if(name&&!d)return message("Scheme no longer available.");
  selected=name;original=JSON.stringify(d);
  set("saved",name);set("designName",name);$("#designName").readOnly=!!name;
  set("effect",d?.effect||"white");set("schemeBrightness",d?.brightness||100);
  set("schemeTemp",d?.kelvin||4200);set("solidColor",d?.color||"#ff6633");
  set("speed",d?.speed||25);set("ink","#ff2536");$("#ink").oninput();
  historyPixels=[];pixels=d?.pixels?[...d.pixels]:Array.from({length:72},(_,i)=>bands[Math.floor(i/12)%3]);
  pauseMotion();baseline=fingerprint();schemeUsage(current.plan);txt("designResult","");
  if(!name)$("#designName").focus();
}
$("#saved").onchange=()=>openScheme(val("saved"));
click("createScheme",()=>openScheme(""));
click("resetScheme",()=>openScheme("",true));
async function persistScheme(copy){
  if(!current||busy)return;
  if(!$("#schemeBrightness").reportValidity()||(val("effect")==="white"&&!$("#schemeTemp").reportValidity()))return;
  const name=(copy?prompt("Save as a new scheme",selected+" copy"):val("designName"))?.trim();
  if(copy&&name===undefined)return;
  if(!name||name.length>48)return message("Enter a name of 1–48 characters.");
  const library={...current.plan.library};
  if(copy||!selected){
    if(Object.hasOwn(library,name))return message("Name already in use. Choose another name.");
    if(Object.keys(library).length>=180)return message("Library full. Delete an unused scheme first.");
  }else{
    if(original!==JSON.stringify(library[selected]))return message("Scheme changed elsewhere. Reload or use Save as.");
    if(!confirm("Update “"+name+"” everywhere it is used?"))return;
  }
  if(await save({plan:{...current.plan,library:{...library,[name]:draft()}}}))openScheme(name,true);
}
click("keep",()=>persistScheme(false));
click("copyScheme",()=>persistScheme(true));
click("removeScheme",async()=>{
  if(!current||busy||!selected||$("#removeScheme").disabled)return;
  const library={...current.plan.library};
  if(original!==JSON.stringify(library[selected]))return message("Scheme changed elsewhere. Reload it first.");
  if(!confirm("Delete “"+selected+"” and discard any edits?"))return;
  delete library[selected];
  if(await save({plan:{...current.plan,library}}))openScheme("",true);
});
baseline=fingerprint();
async function submitDesign(route,body){
  if(busy||!current)return;
  const revision=current.revision;
  busy=true;clearTimeout(timer);sequence++;button.disabled=true;
  txt("designResult","Working…");message("Sending request…");
  try{
    const req=await fetch("/api/"+route,{method:"POST",headers:{"Content-Type":"application/json","X-SkyLight":"apply"},body:JSON.stringify({...body,revision}),signal:AbortSignal.timeout(165000)});
    if(!req.ok){message("Request declined. Check the current schedule, test status and effect confirmation.");txt("designResult","Not applied. Check mode, schedule and test status.");return}
    const result=await req.json();
    if(route==="apply")txt("designResult",Object.entries(result).map(([name,r])=>name+" · "+r).join(" / "));
    else{render(result);message("Updated · See the latest result above.");txt("designResult","Updated. Check the status above.")}
  }catch{message("Outcome unknown. Check both strands.");txt("designResult","Outcome unknown. Check both strands before retrying.")}
  finally{busy=false;update()}
}
click("sendDesign",()=>{
  const value=design();
  if(current.mode==="live"&&!confirm("Send "+effectLabel(value.effect)+" to both strands now? Custom effects are experimental. The lights should already be on. Check output visually. Use White temperature to exit."))return;
  submitDesign("apply",{target:"all",action:"pattern",value});
});
click("trial",()=>{
  if(current.mode==="live"&&current.group!=="All on")return message("Both lights must report On before the timed test.");
  if(current.mode==="live"&&!confirm("Start a live test on both strands? Start with both on. After 45 seconds the pattern runs for 90 seconds. Recovery requests power on, 6500 K, then your default white and brightness. Network or power failure can interrupt recovery."))return;
  submitDesign("trial",{value:design()});
});
click("stopTrial",()=>submitDesign("trial",{value:"cancel"}));
click("approve",()=>{
  const effect=current.pending;
  if(effect&&confirm("Did both strands visibly render "+effectLabel(effect)+" correctly? This allows the effect in live schedules. RGB white remains RGB."))submitDesign("confirm",{effect});
});
pauseMotion();
// Each path group represents one provisional strand. Gaps skip unlit roof surfaces.
const roofRuns=[
  [[24,244,59,244,4],[30,240,155,110,19],[155,110,290,240,20],[253,244,300,244,5],
   [77,163,100,163,3],[216,158,282,158,7],[284,153,405,153,13],[410,145,421,145,1]],
  [[288,148,410,20,20],[410,20,470,80,10],[415,139,481,74,10],[481,74,548,140,10],
   [424,145,445,145,2],[519,142,713,142,20]]
];
const roofDots=roofRuns.map(runs=>{
  const dots=[];
  for(const [x,y,X,Y,n] of runs)for(let i=0;i<n;i++){
    const t=(i+.5)/n;
    const circle=r=>{
      const el=document.createElementNS("http://www.w3.org/2000/svg","circle");
      el.setAttribute("cx",x+t*(X-x));el.setAttribute("cy",y+t*(Y-y));el.setAttribute("r",r);
      $("#bulbs").append(el);return el;
    };
    dots.push([circle(6),circle(2.8)]);
  }
  return dots;
});
function temperature(k){
  const t=Math.max(0,Math.min(1,(k-2700)/3800));
  return "rgb(255,"+Math.round(177+77*t)+","+Math.round(106+149*t)+")";
}
let roofTimer,roofKey="";
function renderHouse(data){
  const entries=Object.entries(data.devices);
  const signature=JSON.stringify([data.mode,data.roofPatterns,entries.map(([id,r])=>[id,r.state,r.power,r.brightness,r.color])]);
  if(signature===roofKey)return;
  roofKey=signature;clearInterval(roofTimer);
  const states=entries.map(([id,r])=>{
    const valid=["verified","simulated","scene requested"].includes(r.state);
    const pattern=data.roofPatterns?.[id];
    const known=valid&&typeof r.power==="boolean";
    const rgb=r.color?.match(/^RGB (\d+) \/ (\d+) \/ (\d+)$/);
    const color=rgb?"rgb("+rgb.slice(1).join(",")+")":/^\d+ K$/.test(r.color)?temperature(parseInt(r.color)):null;
    const off=known&&!r.power;
    const unknown=!known||(!off&&!pattern&&!color);
    const label=unknown?"Unknown":off?"Off":(pattern?(data.mode==="live"?"Last requested ":"")+effectLabel(pattern.effect):r.color)+" · "+r.brightness+"%";
    return {off,unknown,pattern,colors:pattern?designColors(pattern):[color],brightness:r.brightness/100,label:id+" "+label};
  });
  txt("roofState",states.map(s=>s.label).join("  /  ")+" · Approximate placement");
  function frame(){
    states.forEach(({off,unknown,pattern,colors,brightness},j)=>{
      const fx=pattern?.effect;
      const step=Math.floor(performance.now()/(fx==="christmas"?220:500-4.5*(pattern?.speed||25)));
      const pool=[...new Set(colors)];
      roofDots[j].forEach(([halo,dot],i)=>{
        let a=brightness,c=colors[i%colors.length];
        if(["forward","reverse","christmas"].includes(fx))c=colors[(i+(fx==="reverse"?step:-step)%colors.length+colors.length)%colors.length];
        if(fx==="cycle")c=pool[Math.floor(step/6)%pool.length];
        if(fx==="breathe")a*=.61+.39*Math.cos(step*.22);
        if(fx==="twinkle")a*=.18+.82*Math.pow((Math.sin(step*.32+i*4.32)+1)/2,3);
        if(off||unknown){a=0;c=off?"#354f63":"#b4bbc6"}
        halo.setAttribute("fill",c);halo.setAttribute("opacity",a*.25);
        dot.setAttribute("fill",c);dot.setAttribute("opacity",off||unknown?1:.16+.84*a);
      });
    });
  }
  frame();
  if(states.some(s=>s.pattern&&!s.off&&!s.unknown&&s.pattern.effect!=="static")&&!matchMedia("(prefers-reduced-motion: reduce)").matches)roofTimer=setInterval(frame,80);
}
