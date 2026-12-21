"use strict";
const $ = id => document.getElementById(id);
const alphabet = "0123456789ABCDEFG";
const m2Palette = ["#202d35","#264858","#2a6877","#429091","#6fb8a8","#a6dbc2",
  "#914336","#c46b43","#eba55d","#f7ddaa","#fff4d8","#815f48"];
let capabilities, experiment = null, selectedId = null;
let draftId = null, palette = [], locks = [], setupVersion = 0, paletteVersion = 0;
let setupLoading = false, suggesting = false, previewReady = false, previewVersion = 0;
let previewTimer, previewInFlight = false, polling = false, pending = false;
let desiredCount = 12, paletteSource="Source-derived", refineMode=false;
const profiles = {
  custom:{size:32,count:12,strategy:"freehand",framing:"match",intent:"Neutral editable setup"},
  character:{size:32,count:12,strategy:"freehand",framing:"freedom",intent:"Emphasize expressive features and silhouette",direction:"Simplify shapes, exaggerate characteristic features and use deliberate colour clusters."},
  faithful:{size:32,count:12,strategy:"guided",framing:"match",intent:"Retain pose and proportions while cleaning contours",direction:"Preserve recognizable pose, expression and proportions; simplify noisy details."},
  sprite:{size:16,count:8,strategy:"freehand",framing:"freedom",intent:"Readable compact silhouette",direction:"Prioritize a clear silhouette, distinctive features and coherent colour clusters."},
  retro:{size:32,count:12,strategy:"hybrid",framing:"match",intent:"Use a deliberate retro composition and clusters",direction:"Shape coherent stepped contours and a restrained retro colour treatment."},
  scene:{size:64,count:16,strategy:"hybrid",framing:"match",intent:"Preserve major scene masses and composition",direction:"Simplify large scene masses and retain distinctive foreground and background shapes."}
};
function resolvedSetup(){
  const count=palette.length||desiredCount;
  $("setup-resolved").textContent=`${$("size").value}×${$("size").value} · ${paletteSource} · ${count} opaque colours · ${$("setup-strategy").value} · ${$("framing").value} · ${$("model").value||"Choose model"}/${$("effort").value||"Choose effort"} · ${$("instructions").value}`;
}
function applyProfile(){
  const p=profiles[$("profile").value];
  $("profile-intent").textContent=p.intent;
  $("size").value=p.size;$("framing").value=p.framing;$("setup-strategy").value=p.strategy;
  $("instructions").value=p.direction||capabilities.default_direction;
  setCount(p.count);
  if(draftId){locks=palette.map(()=>false);regenerate();}
  resolvedSetup();
}
function refinePath(){
  window.pixerrManager?.close();
  refineMode=true; $("workbench").classList.add("refine-mode");
  window.pixerrBatch?.close();
  if(experiment){
    if(experiment.accepted_id&&selectedJob()?.status!=="completed")selectedId=experiment.accepted_id;
    $("setup-panel").open=false;renderCandidate();renderHistory();changeMode();
    $("artist-controls").scrollIntoView({block:"start"});
  }else{
    $("setup-panel").open=true;$("experiment-list").focus();
  }
}
let candidateReady = false, candidateUrl = "";

async function api(route, data) {
  const options = data === undefined ? {} : {
    method: "POST", headers: {"Content-Type": "application/json", "X-PIXERR-Request": "1"},
    body: JSON.stringify(data)
  };
  const response = await fetch(route, options);
  const result = await response.json();
  if (!response.ok) throw new Error(result.error || "Lab request failed");
  return result;
}
function error(message = "") { $("error").textContent = message; }
function busy(value) {
  pending = value;
  updateControls();
}
function path(suffix = "") { return "/api/experiments/" + experiment.id + suffix; }
function item(tag, text, className) {
  const element = document.createElement(tag);
  if (text !== undefined) element.textContent = text;
  if (className) element.className = className;
  return element;
}
function selectedJob() { return experiment?.jobs.find(job => job.id === selectedId); }
function activeJob() { return experiment?.jobs.find(job => ["queued","running"].includes(job.status)); }
function selectedPending() {
  const job = selectedJob();
  return job?.status === "completed" && !job.decision && !job.stale;
}
function formatBounds(bounds) {
  if (!bounds) return "empty";
  return `${bounds[2]-bounds[0]+1}×${bounds[3]-bounds[1]+1} at (${bounds[0]},${bounds[1]})`;
}
function metricText(metrics) {
  const colors = Object.keys(metrics.palette_usage).filter(key => key !== "0").length;
  return `${metrics.opaque} opaque · ${colors} colours · bounds ${formatBounds(metrics.bounds)}`;
}
function jobLabel(job) {
  if (job.decision) return job.decision;
  if (job.stale && job.status === "completed") return "stale";
  return job.status === "completed" ? "pending review" : job.status;
}
function strategyLabel(job) {
  const strategy = job.strategy || (job.refine ? "refine" : "freehand");
  return {freehand:"Freehand", guided:"Guided", hybrid:"Hybrid", refine:"Accepted refinement"}[strategy] || strategy;
}
function strategyCopy() {
  const strategy = $("strategy").value;
  return {
    freehand:"Reference only. Compose a new pixel artwork from an independent blank starting point.",
    guided:"Reference + exact offline baseline grid and 8× preview. Preserve readable pose and proportions, refine contours and details.",
    hybrid:"Reference + exact offline baseline grid and 8× preview. Treat the base as an underdrawing and reshape it where useful."
  }[strategy];
}
function jobUsage(job) {
  const metadata = job.metadata;
  if (!metadata) return "";
  const time = Number.isFinite(metadata.elapsed_seconds) ? `${metadata.elapsed_seconds.toFixed(2)} s` : "";
  const usage = metadata.usage;
  return [time, usage ? `input ${usage.input_tokens ?? "—"} · output ${usage.output_tokens ?? "—"} tokens` : "no model usage reported",
    usage?.cached_input_tokens !== undefined ? `cached ${usage.cached_input_tokens}` : "",
    usage?.reasoning_output_tokens !== undefined ? `reasoning ${usage.reasoning_output_tokens}` : ""].filter(Boolean).join(" · ");
}
function discardDraft(id) {
  if (id) api(`/api/setup/${id}/discard`, {}).catch(() => {});
}
function clearReference() {
  setupVersion++; paletteVersion++; previewVersion++;
  clearTimeout(previewTimer); discardDraft(draftId);
  draftId=null;palette=[];locks=[];paletteSource="Source-derived";setupLoading=false;suggesting=false;previewReady=false;
  $("upload").value="";$("reuse-source").value="";$("upload-name").textContent="No reference selected";
  $("upload-preview").hidden=true;$("upload-placeholder").hidden=false;
  for(const id of ["upload-preview","setup-reference","setup-baseline","setup-mini-baseline"])$(id).removeAttribute("src");
  $("setup-baseline").hidden=true;$("setup-inline-preview").hidden=true;$("setup-preview-content").hidden=true;
  $("setup-baseline-placeholder").hidden=false;$("comparison-empty").hidden=false;
  $("palette-status").textContent="Load a reference for source-derived colours.";
  $("sample-status").textContent="";$("experiment-subtitle").textContent="Select a reference to continue.";
  renderPalette();error();updateControls();
}
function resetSetup() {
  refineMode=false;paletteSource="Source-derived";$("workbench").classList.remove("refine-mode");
  setupVersion++; paletteVersion++; previewVersion++;
  clearTimeout(previewTimer);
  discardDraft(draftId);
  draftId = null; palette = []; locks = []; setupLoading = false; suggesting = false; previewReady = false;
  experiment = null; selectedId = null; candidateReady = false; candidateUrl = "";
  $("setup-form").hidden = false; $("fixed-settings").hidden = true;
  $("setup-panel").open = true; $("experiment-list").value = "";
  $("name").value = ""; $("upload").value = ""; $("upload-name").textContent = "No reference selected";
  $("upload-preview").hidden = true; $("upload-placeholder").hidden = false;
  $("upload-preview").removeAttribute("src");
  $("setup-reference").removeAttribute("src"); $("sample-zoom").value = "fit";
  $("setup-baseline").removeAttribute("src"); $("setup-baseline").hidden = true;
  $("setup-inline-preview").hidden = true; $("setup-mini-baseline").removeAttribute("src");
  $("setup-baseline-placeholder").hidden = false;
  $("size").value = "32"; $("framing").value = "match"; $("instructions").value = capabilities.default_direction;
  const savedCount = Number(localStorage.getItem("pixerr-colour-count"));
  desiredCount = Number.isInteger(savedCount) && savedCount >= 4 && savedCount <= 16 ? savedCount : 12;
  $("color-count").value = String(desiredCount); renderPalette();
  $("palette-status").textContent = "Load a reference for source-derived colours.";
  $("comparison-empty").hidden = false; $("comparison-content").hidden = true; $("zoom-controls").hidden = true;
  $("setup-preview-content").hidden = true;
  $("artist-controls").hidden = true; $("experiment-title").textContent = "Comparison";
  $("experiment-subtitle").textContent = "Create an experiment to start comparing artwork.";
  $("history-list").replaceChildren(); $("history-empty").hidden = false; $("rating-form").hidden = true;
  $("export-link").removeAttribute("href"); $("export-link").classList.add("disabled");
  $("include-source").checked = false; localStorage.removeItem("pixerr-experiment");
   $("profile").value="custom";$("setup-strategy").value="freehand";$("profile-intent").textContent=profiles.custom.intent;resolvedSetup();
  error(); updateControls();
}
function hexColor(rgba) {
  return "#" + rgba.slice(0,3).map(channel => channel.toString(16).padStart(2,"0")).join("");
}
function rgbaColor(color) {
  return [1,3,5].map(i => parseInt(color.slice(i,i+2),16)).concat(255);
}
function renderPalette() {
  const target = $("palette");
  target.replaceChildren(item("span", "0", "swatch checker"));
  palette.forEach((color, index) => {
    const group = item("div", undefined, "swatch-editor" + (locks[index] ? " locked" : ""));
    const input = document.createElement("input"); input.type = "color"; input.value = color;
    input.setAttribute("aria-label", `Palette colour ${alphabet[index+1]}`);
    input.title = `Index ${alphabet[index+1]}`;
    input.disabled = locks[index];
    input.addEventListener("change", () => {
      if (!editColor(index, input.value)) input.value = palette[index];
    });
    const lock = item("button", locks[index] ? "Locked" : "Lock", "swatch-lock");
    lock.type = "button";
    lock.setAttribute("aria-label", `${locks[index] ? "Unlock" : "Lock"} swatch ${alphabet[index+1]}`);
    lock.setAttribute("aria-pressed", String(locks[index]));
    lock.addEventListener("click", () => {
      paletteVersion++; suggesting = false; locks[index] = !locks[index];
      $("palette-status").textContent = `${palette.length} colours · ${locks.filter(Boolean).length} locked`;
      renderPalette(); schedulePreview();
    });
    group.append(item("span", alphabet[index+1], "swatch-index"), input, lock);
    target.append(group);
  });
  const select = $("sample-target"), old = select.value;
  select.replaceChildren(new Option("Choose a sample target", ""));
  palette.forEach((color,index) => {
    if (!locks[index]) select.append(new Option(`Replace ${alphabet[index+1]} · ${color}`, String(index)));
  });
  if (palette.length < 16) select.append(new Option("Add new locked swatch", "add"));
  if ([...select.options].some(option => option.value === old)) select.value = old;
  updateControls();
}
function rgbaPalette() {
  return [[0,0,0,0], ...palette.map(rgbaColor)];
}
function countMessage(result) {
  const missing = result.requested - result.actual;
  $("palette-status").textContent = missing
    ? `${result.actual} available from source and locks (${result.source_colors} source colours). Add manual colours or choose fewer.`
    : `${result.actual} colours · ${result.source_colors} distinct source colours`;
}
function setCount(value) {
  desiredCount = value;
  $("color-count").value = String(value);
  localStorage.setItem("pixerr-colour-count", String(value));
}
function editColor(index, color) {
  paletteSource="Edited palette";
  color = color.toLowerCase();
  if (palette.some((existing, i) => i !== index && existing === color)) {
    error("That colour is already in the palette."); return false;
  }
  if (index === palette.length && palette.length >= 16) { error("Palette is full."); return false; }
  if (index < palette.length && locks[index]) { error("Unlock the swatch first."); return false; }
  paletteVersion++; suggesting = false;
  palette[index] = color; locks[index] = true;
  if (palette.length > desiredCount) setCount(palette.length);
  $("palette-status").textContent = `${palette.length} colours · manual pick locked`;
  renderPalette(); schedulePreview(); error(); return true;
}
function mergeSuggestions(result) {
  const colors = result.palette.slice(1).map(hexColor);
  const kept = palette.map((color,index) => ({color,index})).filter(entry => locks[entry.index]);
  const next = new Array(colors.length).fill(null), nextLocks = new Array(colors.length).fill(false);
  for (const entry of kept) {
    const index = entry.index < next.length && next[entry.index] === null ? entry.index : next.indexOf(null);
    next[index] = entry.color; nextLocks[index] = true;
  }
  const unlocked = colors.filter(color => !kept.some(entry => entry.color === color));
  for (let i=0; i<next.length; i++) if (next[i] === null) next[i] = unlocked.shift();
  palette = next; locks = nextLocks;
  countMessage(result); renderPalette(); schedulePreview();
}
async function regenerate() {
  paletteSource=locks.some(Boolean)?"Source-derived + locks":"Source-derived";
  if (!draftId || setupLoading) return;
  if (locks.filter(Boolean).length > desiredCount) {
    error("Unlock swatches before reducing below the locked count."); return;
  }
  const version = ++paletteVersion, id = draftId;
  suggesting = true; previewReady = false; updateControls();
  $("palette-status").textContent = "Finding source colours…";
  try {
    const result = await api(`/api/setup/${id}/suggest`, {
      count: desiredCount, locks:palette.filter((_,i) => locks[i]).map(rgbaColor)});
    if (draftId === id && paletteVersion === version) mergeSuggestions(result);
  } catch (err) {
    if (draftId === id && paletteVersion === version) { error(err.message); schedulePreview(); }
  } finally {
    if (paletteVersion === version) { suggesting = false; updateControls(); }
  }
}
function setupZoom() {
  const size = Number($("size").value);
  return Math.max(1, Math.floor((window.innerWidth < 701 ? 128 : 256) / size));
}
function sizeSetupPreview() {
  const size = Number($("size").value), pixels = size * setupZoom();
  const mini = size * Math.max(1,Math.floor(96 / size));
  $("setup-mini-baseline").style.width = mini + "px"; $("setup-mini-baseline").style.height = mini + "px";
  const sampleSize = $("sample-zoom").value === "fit" ? pixels : Number($("sample-zoom").value);
  $("setup-reference").style.width = sampleSize + "px"; $("setup-reference").style.height = sampleSize + "px";
  $("setup-baseline").style.width = pixels + "px"; $("setup-baseline").style.height = pixels + "px";
}
function schedulePreview() {
  previewVersion++; previewReady = false; updateControls();
  clearTimeout(previewTimer);
  if (!draftId || palette.length < 4 || palette.length > 16) {
    $("setup-preview-status").textContent = "At least four unique opaque colours are needed; prior preview retained if available.";
    $("mini-preview-status").textContent = "Prior preview — palette incomplete";
    return;
  }
  $("setup-preview-status").textContent = "Updating baseline…";
  $("mini-preview-status").textContent = "Updating… prior preview";
  previewTimer = setTimeout(runPreview, 140);
}
async function runPreview() {
  if (previewInFlight || !draftId || palette.length < 4 || setupLoading) return;
  const id = draftId, version = previewVersion, size = Number($("size").value), colors = rgbaPalette();
  previewInFlight = true;
  try {
    const result = await api(`/api/setup/${id}/preview`, {size,palette:colors});
    if (draftId === id && previewVersion === version) {
      $("setup-baseline").src = "data:image/png;base64," + result.preview;
      $("setup-mini-baseline").src = $("setup-baseline").src;
      $("setup-inline-preview").hidden = false;
      $("setup-baseline").hidden = false; $("setup-baseline-placeholder").hidden = true;
      $("setup-preview-status").textContent = `${size}×${size} · ${setupZoom()}× · ${metricText(result.metrics)}`;
      previewReady = true; $("mini-preview-status").textContent = `${size}×${size} · ready`; sizeSetupPreview();
    }
  } catch(err) {
    if (draftId === id && previewVersion === version) error(err.message);
  } finally {
    previewInFlight = false; updateControls();
    if (previewVersion !== version && draftId && palette.length >= 4 && !setupLoading) {
      clearTimeout(previewTimer); previewTimer = setTimeout(runPreview, 80);
    }
  }
}
function showDraft(result, name, duplicate = false) {
  if (draftId && draftId !== result.id) discardDraft(draftId);
  draftId = result.id; paletteVersion++;
  palette = result.palette.slice(1).map(hexColor);
  locks = duplicate ? result.palette_locks : palette.map(() => false);
  if (duplicate) {
    paletteSource=result.profile?.palette_source||"Saved palette";
    setCount(palette.length); $("name").value = result.name; $("size").value = String(result.size);
    $("framing").value = result.framing; $("instructions").value = result.instructions;
    $("palette-status").textContent = "Copied palette and locks. Edit or regenerate for the new experiment.";
    $("profile").value=result.profile?.id||"custom";$("setup-strategy").value=result.profile?.strategy||"freehand";
  } else {paletteSource="Source-derived";countMessage(result);}
  $("upload-name").textContent = name;
  const url = `/api/setup/${draftId}/source`;
  $("upload-preview").src = url; $("upload-preview").hidden = false; $("upload-placeholder").hidden = true;
  $("setup-reference").src = url;
  $("setup-source-meta").textContent = `${result.source.oriented_dimensions.join("×")} → 512×512 fit · bounds ${formatBounds(result.source.opaque_bounds)}`;
  $("setup-preview-content").hidden = false; $("comparison-empty").hidden = true;
  $("experiment-subtitle").textContent = "Adjust size and palette, then save the experiment.";
  sizeSetupPreview(); renderPalette(); schedulePreview();
}
async function setUpload(file, name) {
  if (file.size > 8 * 1024 * 1024) throw new Error("Image exceeds 8 MiB");
  if (locks.some(Boolean) && !confirm("Replace the reference and clear the current locked swatches?")) return;
  const version = ++setupVersion;
  paletteVersion++; previewVersion++; previewReady = false; setupLoading = true; suggesting = false;
  updateControls();
  $("palette-status").textContent = "Normalizing reference and finding source colours…";
  $("setup-preview-status").textContent = "Updating reference…";
  $("mini-preview-status").textContent = "Updating reference…";
  try {
    const result = await api("/api/setup", {image:await fileBase64(file), count:desiredCount});
    if (setupVersion !== version) { discardDraft(result.id); return; }
    setupLoading = false; showDraft(result, name);
    if (result.requested !== desiredCount) regenerate();
  } catch(err) {
    if (setupVersion === version) { error(err.message); setupLoading = false; schedulePreview(); }
  } finally {
    if (setupVersion === version) { setupLoading = false; updateControls(); }
  }
}
async function sampleReference(event) {
  const target = $("sample-target").value;
  if (!draftId || target === "" || setupLoading || suggesting) return;
  const rect = $("setup-reference").getBoundingClientRect(), side = Math.min(rect.width,rect.height);
  const x = Math.floor((event.clientX - rect.left - (rect.width-side)/2) * 512 / side);
  const y = Math.floor((event.clientY - rect.top - (rect.height-side)/2) * 512 / side);
  if (x < 0 || y < 0 || x >= 512 || y >= 512) return;
  const id = draftId, version = paletteVersion;
  try {
    const sample = await api(`/api/setup/${id}/sample`, {x,y});
    if (draftId === id && version === paletteVersion) {
      const color = hexColor(sample.color), index = target === "add" ? palette.length : Number(target);
      if (editColor(index,color)) $("sample-status").textContent = `Sampled ${color} at (${x}, ${y}) · locked swatch ${alphabet[index+1]}`;
    }
  } catch(err) { if (draftId === id && version === paletteVersion) error(err.message); }
}
function fileBase64(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result.split(",")[1]);
    reader.onerror = reject;
    reader.readAsDataURL(file);
  });
}
async function refreshList() {
  const list = await api("/api/experiments");
  const select = $("experiment-list");
  select.replaceChildren(new Option("Saved experiments", ""));
  for (const record of list) select.append(new Option(`${record.name} · ${record.size}×${record.size}`, record.id));
  if (experiment) select.value = experiment.id;
  $("reuse-source").replaceChildren(new Option("Choose saved experiment",""),...list.map(e=>new Option(e.name,e.id)));
  return list;
}
function applyExperiment(state, initial = false, newJob = false) {
  experiment = state;
  if (initial) {
    setupVersion++; paletteVersion++; previewVersion++;
    discardDraft(draftId); draftId = null; setupLoading = false; suggesting = false; previewReady = false;
    selectedId = state.jobs.at(-1)?.id ?? null;
    $("setup-form").hidden = true; $("fixed-settings").hidden = false;
    $("setup-panel").open = window.innerWidth >= 701;
    $("zoom").value = "2";
    $("region-enabled").checked = false; $("region-panel").open = false;
    $("x0").value = "0"; $("y0").value = "0";
    $("x1").value = String(Math.floor(state.size / 2)-1); $("y1").value = $("x1").value;
    for (const id of ["x0","y0","x1","y1"]) $(id).max = state.size - 1;
    $("direction").value = ""; $("consent").checked = false; $("refine-consent").checked = false;
    $("strategy").value = state.profile?.strategy || "freehand"; $("artist-mode").value="mock"; changeMode();
    $("include-source").checked = false; candidateUrl = ""; candidateReady = false;
    localStorage.setItem("pixerr-experiment", state.id);
  }
  if (newJob) selectedId = state.jobs.at(-1)?.id ?? null;
  if (!state.jobs.some(job => job.id === selectedId)) selectedId = state.jobs.at(-1)?.id ?? null;
  $("experiment-title").textContent = state.name;
  $("experiment-subtitle").textContent = `${state.size}×${state.size} · ${state.palette.length-1} opaque colours · revision ${state.revision}`+(state.parent?" · Forked reviewed candidate":"");
  $("fixed-info").textContent = `${state.size}×${state.size} · ${state.framing === "match" ? "Match margins" : "Artistic freedom"}`;
  const fixed = $("fixed-palette");
  fixed.replaceChildren(item("span", "0", "swatch checker"));
  state.palette.slice(1).forEach((rgba, i) => {
    const color = item("span", "", "swatch"); color.style.backgroundColor = `rgb(${rgba.slice(0,3).join(",")})`;
    color.title = `Index ${alphabet[i+1]}`; fixed.append(color);
  });
  $("comparison-empty").hidden = true; $("comparison-content").hidden = false; $("setup-preview-content").hidden = true; $("zoom-controls").hidden = false; $("artist-controls").hidden = false;
  $("source-meta").textContent = `${state.source.oriented_dimensions.join("×")} → 512×512 fit · opaque bounds ${formatBounds(state.source.opaque_bounds)}`;
  $("baseline-meta").textContent = metricText(state.baseline_metrics);
  $("reference-image").src = path("/image/source/1");
  $("baseline-image").src = path("/image/baseline/8");
  $("baseline-download").href = path("/image/baseline/1?download=1");
  renderCandidate(); renderHistory(); updateZoom(); updateExport(); updateControls();
}
function renderCandidate() {
  const job = selectedJob();
  let url = "", meta = "", title = "Candidate", notes = "Generate a mock candidate to try the review workflow.";
  let usage = "";
  if (job?.status === "completed") {
    url = path(`/image/candidate/8/${job.id}`);
    title = `${strategyLabel(job)} · ${jobLabel(job)}`;
    meta = metricText(job.metrics) + ` · ${job.changed_cells} changed` +
      (job.inputs?.seed ? ` · seed: ${job.inputs.seed.kind}` : "") +
      (job.region ? ` · rect (${job.region[0]},${job.region[1]})–(${job.region[2]},${job.region[3]})` : "");
    notes = job.notes;
    usage = jobUsage(job);
    $("candidate-download").href = path(`/image/candidate/1/${job.id}?download=1`);
  } else if (job) {
    title = `Artist · ${jobLabel(job)}`;
    notes = job.error || (job.status === "running" ? "Artist job running…" : "Waiting for artist…");
    if (experiment.accepted_id) {
      url = path(`/image/candidate/8/${experiment.accepted_id}`);
      meta = "Previous accepted version · " + metricText(experiment.accepted_metrics);
      $("candidate-download").href = path(`/image/candidate/1/${experiment.accepted_id}?download=1`);
    }
    usage = jobUsage(job);
  }
  $("candidate-title").textContent = title;
  $("candidate-meta").textContent = meta;
  $("review-title").textContent = job ? `${strategyLabel(job)} · ${job.mode === "mock" ? "Mock simulation" : job.model + " / " + job.effort} · ${jobLabel(job)}` : "Artist candidate";
  $("review-notes").textContent = notes; $("review-usage").textContent = usage;
  $("review-digest-panel").hidden = !job?.review_digest;
  $("review-digest").textContent = job?.review_digest || "";
  $("candidate-placeholder").hidden = Boolean(url);
  $("candidate-image").hidden = !url;
  $("candidate-download").hidden = !url;
  if (url !== candidateUrl) {
    candidateUrl = url; candidateReady = false;
    if (url) {
      const image = $("candidate-image");
      image.onload = () => { if (candidateUrl === url) {candidateReady = true; updateControls();} };
      image.onerror = () => { if (candidateUrl === url) {candidateReady = false; error("Candidate preview could not load"); updateControls();} };
      image.src = url;
    } else $("candidate-image").removeAttribute("src");
  }
}
function updateZoom() {
  if (!experiment) return;
  const zoom = Number($("zoom").value), width = experiment.size * zoom;
  $("reference-image").style.width = width + "px"; $("reference-image").style.height = width + "px";
  document.querySelectorAll(".pixel-stage").forEach(stage => {
    stage.style.width = width + "px"; stage.style.height = width + "px";
    stage.style.setProperty("--cell", zoom + "px");
    stage.classList.toggle("show-grid", $("grid-toggle").checked && zoom >= 4);
    const image = stage.querySelector("img");
    image.style.width = width + "px"; image.style.height = width + "px";
  });
  $("comparison-content").classList.toggle("compact-art",zoom<=2);
  showRegion();
}
function region() {
  if (!$("region-enabled").checked) return null;
  const values = ["x0","y0","x1","y1"].map(id => Number($(id).value));
  if (values.some(v => !Number.isInteger(v) || v < 0 || v >= experiment.size) ||
      values[0] > values[2] || values[1] > values[3]) throw new Error("Invalid selection coordinates");
  return values;
}
function showRegion() {
  const overlay = $("selection-overlay");
  let bounds;
  const job = selectedJob();
  if (job?.refine && !job.decision && ["queued","running","completed"].includes(job.status)) bounds = job.region;
  else { try { bounds = region(); } catch { bounds = null; } }
  overlay.hidden = !bounds || !candidateUrl;
  if (!overlay.hidden) {
    const zoom = Number($("zoom").value);
    overlay.style.left = bounds[0] * zoom + "px"; overlay.style.top = bounds[1] * zoom + "px";
    overlay.style.width = (bounds[2] - bounds[0] + 1) * zoom + "px";
    overlay.style.height = (bounds[3] - bounds[1] + 1) * zoom + "px";
  }
}
function showRating() {
  const job = selectedJob();
  $("rating-form").hidden = !job || job.status !== "completed";
  $("rating").value = job?.rating ?? "";
  $("comments").value = job?.comments ?? "";
}
function renderHistory() {
  const list = $("history-list");
  list.replaceChildren();
  $("history-empty").hidden = experiment.jobs.length > 0;
  for (const [index, job] of experiment.jobs.entries()) {
    const row = item("button", undefined, "history-row" + (job.id === selectedId ? " active" : ""));
    row.type = "button";
    const left = item("div");
    left.append(item("strong", `#${index+1} ${strategyLabel(job)} · ${job.mode}`));
    left.append(item("div", `${job.model} / ${job.effort} · base r${job.base_revision}`, "history-meta"));
    row.append(left, item("span", jobLabel(job), "badge"));
    row.addEventListener("click", () => {
      selectedId = job.id; $("consent").checked = false; $("refine-consent").checked = false; renderCandidate(); renderHistory(); showRating(); updateControls(); showRegion();
    });
    list.prepend(row);
  }
  if ($("rating-form").hidden || document.activeElement !== $("rating") && document.activeElement !== $("comments")) {
    showRating();
  }
}
function updateExport() {
  if (!experiment) return;
  $("export-link").href = path("/export" + ($("include-source").checked ? "?include_source=1" : ""));
  $("export-link").classList.remove("disabled");
}
function updateControls() {
  if(capabilities)resolvedSetup();
  if(experiment)$("artist-resolved").textContent=`${experiment.size}×${experiment.size} · ${experiment.profile?.palette_source||"Fixed palette"} · ${experiment.palette.length-1} opaque colours · ${refineMode?"Accepted refinement":$("strategy").value} · ${$("model").value}/${$("effort").value} · ${experiment.framing} · Instructions: ${experiment.instructions} · Job direction: ${$("direction").value||"(none)"}`;
  const active = activeJob(), live = $("artist-mode").value === "live";
  $("clear-reference").disabled = pending || (!draftId && !setupLoading && !$("upload").value);
  $("create").disabled = pending || !draftId || setupLoading || suggesting || !previewReady;
  $("regenerate").disabled = !draftId || setupLoading || suggesting;
  $("preset").disabled = !draftId || setupLoading;
  $("add-color").disabled = !draftId || palette.length >= 16 || setupLoading;
  $("remove-color").disabled = !draftId || palette.length <= 4 || !locks.includes(false) || setupLoading;
  $("unlock-all").disabled = !locks.some(Boolean) || setupLoading;
  $("sample-target").disabled = !draftId || setupLoading || suggesting;
  $("palette").querySelectorAll(".swatch-editor").forEach((group,index)=>{
    group.querySelector("input").disabled = locks[index] || setupLoading;
    group.querySelector("button").disabled = setupLoading;
  });
  $("artist-mode").disabled = Boolean(active) || pending;
  $("strategy").disabled = Boolean(active) || pending;
  $("model").disabled = Boolean(active) || pending; $("effort").disabled = Boolean(active) || pending;
  const configured = $("model").value && $("effort").value;
  const liveChoice = capabilities?.choices.some(choice => choice.model === $("model").value && choice.effort === $("effort").value);
  const unavailable = pending || Boolean(active) || !configured || (live && (!capabilities?.live_enabled || !liveChoice));
  $("generate").disabled = unavailable || (live && !$("consent").checked);
  $("refine").disabled = unavailable || (live && !$("refine-consent").checked) || !experiment?.accepted_id || selectedId !== experiment.accepted_id;
  $("cancel").hidden = !active;
  $("cancel").disabled = pending;
  $("accept").disabled = pending || Boolean(active) || !selectedPending() || !candidateReady;
  $("manual-fork").hidden = !selectedJob() || selectedJob().status!=="completed" || selectedId===experiment?.accepted_id;
  $("manual-fork").disabled = pending || !candidateReady;
  $("reject").disabled = pending || !selectedJob() || selectedJob().status !== "completed" || Boolean(selectedJob().decision);
  $("job-status").textContent = active?.status || "Ready";
  $("activity").textContent = active ? `${active.mode} ${active.refine ? "refinement" : "draft"} · ${Math.max(0, Math.floor(Date.now()/1000-(active.started||active.created)))}s elapsed` : "";
}
function populateModels() {
  const models = [...new Set(capabilities.choices.map(choice => choice.model))];
  if (!models.length) models.push("gpt-6.1-terra");
  $("model").replaceChildren(new Option("Choose model", ""), ...models.map(model => new Option(model, model)));
  if (models.includes(capabilities.default_model)) $("model").value = capabilities.default_model;
  else $("model").value = "";
  populateEfforts();
}
function populateEfforts() {
  const model = $("model").value;
  const efforts = capabilities.choices.filter(choice => choice.model === model).map(choice => choice.effort);
  if (!efforts.length && model && !capabilities.choices.length) efforts.push("medium");
  $("effort").replaceChildren(new Option("Choose effort", ""), ...efforts.map(effort => new Option(effort, effort)));
  if (model === capabilities.default_model && efforts.includes(capabilities.default_effort)) $("effort").value = capabilities.default_effort;
  else $("effort").value = "";
  changeMode();
}
function changeMode() {
  const live = $("artist-mode").value === "live";
  $("mode-badge").textContent = live ? "Live mode" : "Mock mode";
  $("consent-panel").hidden = !live;
  $("consent").checked = false; $("refine-consent").checked = false;
  $("strategy-description").textContent = strategyCopy();
  const seeded = $("strategy").value !== "freehand";
  $("consent-text").textContent = `${$("model").value} / ${$("effort").value}. Each job sends framed reference, palette, instructions and art direction to the Codex provider. ${seeded ? "The selected draft also sends the offline baseline grid and 8× preview. " : "The selected draft has no baseline seed. "}Accepted-version refinement sends that version’s grid and 8× preview. One bounded job, no automatic repairs. Usage may count against your plan.`;
  updateControls();
}
async function initialize() {
  capabilities = await api("/api/status");
  $("login-panel").hidden = true; $("workbench").hidden = false;
  $("experiment-list").hidden = false; $("new-experiment").hidden = false; $("logout").hidden = false;
  $("mode-badge").textContent = "Mock mode";
  $("artist-mode").querySelector('option[value="live"]').disabled = !capabilities.live_enabled;
  $("capability").textContent = `${capabilities.cli} · CLI authentication ${capabilities.authenticated ? "available" : "unavailable"} · ${capabilities.live_enabled ? "live preflight passed" : "mock-only startup"}`;
  $("batch-toggle").hidden = false; $("refine-path").hidden=false; $("manager-toggle").hidden=false;
  const previous = localStorage.getItem("pixerr-experiment");
  populateModels(); resetSetup();
  const list = await refreshList();
  if (previous && list.some(record => record.id === previous)) {
    applyExperiment(await api("/api/experiments/" + previous), true); await refreshList();
  }
  await window.pixerrBatch?.restore();
}
async function action(callback) {
  if (pending) return;
  error(); busy(true);
  try { await callback(); } catch (err) { error(err.message); } finally { busy(false); }
}
async function launch(refine) {
  await action(async () => {
    const live = $("artist-mode").value === "live";
    const consent = refine ? $("refine-consent").checked : $("consent").checked;
    if (live && !consent) throw new Error("Explicit consent required");
    const id = Array.from(crypto.getRandomValues(new Uint8Array(16)), n => n.toString(16).padStart(2,"0")).join("");
    const data = {request_id:id, mode: $("artist-mode").value, model: $("model").value,
      effort:$("effort").value, consent, refine, strategy:refine ? "refine" : $("strategy").value,
      direction:$("direction").value, base_revision:experiment.revision,
      accepted_id:refine ? selectedId : null, region:refine ? region() : null};
    $("consent").checked = false; $("refine-consent").checked = false;
    const result = await api(path("/jobs"), data);
    applyExperiment(result, false, true);
  });
}
$("login-form").addEventListener("submit", async event => {
  event.preventDefault(); $("login-error").textContent = "";
  try { await api("/api/login", {token:$("token").value}); $("token").value = ""; await initialize(); }
  catch (err) { $("login-error").textContent = err.message; }
});
$("logout").addEventListener("click", async () => { try { await api("/api/logout", {}); location.reload(); } catch (err) { error(err.message); } });
$("new-experiment").addEventListener("click",()=>{window.pixerrManager?.close();window.pixerrBatch?.close();resetSetup();});
$("clear-reference").addEventListener("click",clearReference);
$("refine-path").addEventListener("click",refinePath);
$("profile").addEventListener("change",applyProfile);$("profile-reset").addEventListener("click",applyProfile);
$("setup-form").addEventListener("input",resolvedSetup);
$("manual-backdrop").addEventListener("change",()=>{$("comparison-content").dataset.backdrop=$("manual-backdrop").value;});
$("new-from-setup").addEventListener("click", resetSetup);
$("experiment-list").addEventListener("change", async event => {
  window.pixerrManager?.close();window.pixerrBatch?.close();
  const id = event.target.value;
  if (!id) { resetSetup(); return; }
  await action(async () => { applyExperiment(await api("/api/experiments/" + id), true); });
});
$("color-count").replaceChildren(...Array.from({length:13}, (_,i) => new Option(`${i+4} colours`, String(i+4))));
$("upload").addEventListener("change", async event => {
  try { if(event.target.files[0]) await setUpload(event.target.files[0], event.target.files[0].name); } catch(err){error(err.message);}
});
$("demo").addEventListener("click", async () => {
  try {
    const response = await fetch("/api/fixture"); if (!response.ok) throw new Error("Example unavailable");
    await setUpload(await response.blob(), "Amber-breasted river bird");
    if (!$("name").value) $("name").value = "Amber-breasted river bird";
  } catch(err){error(err.message);}
});
$("color-count").addEventListener("change", () => {
  const count = Number($("color-count").value);
  if (count < locks.filter(Boolean).length) {
    $("color-count").value = String(desiredCount); error("Unlock swatches before reducing the colour count."); return;
  }
  setCount(count); error(); if (draftId && !setupLoading) regenerate();
});
$("regenerate").addEventListener("click",regenWithError);
function regenWithError() { error(); regenerate(); }
$("preset").addEventListener("click", () => {
  paletteSource="M2 retro";
  if (locks.some(Boolean)) { error("Unlock swatches before replacing the palette with M2."); return; }
  paletteVersion++; suggesting = false; palette = [...m2Palette]; locks = palette.map(()=>false);
  setCount(palette.length); $("palette-status").textContent = "Explicit M2 bird preset.";
  renderPalette(); schedulePreview(); error();
});
$("unlock-all").addEventListener("click", () => {
  paletteVersion++; suggesting = false; locks = palette.map(()=>false);
  $("palette-status").textContent = `${palette.length} colours · all unlocked`;
  renderPalette(); schedulePreview(); error();
});
$("add-color").addEventListener("click", () => editColor(palette.length,$("manual-color").value));
$("remove-color").addEventListener("click", () => {
  paletteSource="Edited palette";
  const index = locks.lastIndexOf(false);
  if (index < 0 || palette.length <= 4) return;
  paletteVersion++; suggesting = false; palette.splice(index,1); locks.splice(index,1);
  setCount(Math.max(4,palette.length)); renderPalette(); schedulePreview();
});
$("setup-reference").addEventListener("click",sampleReference);
$("sample-zoom").addEventListener("change",sizeSetupPreview);
$("size").addEventListener("change", () => { sizeSetupPreview(); if (draftId) schedulePreview(); });
window.addEventListener("resize", sizeSetupPreview);
$("reuse-reference").addEventListener("click",()=>action(async()=>{
  const id=$("reuse-source").value;if(!id)throw Error("Choose a saved reference");
  const result=await api("/api/experiments/"+id+"/duplicate",{});
  resetSetup();showDraft(result,result.name,true);
}));
$("manual-fork").addEventListener("click",()=>action(async()=>{
  const job=selectedJob();if(!job||!candidateReady)throw Error("Preview the candidate first");
  const state=await api(path("/jobs/"+job.id+"/fork"),{digest:job.review_digest});
  applyExperiment(state,true);await refreshList();refinePath();
}));
$("duplicate-setup").addEventListener("click", () => action(async()=>{
  const result = await api(path("/duplicate"),{});
  resetSetup(); showDraft(result,result.name,true);
}));
$("setup-form").addEventListener("submit", event => {
  event.preventDefault(); action(async () => {
    if (!draftId || !previewReady) throw new Error("Wait for a valid baseline preview");
    const data = {name:$("name").value, size:Number($("size").value), palette:rgbaPalette(),
      framing:$("framing").value, instructions:$("instructions").value, source_id:draftId, palette_locks:locks,profile:{id:$("profile").value,version:1,strategy:$("setup-strategy").value,palette_source:paletteSource}};
    const state = await api("/api/experiments",data);
    discardDraft(draftId); draftId = null; previewVersion++; previewReady = false;
    applyExperiment(state,true); await refreshList();
  });
});
$("zoom").addEventListener("change",updateZoom); $("grid-toggle").addEventListener("change",updateZoom);
for (const id of ["region-enabled","x0","y0","x1","y1"]) $(id).addEventListener("input",()=>{ $("refine-consent").checked=false; showRegion(); updateControls(); });
$("direction").addEventListener("input",()=>{ $("consent").checked=false; $("refine-consent").checked=false; updateControls(); });
$("artist-mode").addEventListener("change",changeMode); $("model").addEventListener("change",populateEfforts);
$("effort").addEventListener("change",changeMode); $("strategy").addEventListener("change",changeMode);
$("consent").addEventListener("change",updateControls); $("refine-consent").addEventListener("change",updateControls);
$("generate").addEventListener("click",()=>launch(false)); $("refine").addEventListener("click",()=>launch(true));
$("cancel").addEventListener("click",()=>action(async()=>{const job=activeJob();if(job)applyExperiment(await api(path(`/jobs/${job.id}/cancel`),{}));}));
$("accept").addEventListener("click",()=>action(async()=>{
  const job=selectedJob(); if (!selectedPending() || !candidateReady) return;
  applyExperiment(await api(path(`/jobs/${job.id}/accept`),{digest:job.review_digest})); await refreshList();
}));
$("reject").addEventListener("click",()=>action(async()=>{const job=selectedJob();if(job)applyExperiment(await api(path(`/jobs/${job.id}/reject`),{}));}));
$("include-source").addEventListener("change",updateExport);
$("rating-form").addEventListener("submit",event=>{event.preventDefault();action(async()=>{
  applyExperiment(await api(path("/rating"),{job_id:selectedId,rating:$("rating").value ? Number($("rating").value):null,comments:$("comments").value}));
});});
setInterval(async()=>{
  if (!experiment || polling || pending || !activeJob()) return;
  const id=experiment.id;
  polling=true;
  try {const result=await api("/api/experiments/"+id);if(experiment?.id===id && !pending)applyExperiment(result);}
  catch(err){error(err.message);}finally{polling=false;}
},700);
initialize().catch(()=>{ $("login-panel").hidden=false; });
