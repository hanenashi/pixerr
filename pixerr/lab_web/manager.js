"use strict";
(() => {
  let records=[], detail=null, selected=new Set(), jobs=new Set(), pending=false;
  const el=id=>$("manager-"+id);
  const key=r=>r.kind+"/"+r.id;
  const visible=()=>records.filter(r=>r.name.toLowerCase().includes(el("search").value.toLowerCase()));
  function selection(label,checked,disabled,change){
    const wrapper=item("label",undefined,"checkbox"), input=document.createElement("input");
    input.type="checkbox";input.checked=checked;input.disabled=disabled;
    input.onchange=()=>change(input.checked);
    wrapper.append(input,document.createTextNode(label));return wrapper;
  }
  function render(){
    el("records").replaceChildren();
    for(const r of visible()){
      const row=item("article",undefined,"manager-record");
      row.append(selection(r.name,selected.has(key(r)),r.active,checked=>{
        if(checked)selected.add(key(r));else selected.delete(key(r));buttons();
      }));
      row.append(item("small",`${r.kind==="batch"?"Batch":"Experiment"} · ${r.jobs} jobs · ${r.active?"Active":r.status||"revision "+r.revision}`));
      const inspect=item("button","Jobs");inspect.onclick=()=>action(async()=>{await inspectRecord(r);el("detail").scrollIntoView({block:"start"});});row.append(inspect);
      el("records").append(row);
    }
    if(!visible().length)el("records").append(item("p","No matching records.","muted"));
    buttons();
  }
  function buttons(){
    el("delete").disabled=pending||!selected.size;
    el("delete").textContent=`Delete ${selected.size||"selected"} ${selected.size===1?"record":"records"} forever`;
    el("delete-jobs").disabled=pending||!jobs.size;
    el("delete-jobs").textContent=`Delete ${jobs.size||"selected"} ${jobs.size===1?"job":"jobs"} forever`;
  }
  async function refresh(){
    records=await api("/api/manage");
    selected=new Set([...selected].filter(k=>records.some(r=>key(r)===k&&!r.active)));
    if(detail){
      if(records.some(r=>key(r)===key(detail)))await inspectRecord(detail);
      else {detail=null;el("detail").hidden=true;jobs.clear();}
    }
    render();
  }
  async function inspectRecord(r){
    detail=await api("/api/manage/"+key(r));jobs.clear();
    el("detail").hidden=false;el("detail-title").textContent=detail.name;
    el("detail-note").textContent=detail.kind==="batch"
      ?"Only stopped, dispatched results can be pruned. Pruning removes artwork, proposal and evaluation. Dispatch accounting and the frozen plan stay recorded. Delete the full batch to remove its reference and plan."
      :"Accepted versions and active jobs are protected because later refinements depend on them. Delete the whole experiment to remove its accepted history.";
    el("jobs").replaceChildren();
    for(const j of detail.jobs){
      const card=item("article",undefined,"manager-job");
      if(["completed","succeeded"].includes(j.status)){
        const img=document.createElement("img");img.alt="Candidate "+j.order;img.width=j.size*2;img.height=j.size*2;
        img.src=detail.kind==="batch"?"/api/batches/"+detail.id+"/image/candidate/1/"+j.id
          :"/api/experiments/"+detail.id+"/image/candidate/1/"+j.id;
        card.append(img);
      }
      card.append(selection("#"+j.order+" "+(j.strategy||"Artist"),false,j.protected,checked=>{
        if(checked)jobs.add(j.id);else jobs.delete(j.id);buttons();
      }),item("small",[j.status,j.decision,j.protected?"Protected":""].filter(Boolean).join(" · ")));
      el("jobs").append(card);
    }
    buttons();
  }
  async function action(fn){
    if(pending)return;pending=true;el("error").textContent="";buttons();
    try{await fn();}catch(e){el("error").textContent=e.message;}finally{pending=false;buttons();}
  }
  function close(){el("panel").hidden=true;if(!$("batch-lab").hidden)return;$("workbench").hidden=false;}
  window.pixerrManager={close};
  $("manager-toggle").onclick=()=>action(async()=>{
    if(!el("panel").hidden){close();return;}
    window.pixerrBatch.close();$("workbench").hidden=true;el("panel").hidden=false;
    await refresh();
  });
  el("search").oninput=render;
  el("refresh").onclick=()=>action(refresh);
  el("select-all").onclick=()=>{for(const r of visible())if(!r.active)selected.add(key(r));render();};
  el("clear").onclick=()=>{selected.clear();render();};
  el("select-jobs").onclick=()=>{for(const j of detail.jobs)if(!j.protected)jobs.add(j.id);el("jobs").querySelectorAll("input:not(:disabled)").forEach(i=>i.checked=true);buttons();};
  el("clear-jobs").onclick=()=>{jobs.clear();el("jobs").querySelectorAll("input").forEach(i=>i.checked=false);buttons();};
  el("delete").onclick=()=>action(async()=>{
    const chosen=records.filter(r=>selected.has(key(r)));
    if(!chosen.length||!confirm("Permanently delete these saved records, including their private references and artwork? This cannot be undone.\n\n"+chosen.map(r=>r.kind+": "+r.name).join("\n")))return;
    await api("/api/manage",{confirmation:"DELETE",records:chosen.map(({kind,id})=>({kind,id}))});
    selected.clear();if(experiment&&chosen.some(r=>r.kind==="experiment"&&r.id===experiment.id))resetSetup();
    await refreshList();await refresh();
  });
  el("delete-jobs").onclick=()=>action(async()=>{
    if(!detail||!jobs.size||!confirm("Permanently delete "+detail.name+" jobs "+detail.jobs.filter(j=>jobs.has(j.id)).map(j=>"#"+j.order).join(", ")+"? This cannot be undone."))return;
    await api("/api/manage/"+key(detail),{confirmation:"DELETE",ids:[...jobs]});
    if(experiment?.id===detail.id&&detail.kind==="experiment")applyExperiment(await api("/api/experiments/"+detail.id));
    await refresh();
  });
  el("open").onclick=()=>action(async()=>{
    if(!detail)return;close();
    if(detail.kind==="batch")await window.pixerrBatch.open(detail.id);
    else {applyExperiment(await api("/api/experiments/"+detail.id),true);await refreshList();}
  });
})();
