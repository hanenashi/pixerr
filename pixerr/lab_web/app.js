"use strict";
const $ = id => document.getElementById(id);
const alphabet = "0123456789ABCDEFG";
const m2Palette = ["#202d35","#264858","#2a6877","#429091","#6fb8a8","#a6dbc2",
  "#914336","#c46b43","#eba55d","#f7ddaa","#fff4d8","#815f48"];
let capabilities, experiment = null, selectedId = null, upload = null;
let uploadUrl = null, polling = false, pending = false, palette = [...m2Palette];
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
function jobUsage(job) {
  const metadata = job.metadata;
  if (!metadata) return "";
  const time = Number.isFinite(metadata.elapsed_seconds) ? `${metadata.elapsed_seconds.toFixed(2)} s` : "";
  const usage = metadata.usage;
  return [time, usage ? `input ${usage.input_tokens ?? "—"} · output ${usage.output_tokens ?? "—"} tokens` : "no model usage reported",
    usage?.cached_input_tokens !== undefined ? `cached ${usage.cached_input_tokens}` : "",
    usage?.reasoning_output_tokens !== undefined ? `reasoning ${usage.reasoning_output_tokens}` : ""].filter(Boolean).join(" · ");
}
function resetSetup() {
  experiment = null; selectedId = null; upload = null; candidateReady = false; candidateUrl = "";
  $("setup-form").hidden = false; $("fixed-settings").hidden = true;
  $("setup-panel").open = true; $("experiment-list").value = "";
  $("name").value = ""; $("upload").value = ""; $("upload-name").textContent = "No reference selected";
  $("upload-preview").hidden = true; $("upload-placeholder").hidden = false;
  if (uploadUrl) URL.revokeObjectURL(uploadUrl);
  uploadUrl = null;
  $("size").value = "32"; $("framing").value = "match"; $("instructions").value = capabilities.default_direction;
  palette = [...m2Palette]; renderPalette();
  $("comparison-empty").hidden = false; $("comparison-content").hidden = true;
  $("artist-controls").hidden = true; $("experiment-title").textContent = "Comparison";
  $("experiment-subtitle").textContent = "Create an experiment to start comparing artwork.";
  $("history-list").replaceChildren(); $("history-empty").hidden = false; $("rating-form").hidden = true;
  $("export-link").removeAttribute("href"); $("export-link").classList.add("disabled");
  $("include-source").checked = false; localStorage.removeItem("pixerr-experiment");
  error(); updateControls();
}
function renderPalette() {
  const target = $("palette");
  target.replaceChildren(item("span", "0", "swatch checker"));
  palette.forEach((color, index) => {
    const input = document.createElement("input"); input.type = "color"; input.value = color;
    input.setAttribute("aria-label", `Palette colour ${alphabet[index+1]}`);
    input.title = `Index ${alphabet[index+1]}`;
    input.addEventListener("input", () => palette[index] = input.value);
    target.append(input);
  });
  $("add-color").disabled = palette.length >= 16;
  $("remove-color").disabled = palette.length <= 4;
}
function rgbaPalette() {
  return [[0,0,0,0], ...palette.map(color => [1,3,5].map(i => parseInt(color.slice(i,i+2),16)).concat(255))];
}
function setUpload(file, name) {
  if (file.size > 8 * 1024 * 1024) throw new Error("Image exceeds 8 MiB");
  if (uploadUrl) URL.revokeObjectURL(uploadUrl);
  upload = file; uploadUrl = URL.createObjectURL(file);
  $("upload-preview").src = uploadUrl; $("upload-preview").hidden = false; $("upload-placeholder").hidden = true;
  $("upload-name").textContent = name; updateControls();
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
  return list;
}
function applyExperiment(state, initial = false, newJob = false) {
  experiment = state;
  if (initial) {
    selectedId = state.jobs.at(-1)?.id ?? null;
    $("setup-form").hidden = true; $("fixed-settings").hidden = false;
    $("setup-panel").open = window.innerWidth >= 701;
    $("zoom").value = window.innerWidth < 701 ? String(Math.min(8, Math.max(2, 128 / state.size))) : "8";
    $("region-enabled").checked = false; $("region-panel").open = false;
    $("x0").value = "0"; $("y0").value = "0";
    $("x1").value = String(Math.floor(state.size / 2)-1); $("y1").value = $("x1").value;
    for (const id of ["x0","y0","x1","y1"]) $(id).max = state.size - 1;
    $("direction").value = ""; $("consent").checked = false;
    $("include-source").checked = false; candidateUrl = ""; candidateReady = false;
    localStorage.setItem("pixerr-experiment", state.id);
  }
  if (newJob) selectedId = state.jobs.at(-1)?.id ?? null;
  if (!state.jobs.some(job => job.id === selectedId)) selectedId = state.jobs.at(-1)?.id ?? null;
  $("experiment-title").textContent = state.name;
  $("experiment-subtitle").textContent = `${state.size}×${state.size} · ${state.palette.length-1} opaque colours · revision ${state.revision}`;
  $("fixed-info").textContent = `${state.size}×${state.size} · ${state.framing === "match" ? "Match margins" : "Artistic freedom"}`;
  const fixed = $("fixed-palette");
  fixed.replaceChildren(item("span", "0", "swatch checker"));
  state.palette.slice(1).forEach((rgba, i) => {
    const color = item("span", "", "swatch"); color.style.backgroundColor = `rgb(${rgba.slice(0,3).join(",")})`;
    color.title = `Index ${alphabet[i+1]}`; fixed.append(color);
  });
  $("comparison-empty").hidden = true; $("comparison-content").hidden = false; $("artist-controls").hidden = false;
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
    title = `${job.refine ? "Refinement" : "Candidate"} · ${jobLabel(job)}`;
    meta = metricText(job.metrics) + ` · ${job.changed_cells} changed` +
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
  $("review-title").textContent = job ? `${job.mode === "mock" ? "Mock simulation" : job.model + " / " + job.effort} · ${jobLabel(job)}` : "Artist candidate";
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
    left.append(item("strong", `#${index+1} ${job.refine ? "Refine" : "Draft"} · ${job.mode}`));
    left.append(item("div", `${job.model} / ${job.effort} · base r${job.base_revision}`, "history-meta"));
    row.append(left, item("span", jobLabel(job), "badge"));
    row.addEventListener("click", () => {
      selectedId = job.id; renderCandidate(); renderHistory(); showRating(); updateControls(); showRegion();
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
  const active = activeJob(), live = $("artist-mode").value === "live";
  $("create").disabled = pending || !upload;
  $("artist-mode").disabled = Boolean(active) || pending;
  $("model").disabled = Boolean(active) || pending; $("effort").disabled = Boolean(active) || pending;
  const configured = $("model").value && $("effort").value;
  const liveChoice = capabilities?.choices.some(choice => choice.model === $("model").value && choice.effort === $("effort").value);
  $("generate").disabled = pending || Boolean(active) || !configured || (live && (!$("consent").checked || !capabilities?.live_enabled || !liveChoice));
  $("refine").disabled = $("generate").disabled || !experiment?.accepted_id || selectedId !== experiment.accepted_id;
  $("cancel").hidden = !active;
  $("cancel").disabled = pending;
  $("accept").disabled = pending || Boolean(active) || !selectedPending() || !candidateReady;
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
  $("consent").checked = false;
  $("consent-text").textContent = `${$("model").value} / ${$("effort").value}. Sends the framed reference, palette, instructions and art direction to the Codex provider; refinement also sends accepted grid and preview. One bounded job, no automatic repairs. Usage may count against your plan.`;
  updateControls();
}
async function initialize() {
  capabilities = await api("/api/status");
  $("login-panel").hidden = true; $("workbench").hidden = false;
  $("experiment-list").hidden = false; $("new-experiment").hidden = false; $("logout").hidden = false;
  $("mode-badge").textContent = "Mock mode";
  $("artist-mode").querySelector('option[value="live"]').disabled = !capabilities.live_enabled;
  $("capability").textContent = `${capabilities.cli} · CLI authentication ${capabilities.authenticated ? "available" : "unavailable"} · ${capabilities.live_enabled ? "live preflight passed" : "mock-only startup"}`;
  const previous = localStorage.getItem("pixerr-experiment");
  populateModels(); resetSetup();
  const list = await refreshList();
  if (previous && list.some(record => record.id === previous)) {
    applyExperiment(await api("/api/experiments/" + previous), true); await refreshList();
  }
}
async function action(callback) {
  if (pending) return;
  error(); busy(true);
  try { await callback(); } catch (err) { error(err.message); } finally { busy(false); }
}
async function launch(refine) {
  await action(async () => {
    const live = $("artist-mode").value === "live";
    if (live && !$("consent").checked) throw new Error("Explicit consent required");
    const id = Array.from(crypto.getRandomValues(new Uint8Array(16)), n => n.toString(16).padStart(2,"0")).join("");
    const data = {request_id:id, mode: $("artist-mode").value, model: $("model").value,
      effort:$("effort").value, consent:$("consent").checked, refine,
      direction:$("direction").value, base_revision:experiment.revision,
      accepted_id:refine ? selectedId : null, region:refine ? region() : null};
    $("consent").checked = false;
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
$("new-experiment").addEventListener("click", resetSetup);
$("new-from-setup").addEventListener("click", resetSetup);
$("experiment-list").addEventListener("change", async event => {
  const id = event.target.value;
  if (!id) { resetSetup(); return; }
  await action(async () => { applyExperiment(await api("/api/experiments/" + id), true); });
});
$("upload").addEventListener("change", event => { try { if(event.target.files[0]) setUpload(event.target.files[0], event.target.files[0].name); } catch(err){error(err.message);} });
$("demo").addEventListener("click", () => action(async () => {
  const response = await fetch("/api/fixture"); if (!response.ok) throw new Error("Example unavailable");
  setUpload(await response.blob(), "Amber-breasted river bird");
  if (!$("name").value) $("name").value = "Amber-breasted river bird";
}));
$("preset").addEventListener("click", () => { palette = [...m2Palette]; renderPalette(); });
$("add-color").addEventListener("click", () => { if (palette.length<16) {palette.push("#808080");renderPalette();} });
$("remove-color").addEventListener("click", () => { if (palette.length>4) {palette.pop();renderPalette();} });
$("setup-form").addEventListener("submit", event => {
  event.preventDefault(); action(async () => {
    if (!upload) throw new Error("Choose a reference");
    const data = {name:$("name").value, size:Number($("size").value), palette:rgbaPalette(),
      framing:$("framing").value, instructions:$("instructions").value, image:await fileBase64(upload)};
    applyExperiment(await api("/api/experiments",data),true); await refreshList();
  });
});
$("zoom").addEventListener("change",updateZoom); $("grid-toggle").addEventListener("change",updateZoom);
for (const id of ["region-enabled","x0","y0","x1","y1"]) $(id).addEventListener("input",showRegion);
$("artist-mode").addEventListener("change",changeMode); $("model").addEventListener("change",populateEfforts);
$("effort").addEventListener("change",changeMode); $("consent").addEventListener("change",updateControls);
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
