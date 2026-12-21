"use strict";
(() => {
  let savedPalette, galleryScroll=0;
  let record, palettes = [], selected = null, pinned = null, busy = false, sourceLoaded = null;
  let ratingDirty = false, shown = false, polling = false;
  const labels = ["recognizability","shapes","palette","appeal"];
  const base = () => "/api/batches/" + record.id;
  const val = id => $("batch-"+id).value;
  const el = id => $("batch-"+id);
  const checked = id => [...el(id).querySelectorAll("input:checked")].map(x=>x.value);
  const pairs = ["gpt-6.1-terra/low","gpt-6.1-terra/medium","gpt-6.2-sol/low","gpt-6.2-sol/medium"];
  function checkbox(parent, value, label, checked) {
    const l = item("label",undefined,"checkbox"), i = document.createElement("input");
    i.type="checkbox"; i.value=value; i.checked=checked; l.append(i,document.createTextNode(label)); parent.append(l);
  }
  function choices(id, values, defaults) {
    el(id).replaceChildren(); for(const v of values) checkbox(el(id),v,v,defaults.includes(v));
  }
  function paletteRGBA(hex) { return [1,3,5].map(i=>parseInt(hex.slice(i,i+2),16)).concat(255); }
  const asHex = rgb => "#"+rgb.slice(0,3).map(x=>x.toString(16).padStart(2,"0")).join("");
  function modelAvailability() {
    const live=val("mode")==="live";
    if(shown&&!record)$("mode-badge").textContent=live?"Live plan":"Mock mode";
    for(const input of el("models").querySelectorAll("input")){
      const [model,effort]=input.value.split("/");
      input.disabled=live&&!capabilities.choices.some(x=>x.model===model&&x.effort===effort);
      if(input.disabled)input.checked=false;
    }
  }
  function changeCount() {
    modelAvailability();
    const count = checked("sizes").length*checked("strategies").length*checked("models").length*palettes.length*
      val("prompts").split("\n").filter(x=>x.trim()).length*Number(val("repeats"));
    el("count").textContent = `${count} planned attempts · server ceiling ${capabilities.batch_cap} · sequential · estimate at 45s/job: ${Math.ceil(count*45/60)} min (illustrative only)`;
    const q=val("question"), insufficient=q==="directions"&&val("prompts").split("\n").filter(x=>x.trim()).length<2||q==="models"&&checked("models").length<2||q==="palettes"&&palettes.length<2;
    el("freeze").disabled = !count || count>capabilities.batch_cap || busy || sourceLoaded!==val("source") || insufficient || palettes.some(p=>p.palette.length<5);
  }
  function drawPalettes() {
    el("palettes").replaceChildren();
    palettes.forEach((p,index)=>{
      const box=item("div",undefined,"batch-palette"), name=document.createElement("input");
      name.value=p.name; name.maxLength=64; name.setAttribute("aria-label","Palette name");
      name.oninput=()=>p.name=name.value;
      const remove=item("button","Remove palette"); remove.onclick=()=>{palettes.splice(index,1);drawPalettes();};
      box.append(name,item("small",p.provenance),remove);
      const swatches=item("div",undefined,"batch-swatches");
      p.palette.slice(1).forEach((rgb,i)=>{
        const swatch=item("div",undefined,"batch-swatch"), color=document.createElement("input"), lock=document.createElement("input");
        color.type="color"; color.value=asHex(rgb); color.setAttribute("aria-label",`Colour ${i+1}`);
        lock.type="checkbox"; lock.checked=p.locks[i]; lock.setAttribute("aria-label",`Lock colour ${i+1}`);
        color.oninput=()=>{if(!p.provenance.endsWith(" · edited"))p.provenance+=" · edited";p.palette[i+1]=paletteRGBA(color.value);p.locks[i]=true;lock.checked=true;};
        lock.onchange=()=>p.locks[i]=lock.checked;
        swatch.append(color,lock);swatches.append(swatch);
      });
      const add=item("button","Add colour"), drop=item("button","Remove unlocked colour");
      add.disabled=p.palette.length>=17;drop.disabled=p.palette.length<=5||p.locks.every(Boolean);
      add.onclick=()=>{let n=0;while(p.palette.some(c=>asHex(c)===asHex([n,n,n])))n++;if(!p.provenance.endsWith(" · edited"))p.provenance+=" · edited";p.palette.push([n,n,n,255]);p.locks.push(false);drawPalettes();};
      drop.onclick=()=>{const i=p.locks.lastIndexOf(false);if(i>=0){if(!p.provenance.endsWith(" · edited"))p.provenance+=" · edited";p.locks.splice(i,1);p.palette.splice(i+1,1);drawPalettes();}};
      box.append(swatches,add,drop); el("palettes").append(box);
    }); changeCount();
  }
  function addRetro() {
    if(!palettes.some(p=>p.provenance==="M2 fixed retro palette")) palettes.push({name:"M2 retro",provenance:"M2 fixed retro palette",palette:[[0,0,0,0],...m2Palette.map(paletteRGBA)],locks:m2Palette.map(()=>false)});
    drawPalettes();
  }
  async function source() {
    if(!val("source")) throw Error("Choose a saved reference");
    const id=val("source"), result=await api("/api/batches/suggest",{source_experiment:id});
    sourceLoaded=id;
    savedPalette={name:"Saved experiment palette",palette:result.saved_palette,locks:result.saved_locks,provenance:"Saved experiment palette"};
    palettes=[{name:"Source-derived",provenance:"Source-derived 12 opaque colours",palette:result.suggested.palette,locks:result.suggested.locks || Array(result.suggested.actual).fill(false)}];
    el("source-note").textContent=result.name+" · "+result.framing+" framing · "+result.suggested.actual+" source colours"+(result.suggested.actual<4?" · add a valid custom palette or choose another source":"");
    drawPalettes();
  }
  async function starter(two) {
    await source(); if(palettes[0].palette.length!==13)throw Error("Starter needs 12 distinct source colours; choose another reference or prepare a custom plan."); if(two)addRetro();
    choices("sizes",["16","32","64"],["32"]);
    choices("strategies",["freehand","guided","hybrid"],["freehand","guided","hybrid"]);
    choices("models",pairs,["gpt-6.2-sol/medium"]);
    el("prompts").value=val("prompts").split("\n").find(x=>x.trim())||capabilities.default_direction;
    el("repeats").value=4; el("timeout").value=180;el("deadline").value=two?4320:2160;changeCount();
  }
  async function list() {
    const rows=await api("/api/batches"); el("list").replaceChildren(new Option("Choose batch",""));
    for(const b of rows)el("list").append(new Option(b.name+" · "+b.status,b.id));
    if(record && rows.some(r=>r.id===record.id))el("list").value=record.id;
    else if(record)newPlan();
    const experiments=await api("/api/experiments");
    const old=val("source");el("source").replaceChildren(new Option("Select saved reference",""));
    for(const e of experiments)el("source").append(new Option(e.name,e.id));
    el("source").value=old;
  }
  function toggle(open) {
    shown=open;el("consent").checked=false;if(record)el("launch").disabled=record.plan.mode==="live"||!record.approval_nonce;el("lab").hidden=!open;$("workbench").hidden=open;
    $("experiment-list").hidden=open;
    $("batch-toggle").textContent="Lab";
    if(!open)$("mode-badge").textContent=$("artist-mode").value==="live"?"Live mode":"Mock mode";
    else $("mode-badge").textContent=(record?.plan.mode||val("mode"))==="live"?"Live plan":"Mock mode";
    localStorage.setItem("pixerr-batch-open",open?"1":"0");
  }
  async function question(){
    const q=val("question");
    if(q==="custom"){el("matrix").open=true;return;}
    if(q==="starter"){await starter(true);return;}
    await source();
    const prompt=val("prompts").split("\n").filter(x=>x.trim())[0]||capabilities.default_direction;
    const available=capabilities.choices.map(x=>x.model+"/"+x.effort);
    const fixed=available.includes("gpt-6.2-sol/medium")?"gpt-6.2-sol/medium":available[0]||pairs[0];
    choices("sizes",["16","32","64"],q==="resolutions"?["16","32","64"]:["32"]);
    choices("strategies",["freehand","guided","hybrid"],q==="strategies"?["freehand","guided","hybrid"]:["freehand"]);
    choices("models",pairs,q==="models"?available:[fixed]);
    if(q!=="directions")el("prompts").value=prompt;
    if(q==="palettes")addRetro();
    el("repeats").value=4;el("timeout").value=180;el("deadline").value=4320;
    el("question-note").textContent=q==="directions"?"Enter at least two distinct directions in the matrix.":q==="models"&&available.length<2?"Select two available model/effort pairs; the catalog has insufficient alternatives.":"Only the chosen axis varies by default. Review and edit the matrix before freezing.";
    el("matrix").open=q==="directions"||q==="models"||q==="palettes";changeCount();
  }
  function newPlan() {
    record=null;selected=null;pinned=null;ratingDirty=false;el("builder").hidden=false;el("plan").hidden=true;el("results").hidden=true;el("list").value="";
    el("source").value="";sourceLoaded=null;palettes=[];drawPalettes();
  }
  function describe(run,c) {return `${c.size}×${c.size} · ${c.name} · ${run.strategy} · ${run.model}/${run.effort} · direction ${run.prompt+1} · repeat ${run.repeat}`;}
  function image(kind,id,size,grid=false) {
    const box=item("div",undefined,"batch-art checker"), stage=item("div",undefined,"batch-pixel");
    const img=document.createElement("img");img.alt=kind;img.src=base()+`/image/${kind}/1/${id}`;
    const zoom=grid?Number(val("zoom")):Math.min(2,Number(val("zoom"))), width=kind==="source"?Math.min(256,size*zoom):size*zoom;
    img.width=width;img.height=width;
    if(grid&&el("grid").checked&&zoom>1&&kind!=="source"){stage.classList.add("grid");stage.style.setProperty("--step",zoom+"px");}
    stage.append(img);box.append(stage);box.dataset.backdrop=val("backdrop");return box;
  }
  function filtered(run,c) {
    return [...el("filters").querySelectorAll("select")].every(s=>!s.value||s.value===String(s.dataset.key==="palette"?c.name:s.dataset.key==="size"?c.size:s.dataset.key==="pair"?run.model+"/"+run.effort:run[s.dataset.key]));
  }
  function options() {
    const p=record.plan, defs={strategy:p.strategies,palette:p.palettes.map(x=>x.name),size:p.sizes,pair:p.models.map(x=>x.model+"/"+x.effort),prompt:p.prompts.map((_,i)=>i),repeat:Array.from({length:p.repeats},(_,i)=>i+1)};
    el("filters").replaceChildren();
    for(const [key,values] of Object.entries(defs)){
      const l=item("label",key),s=document.createElement("select");s.dataset.key=key;s.append(new Option("All",""));
      values.forEach(v=>s.append(new Option(key==="prompt"?String(v+1):v,v)));s.onchange=gallery;l.append(s);el("filters").append(l);
    }
  }
  function gallery() {
    if(!record)return;
    const blind=el("blind").checked,p=record.plan;
    el("filters").hidden=blind;el("filter-panel").hidden=blind;el("stats").hidden=blind;el("plan").hidden=blind;
    el("gallery").replaceChildren();
    const ids=blind?record.blind_order:p.runs.map(r=>r.id);
    for(const [i,id] of ids.entries()){
      const k=p.runs.findIndex(r=>r.id===id),r=p.runs[k],a=record.attempts[k],c=p.conditions[r.condition];
      if(!blind&&!filtered(r,c))continue;
      const card=item("button",undefined,"batch-card");card.setAttribute("aria-pressed",String(selected===id));
      if(a.status==="succeeded")card.append(image("candidate",id,c.size));
      card.append(item("strong",blind?`Candidate ${i+1}`:`#${r.order} · ${r.strategy}`),item("small",blind?a.status:`${c.name} · ${a.status}`+(a.favourite?" ★":"")));
      card.onclick=()=>{galleryScroll=window.scrollY;selected=id;ratingDirty=false;gallery();el("review").scrollIntoView({block:"start"});};el("gallery").append(card);
    }
    review();
  }
  function review() {
    const index=record?.plan.runs.findIndex(r=>r.id===selected)??-1;
    el("review").hidden=index<0;if(index<0)return;
    const p=record.plan,r=p.runs[index],a=record.attempts[index],c=p.conditions[r.condition],blind=el("blind").checked;
    el("review-title").textContent=blind?`Candidate ${record.blind_order.indexOf(r.id)+1}`:`#${r.order} · ${describe(r,c)}`;
    el("review-info").textContent=blind?a.status:[a.status,a.error,a.notes,(a.elapsed_seconds??a.metadata?.elapsed_seconds)!=null?`${a.elapsed_seconds??a.metadata.elapsed_seconds}s`:"",a.metadata?.usage?JSON.stringify(a.metadata.usage):"Usage unknown"].filter(Boolean).join(" · ");
    el("compare").replaceChildren();
    function panel(kind,id,label,size=c.size){const box=item("article");box.append(item("h3",label),image(kind,id,size,true));if(kind!=="source"){const link=item("a","Native PNG");link.href=base()+`/image/${kind}/1/${id}`;link.download=kind+".png";box.append(link);}el("compare").append(box);}
    panel("source","0","Reference");if(!blind)panel("baseline",c.id,"Baseline");
    if(a.status==="succeeded")panel("candidate",a.id,"Candidate");
    const pin=el("pin");
    pin.hidden=blind||a.status!=="succeeded";pin.textContent=pinned===a.id?"Unpin candidate":"Pin for comparison";
    if(!blind&&pinned&&pinned!==a.id){
      const other=p.runs.find(x=>x.id===pinned), oc=p.conditions[other.condition];
      if(oc.id!==c.id)panel("baseline",oc.id,"Pinned baseline",oc.size);
      panel("candidate",pinned,"Pinned #"+other.order,oc.size);
    }
    el("rating").hidden=a.status!=="succeeded";
    if(a.status==="succeeded"&&!ratingDirty){for(const k of labels)el("rating-"+k).value=a.ratings?.[k]??"";el("comments").value=a.comments||"";el("favourite").checked=!!a.favourite;}
    el("fork").hidden=blind;el("review-digest").textContent=blind?"":a.review_digest||"";
  }
  function stats() {
    const table=item("table"),head=item("tr");for(const h of ["Condition","Samples / success / invalid / failed","Time median [min–max]","Usage","Ratings median (unrated)"])head.append(item("th",h));table.append(head);
    const span=s=>s?.known?`${s.median} [${s.min}–${s.max}]`:"unknown";
    for(const g of record.groups){
      const tr=item("tr"),c=record.plan.conditions[g.condition];
      const ratings=labels.map(k=>k+": "+(g.ratings[k].median??"—")+" ("+g.ratings[k].unknown+")").join(" · ");
      for(const t of [describe({...g,repeat:"all"},c),`${g.samples} / ${g.success} / ${g.invalid} / ${g.failed}`,span(g.elapsed),Object.entries(g.usage).map(([k,v])=>k+": "+span(v)+` (${v.unknown} unknown)`).join(" · ")||"Unknown",ratings])tr.append(item("td",t));table.append(tr);
    }el("stats-table").replaceChildren(table);
  }
  function render(next) {
    const changed=record?.id!==next.id;record=next;localStorage.setItem("pixerr-batch-id",record.id);
    if(selected&&!next.attempts.some(a=>a.id===selected&&a.status!=="pruned"))selected=null;
    if(pinned&&!next.attempts.some(a=>a.id===pinned&&a.status==="succeeded"))pinned=null;
    if(changed){selected=null;pinned=null;ratingDirty=false;el("consent").checked=false;el("blind").checked=false;options();}
    el("builder").hidden=true;el("plan").hidden=el("blind").checked;el("results").hidden=false;el("list").value=record.id;
    const p=record.plan,c=record.counts;
    $("mode-badge").textContent=p.mode==="live"?"Live plan":"Mock mode";el("result-mode").textContent=p.mode==="mock"?"Mock simulation":"Live artist";el("plan-name").textContent=p.name;el("status").textContent=record.status;
    el("progress").textContent=`${c.started}/${c.total} dispatched · ${c.succeeded||0} succeeded · ${c.failed||0} failed · ${c.pruned||0} pruned · ${c.unstarted} unstarted · ${c.unknown} ambiguous · ${c.live_attempts} live`+(record.error?" · "+record.error:"")+(p.resumed_from?` · Parent consumed ${p.resumed_from.consumed}, uncertain ${p.resumed_from.unknown}`:"");
    el("limits").textContent=`${p.mode.toUpperCase()} · up to ${p.attempt_cap} attempts · ${p.timeout}s/job · ${p.deadline}s total · no retries · illustrative estimate at 45s/job: ${Math.ceil(p.attempt_cap*45/60)} min. Live sends the framed reference and exact art directions; Guided/Hybrid also send the frozen baseline grid and enlarged preview. Tokens may be unreported.`;
    const current=record.attempts.findIndex(a=>a.status==="running");
    if(current>=0)el("progress").textContent+=" · Current "+describe(p.runs[current],p.conditions[p.runs[current].condition])+" · "+Math.max(0,Math.round(Date.now()/1000-record.attempts[current].started))+"s";
    el("plan-source").textContent=`Frozen reference ${p.reference_sha256} · ${p.framing} · ${p.instructions}`;
    el("plan-palettes").replaceChildren(image("source","0",32));
    for(const c of p.conditions){const row=item("div",undefined,"batch-palette");row.append(item("strong",c.name+" · "+c.size+"px · "+c.provenance),item("small",c.palette.slice(1).map(asHex).join(" ")),image("baseline",c.id,c.size));el("plan-palettes").append(row);}
    el("order").replaceChildren(...p.prompts.map((v,i)=>item("p",`Direction ${i+1}: ${v}`)),...p.runs.map(r=>item("p",`#${r.order} ${describe(r,p.conditions[r.condition])}`)));
    el("digest").textContent=record.plan_digest;
    el("approval").hidden=record.status!=="planned";el("consent").parentElement.hidden=p.mode!=="live";
    el("launch").disabled=!record.approval_nonce||(p.mode==="live"&&!el("consent").checked);
    el("renew").hidden=!!record.approval_nonce;el("cancel").hidden=!record.active;
    el("resume").hidden=record.active||record.status==="planned"||!c.unstarted||record.remaining_plan_deleted;
    exportLink();gallery();stats();
  }
  function exportLink(){if(record)el("export").href=base()+"/export"+(el("export-source").checked?"?include_source=1":"");}
  async function action(fn){if(busy)return;busy=true;el("error").textContent="";try{await fn();}catch(e){el("error").textContent=e.message;}finally{busy=false;changeCount();}}
  function on(id,fn){el(id).onclick=()=>action(fn);}
  on("saved-palette",()=>{if(!savedPalette||sourceLoaded!==val("source"))throw Error("Load the selected source first");palettes.push(structuredClone(savedPalette));drawPalettes();});
  on("question-apply",question);
  on("back",()=>{selected=null;ratingDirty=false;gallery();window.scrollTo(0,galleryScroll);});
  on("new",newPlan);on("suggest",source);on("starter",()=>{el("question").value="starter";return starter(true);});on("single",()=>{el("question").value="strategies";return starter(false);});on("retro",addRetro);
  el("source").onchange=()=>{sourceLoaded=null;palettes=[];drawPalettes();};
  el("builder").oninput=changeCount;
  on("freeze",async()=>{
    const data={name:val("name"),source_experiment:val("source"),question:el("question").selectedOptions[0].textContent,mode:val("mode"),sizes:checked("sizes").map(Number),strategies:checked("strategies"),palettes,models:checked("models").map(s=>{const [model,effort]=s.split("/");return {model,effort};}),prompts:val("prompts").split("\n").map(s=>s.trim()).filter(Boolean),repeats:Number(val("repeats")),timeout:Number(val("timeout")),deadline:Number(val("deadline"))};
    render(await api("/api/batches",data));await list();
  });
  el("list").onchange=()=>action(async()=>{if(val("list"))render(await api("/api/batches/"+val("list")));else newPlan();});
  el("consent").onchange=()=>{el("launch").disabled=!record.approval_nonce||(record.plan.mode==="live"&&!el("consent").checked);};
  on("launch",async()=>render(await api(base()+"/launch",{digest:record.plan_digest,nonce:record.approval_nonce,consent:el("consent").checked})));
  on("cancel",async()=>render(await api(base()+"/cancel",{})));
  on("renew",async()=>{el("consent").checked=false;render(await api(base()+"/approval",{}));});
  on("resume",async()=>{render(await api(base()+"/resume",{}));await list();});
  for(const id of ["blind","grid","zoom","backdrop"])el(id).onchange=gallery;
  el("export-source").onchange=exportLink;
  for(const k of labels){const l=item("label",({recognizability:"Recognizability",shapes:"Expressive/readable shapes",palette:"Palette/cluster quality",appeal:"Overall appeal"})[k]),s=document.createElement("select");s.id="batch-rating-"+k;s.append(new Option("Unrated / skipped",""));for(let i=1;i<=5;i++)s.append(new Option(i,i));l.append(s);el("rating-fields").append(l);}
  el("rating").oninput=()=>ratingDirty=true;
  on("save-rating",async()=>{const ratings=Object.fromEntries(labels.map(k=>[k,val("rating-"+k)?Number(val("rating-"+k)):null]));const next=await api(base()+"/attempts/"+selected+"/rate",{ratings,comments:val("comments"),favourite:el("favourite").checked});ratingDirty=false;render(next);});
  on("pin",()=>{pinned=pinned===selected?null:selected;review();});
  on("fork",async()=>{const a=record.attempts.find(a=>a.id===selected);const request_id=Array.from(crypto.getRandomValues(new Uint8Array(16)),n=>n.toString(16).padStart(2,"0")).join("");const state=await api(base()+"/attempts/"+a.id+"/fork",{digest:a.review_digest,request_id});applyExperiment(state,true);await refreshList();toggle(false);refinePath();});
  $("batch-toggle").onclick=()=>action(async()=>{window.pixerrManager?.close();toggle(!shown);if(shown){await list();if(record)render(await api(base()));}});
  window.pixerrBatch={close:()=>toggle(false),open:async id=>{toggle(true);await list();render(await api("/api/batches/"+id));},restore:async()=>{
    choices("sizes",["16","32","64"],["32"]);choices("strategies",["freehand","guided","hybrid"],["freehand","guided","hybrid"]);choices("models",pairs,["gpt-6.2-sol/medium"]);
    el("prompts").value=capabilities.default_direction;el("mode").querySelector('[value="live"]').disabled=!capabilities.live_enabled;
    if(localStorage.getItem("pixerr-batch-open")==="1"){toggle(true);await list();const id=localStorage.getItem("pixerr-batch-id");if(id&&[...el("list").options].some(o=>o.value===id))render(await api("/api/batches/"+id));}changeCount();
  }};
  setInterval(async()=>{if(shown&&record?.active&&!busy&&!polling){const id=record.id;polling=true;try{const next=await api(base());if(!busy&&record?.id===id&&record.active)render(next);}catch(e){el("error").textContent=e.message;}finally{polling=false;}}},1200);
})();
