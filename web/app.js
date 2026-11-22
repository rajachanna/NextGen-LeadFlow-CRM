/* NextGen LeadFlow CRM — browser-only portfolio sandbox. Never sends email. */
(()=>{
"use strict";
const $=id=>document.getElementById(id);
const key="nextgen-leadflow-crm-demo-v1";
const STAGES=["new","qualified","contacted","proposal","won","lost"];
const SERVICES=["AI automation","CRM integration","Website development","Custom software","Other"];
const LABELS={new:"New",qualified:"Qualified",contacted:"Contacted",proposal:"Proposal",won:"Won",lost:"Lost"};
const esc=s=>String(s??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const initials=s=>String(s||"").trim().split(/\s+/).slice(0,2).map(x=>x[0]?.toUpperCase()||"").join("");
const uuid=()=>globalThis.crypto?.randomUUID?.()||("demo"+Date.now().toString(16)+Math.random().toString(16).slice(2));
const fmtMoney=n=>"$"+Number(n||0).toLocaleString("en-US",{maximumFractionDigits:0});
function calculate(lead){
  let score=20;let reasons=["Base inquiry: +20"];const budget=Number(lead.budget||0);
  if(budget>=5000){score+=30;reasons.push("Budget ≥ $5,000: +30");}
  else if(budget>=1000){score+=20;reasons.push("Budget ≥ $1,000: +20");}
  else if(budget>=300){score+=10;reasons.push("Budget ≥ $300: +10");}
  if(lead.timeline==="Immediately"){score+=25;reasons.push("Immediate timeline: +25");}
  else if(lead.timeline==="Within 30 days"){score+=20;reasons.push("Within 30 days: +20");}
  else if(lead.timeline==="1–3 months"){score+=10;reasons.push("One to three months: +10");}
  if(lead.service!=="Other"){score+=15;reasons.push("Service type selected: +15");}
  if(String(lead.email).includes("@")){score+=10;reasons.push("Email supplied: +10");}
  score=Math.min(score,100);
  return {score,segment:score>=75?"High intent":score>=50?"Warm":"Nurture",reasons,mode:"rules-v1"};
}
function initialData(){
 const rows=[
 ["Olivia Carter","olivia@northstar.example.test","Northstar Studio","AI automation",6500,"Immediately","Website form","qualified"],
 ["Jackson Lee","jackson@brightfield.example.test","Brightfield Realty","CRM integration",5200,"Within 30 days","Website form","proposal"],
 ["Isabella Chen","isabella@aperture.example.test","Aperture Co.","Custom software",12000,"Immediately","Referral","contacted"],
 ["Noah Williams","noah@atlas.example.test","Atlas Commerce","Website development",1800,"Within 30 days","Website form","new"],
 ["Sophia Brown","sophia@meridian.example.test","Meridian Group","CRM integration",2800,"1–3 months","Sample import","qualified"],
 ["Mason Miller","mason@lakeside.example.test","Lakeside Partners","Other",250,"Exploring","Sample import","new"],
 ["Ava Johnson","ava@redwood.example.test","Redwood Creative","AI automation",9500,"Within 30 days","Referral","proposal"],
 ["Ethan Brooks","ethan@littleleaf.example.test","Little Leaf","Website development",850,"Exploring","Sample import","contacted"],
 ["Mia Davis","mia@vertex.example.test","Vertex Logistics","Custom software",7900,"Immediately","Website form","won"],
 ["Lucas Anderson","lucas@beacon.example.test","Beacon Operations","AI automation",4600,"1–3 months","Sample import","new"],
 ["Amelia Wilson","amelia@glow.example.test","Glow Collective","CRM integration",1600,"Immediately","Referral","qualified"],
 ["Liam Taylor","liam@pioneer.example.test","Pioneer Labs","Other",300,"Exploring","Sample import","lost"]
 ];
 return {leads:rows.map((r,i)=>{const lead={id:"sample-"+(i+1),name:r[0],email:r[1],company:r[2],service:r[3],budget:r[4],timeline:r[5],source:r[6],stage:r[7],notes:"Fictional sample entry for product demonstration.",sample:true,created_at:new Date(Date.now()-(i+1)*86400000).toISOString()};return {...lead,...calculate(lead)}}),events:[],drafts:[]};
}
function load(){
 try{
  const v=JSON.parse(localStorage.getItem(key)||"null");
  if(v&&Array.isArray(v.leads)&&Array.isArray(v.events)&&Array.isArray(v.drafts))return v;
 }catch(_){}
 return initialData();
}
let state=load(),currentView="overview",lastFocus=null,activeDetail=null;
function persist(){try{localStorage.setItem(key,JSON.stringify(state));}catch(_){toast("Storage unavailable; changes may not persist.");}}
function toast(msg){const el=$("toast");el.textContent=msg;el.classList.add("show");clearTimeout(toast.timer);toast.timer=setTimeout(()=>el.classList.remove("show"),3300);}
function navigate(view){
 if(!["overview","pipeline","leads","automation","settings"].includes(view))view="overview";
 currentView=view;
 document.querySelectorAll(".view").forEach(el=>el.classList.toggle("active",el.id==="view-"+view));
 document.querySelectorAll(".nav").forEach(el=>el.classList.toggle("active",el.dataset.view===view));
 $("breadcrumb-label").textContent=({overview:"Overview",pipeline:"Sales pipeline",leads:"Lead inbox",automation:"Automations",settings:"Workspace setup"})[view];
 if(location.hash!=="#"+view)history.replaceState(null,"","#"+view);
 window.scrollTo(0,0);
 if(view==="automation")renderAutomation();
}
function qualityClass(score){return score>=75?"":score>=50?"warm":"nurture";}
function chip(score){return '<span class="score-chip '+qualityClass(score)+'">'+esc(score)+'/100</span>';}
function filtered(){const q=$("search").value.toLowerCase().trim(),stage=$("stage-filter").value;return state.leads.filter(l=>(stage==="all"||l.stage===stage)&&[l.name,l.company,l.email,l.service,l.notes].some(s=>String(s||"").toLowerCase().includes(q)));}
function render(){
 const leads=state.leads,count=leads.length;
 const stages=Object.fromEntries(STAGES.map(stage=>[stage,leads.filter(l=>l.stage===stage).length]));
 $("metric-leads").textContent=count;
 $("metric-hot").textContent=leads.filter(l=>l.score>=75).length;
 $("metric-proposals").textContent=stages.proposal;
 $("metric-won").textContent=stages.won;
 $("sidebar-total").textContent=count;
 const trackMax=Math.max(1,...["new","qualified","contacted","proposal","won"].map(s=>stages[s]));
 $("funnel-rows").innerHTML=["new","qualified","contacted","proposal","won"].map(s=>'<div class="funnel-row"><span>'+LABELS[s]+'</span><div class="funnel-track"><div class="funnel-fill" data-percent="'+Math.round(stages[s]/trackMax*100)+'"></div></div><strong>'+stages[s]+'</strong></div>').join("");
 document.querySelectorAll(".funnel-fill").forEach(el=>el.style.width=el.dataset.percent+"%");
 const high=leads.filter(l=>l.score>=75).length,warm=leads.filter(l=>l.score>=50&&l.score<75).length,nurture=count-high-warm;
 $("donut-count").textContent=count;$("quality-high").textContent=high;$("quality-warm").textContent=warm;$("quality-nurture").textContent=nurture;
 const h=100*high/Math.max(1,count),w=100*warm/Math.max(1,count);
 $("quality-donut").style.background="conic-gradient(#7766e4 0 "+h+"%,#4ec4af "+h+"% "+(h+w)+"%,#e6e8f0 "+(h+w)+"% 100%)";
 $("priority-list").innerHTML=[...leads].sort((a,b)=>b.score-a.score).slice(0,4).map(l=>
  '<div class="priority-row"><span class="avatar">'+esc(initials(l.name))+'</span><span class="priority-details"><strong>'+esc(l.name)+'</strong><span>'+esc(l.company||"Independent")+" · "+esc(l.service)+'</span></span>'+chip(l.score)+'<button type="button" class="row-open" data-detail="'+esc(l.id)+'" aria-label="Open '+esc(l.name)+'">›</button></div>'
 ).join("")||'<p class="empty-table">No leads yet. Add your first opportunity.</p>';
 renderPipeline();renderLeads();renderAutomation();
}
function renderPipeline(){
 const all=STAGES.map(stage=>{
  const rows=state.leads.filter(l=>l.stage===stage).sort((a,b)=>b.score-a.score);
  return '<section class="kanban-col"><div class="kanban-head"><span class="stage-marker '+stage+'"></span>'+LABELS[stage]+'<span>'+rows.length+'</span></div>'+
   (rows.length?rows.map(l=>'<button type="button" class="kanban-card" data-detail="'+esc(l.id)+'"><div class="card-company">'+esc(l.company||"Independent")+'</div><strong>'+esc(l.name)+'</strong><span class="service">'+esc(l.service)+'</span><div class="card-footer"><span class="card-budget">'+fmtMoney(l.budget)+'</span>'+chip(l.score)+'</div></button>').join(""):'<div class="card-empty">No leads in this stage</div>')+'</section>';
 });
 $("kanban-board").innerHTML=all.join("");
}
function renderLeads(){
 const list=filtered();$("table-count").textContent=list.length;
 $("lead-table").innerHTML=list.map(l=>
  '<tr><td><div class="table-person"><span class="avatar">'+esc(initials(l.name))+'</span><span><strong>'+esc(l.name)+'</strong><small>'+esc(l.company||"Independent")+' · '+esc(l.email)+'</small></span></div></td><td>'+esc(l.service)+'</td><td>'+chip(l.score)+'</td><td><span class="table-stage">'+esc(LABELS[l.stage])+'</span></td><td><button type="button" class="row-btn" data-detail="'+esc(l.id)+'">View details ↗</button></td></tr>'
 ).join("")||'<tr><td colspan="5" class="empty-table">No matching contacts. Try another search.</td></tr>';
}
function draftFor(l){
 const first=l.name.split(" ")[0],svc=l.service.toLowerCase(),company=l.company||"your business";
 let subject,body;
 if(l.stage==="won"){subject="Thank you — next steps";body="Hi "+first+",\n\nThank you for choosing to work with us on "+svc+". Let's agree on the next steps together.\n\nBest,\nThe Team";}
 else if(l.stage==="lost"){subject="Thanks for considering us";body="Hi "+first+",\n\nThanks for discussing your "+svc+" needs. If priorities change, we'd be glad to reconnect.\n\nBest,\nThe Team";}
 else if(l.stage==="proposal"){subject="Checking in on your "+svc+" proposal";body="Hi "+first+",\n\nI wanted to check whether you had any questions about the proposed "+svc+" work for "+company+".\n\nHappy to clarify the scope or timeline.\n\nBest,\nThe Team";}
 else{subject="Following up on "+svc;body="Hi "+first+",\n\nThanks for your interest in "+svc+" for "+company+". Could we arrange a brief conversation to understand your goals and priorities?\n\nBest,\nThe Team";}
 return {to:l.email,subject,body,mode:"template",sent:false};
}
function renderAutomation(preferredId){
 const sel=$("automation-lead"),saved=preferredId||sel.value;
 const sorted=[...state.leads].sort((a,b)=>b.score-a.score);
 sel.innerHTML=sorted.map(l=>'<option value="'+esc(l.id)+'">'+esc(l.name)+' · '+esc(l.company||"Independent")+'</option>').join("");
 if(sorted.some(l=>l.id===saved))sel.value=saved;
 const lead=state.leads.find(l=>l.id===sel.value);
 if(!lead){$("automation-score").textContent="Add a lead to preview a follow-up.";$("draft-to").textContent="—";$("draft-subject").textContent="—";$("draft-body").textContent="No draft available.";$("copy-draft").disabled=true;return;}
 $("copy-draft").disabled=false;
 const d=draftFor(lead);
 $("automation-score").textContent="Qualification: "+lead.score+"/100 · "+lead.segment+" · "+lead.reasons.join(" | ");
 $("draft-to").textContent=d.to;$("draft-subject").textContent=d.subject;$("draft-body").textContent=d.body;
}
function openModal(mode,id){
 lastFocus=document.activeElement;
 $("modal-overlay").hidden=false;document.body.style.overflow="hidden";
 if(mode==="new"){
  activeDetail=null;$("modal-eyebrow").textContent="NEW INQUIRY";$("modal-heading").textContent="Add a new lead";
  $("new-lead-content").hidden=false;$("lead-detail-content").hidden=true;$("new-lead-form").reset();$("form-error").textContent="";
  $("f-name").focus();return;
 }
 const l=state.leads.find(x=>x.id===id);
 if(!l){closeModal();toast("Lead not found.");return;}
 activeDetail=l.id;
 $("modal-eyebrow").textContent="OPPORTUNITY DETAILS";$("modal-heading").textContent=l.name;
 $("new-lead-content").hidden=true;$("lead-detail-content").hidden=false;
 $("lead-detail-content").innerHTML=
  '<div class="detail-top"><span class="detail-avatar">'+esc(initials(l.name))+'</span><div><strong>'+esc(l.company||"Independent")+'</strong><small>'+esc(l.email)+(l.sample?" · Fictional sample":" · Browser-added demo")+'</small></div></div>'+
  '<div class="detail-score"><span>Transparent intent score <small> (not a predictive probability)</small></span><strong>'+l.score+'/100</strong></div>'+
  '<ul class="detail-reasons">'+l.reasons.map(r=>'<li>'+esc(r)+'</li>').join("")+'</ul>'+
  '<div class="detail-grid"><div><label>SERVICE</label><span>'+esc(l.service)+'</span></div><div><label>STATED BUDGET</label><span>'+fmtMoney(l.budget)+'</span></div><div><label>TIMEFRAME</label><span>'+esc(l.timeline)+'</span></div><div><label>SOURCE</label><span>'+esc(l.source)+'</span></div></div>'+
  '<div class="detail-actions"><label>Pipeline stage<select id="detail-stage" class="detail-stage">'+STAGES.map(s=>'<option value="'+s+'"'+(s===l.stage?" selected":"")+'>'+LABELS[s]+'</option>').join("")+'</select></label><button class="btn secondary" id="detail-to-studio" type="button">Draft follow-up ↗</button><button class="btn primary" id="detail-save" type="button">Save stage</button></div>';
 $("detail-save").addEventListener("click",()=>{
  const value=$("detail-stage").value;
  if(!STAGES.includes(value))return;
  if(l.stage!==value){const prev=l.stage;l.stage=value;state.events.push({type:"stage_changed",id:l.id,from:prev,to:value,time:new Date().toISOString()});persist();render();toast("Demo stage updated to "+LABELS[value]+".");}
  closeModal();
 });
 $("detail-to-studio").addEventListener("click",()=>{closeModal();navigate("automation");renderAutomation(l.id);});
 $("detail-stage").focus();
}
function closeModal(){$("modal-overlay").hidden=true;document.body.style.overflow="";activeDetail=null;lastFocus?.focus?.();}
$("new-lead-form").addEventListener("submit",ev=>{
 ev.preventDefault();const name=$("f-name").value.trim(),email=$("f-email").value.trim(),company=$("f-company").value.trim(),
 service=$("f-service").value,timeline=$("f-timeline").value,budget=Number($("f-budget").value),notes=$("f-notes").value.trim();
 if(!name||!email||!email.includes("@")||!Number.isFinite(budget)||budget<0||budget>10000000||!Number.isInteger(budget)||!SERVICES.includes(service)||!["Immediately","Within 30 days","1–3 months","Exploring"].includes(timeline)){
  $("form-error").textContent="Please enter a valid name, email, whole-dollar budget, service and timeline.";return;
 }
 const lead={id:uuid(),name,email,company,service,timeline,budget,notes,stage:"new",source:"Browser demo",sample:false,created_at:new Date().toISOString()};
 Object.assign(lead,calculate(lead));
 state.leads.unshift(lead);state.events.push({type:"lead_created",id:lead.id,time:new Date().toISOString()});
 persist();render();closeModal();navigate("leads");toast("Demo lead added and scored "+lead.score+"/100.");
});
document.querySelectorAll(".nav[data-view],button[data-view]").forEach(btn=>btn.addEventListener("click",()=>navigate(btn.dataset.view)));
document.body.addEventListener("click",ev=>{
 const d=ev.target.closest("[data-detail]");if(d){openModal("detail",d.dataset.detail);return;}
 const n=ev.target.closest('[data-action="new"]');if(n){openModal("new");return;}
});
$("header-new").addEventListener("click",()=>openModal("new"));
$("hero-new").addEventListener("click",()=>openModal("new"));
$("modal-close").addEventListener("click",closeModal);$("form-cancel").addEventListener("click",closeModal);
$("modal-overlay").addEventListener("click",ev=>{if(ev.target===$("modal-overlay"))closeModal();});
window.addEventListener("keydown",ev=>{if(ev.key==="Escape"&&!$("modal-overlay").hidden)closeModal();});
$("search").addEventListener("input",renderLeads);$("stage-filter").addEventListener("change",renderLeads);
$("automation-lead").addEventListener("change",()=>renderAutomation());
$("copy-draft").addEventListener("click",async()=>{
 const l=state.leads.find(l=>l.id===$("automation-lead").value);if(!l)return;
 const d=draftFor(l),text="To: "+d.to+"\nSubject: "+d.subject+"\n\n"+d.body;
 try{await navigator.clipboard.writeText(text);toast("Draft copied. Nothing has been sent.");}
 catch(_){toast("Clipboard permission unavailable. You can select the draft text manually.");}
});
$("export-leads").addEventListener("click",()=>{
 const blob=new Blob([JSON.stringify({type:"NextGen LeadFlow CRM sandbox",real_customers:false,delivery_enabled:false,leads:state.leads},null,2)],{type:"application/json"});
 const url=URL.createObjectURL(blob),a=document.createElement("a");a.href=url;a.download="leadflow-demo-contacts.json";document.body.appendChild(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1200);toast("Sandbox contacts exported. No customer data was transmitted.");
});
$("reset-demo").addEventListener("click",()=>{
 if(!confirm("Reset all browser demo records to their fictional sample values?"))return;
 state=initialData();persist();$("search").value="";$("stage-filter").value="all";render();navigate("overview");toast("Fictional demo records restored.");
});
window.addEventListener("hashchange",()=>navigate(location.hash.slice(1)));
render();navigate(location.hash.slice(1)||"overview");
})();
