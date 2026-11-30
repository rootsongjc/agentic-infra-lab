// The presenter's console. One page: the photo, the theme, the job as the back end runs it,
// the timeline, and the two guardrail controls of Act 3.
//
// What moves on this page is what the application reports: the steps and the notes come
// with every state it publishes (ail_demo/pipeline.py), the timeline's rows from
// /api/trace. The page adds two things it measures itself and says so: the seconds a step
// has been under way, counted from the job's own clock, and the answers to the burst.
const $ = (id) => document.getElementById(id);
const el = (tag, cls, text) => { const node = document.createElement(tag); if (cls) node.className = cls; if (text != null) node.textContent = text; return node; };
const seconds = (ms) => `${(Math.max(0, ms) / 1000).toFixed(1)} s`;
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
const MAX_SIDE = 1536;

let server = null;                    // the application's latest state
const ui = {
  photo: null,                        // { blob, url, width, height, from }: the still that Start uploads
  theme: null,
  uploading: null,                    // { began, bytes } while the upload is under way
  uploaded: {},                       // job id -> milliseconds this page measured from Start to accepted
  hiddenJob: undefined,               // the job that was on the page when a new photo was begun: no longer shown
  camera: { state: "off", message: "", stream: null, deviceId: localStorage.getItem("ail-camera") || "" },
  startError: "", photoError: "",
  subject: "job",                     // which timeline is shown: job, burst or drill
  burst: null, drillSeen: null, purgeArmed: 0, locked: false, live: false,
};
const clock = { id: null, from: 0, seen: null };
const traces = { job: null, drill: null };   // what /api/trace last answered, by subject

// -- the application's state: one WebSocket, and plain HTTP while it is down -------------------
function connect() {
  let delay = 500;
  const poll = async () => {
    try {
      const reply = await fetch("/api/state", { cache: "no-store" });
      if (reply.status === 403) { ui.locked = true; render(); return; }
      if (reply.ok) { if (ui.locked) location.reload(); accept(await reply.json()); }
    } catch { /* the next round */ }
  };
  poll();
  setInterval(() => { if (!ui.live) poll(); }, 2000);
  const open = () => {
    const socket = new WebSocket(`${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/ws`);
    socket.onopen = () => { delay = 500; ui.live = true; render(); };
    socket.onmessage = (event) => accept(JSON.parse(event.data));
    socket.onclose = () => { ui.live = false; render(); setTimeout(open, delay); delay = Math.min(delay * 2, 5000); };
  };
  open();
}
function accept(next) {
  const before = server;
  server = next;
  if (ui.hiddenJob === undefined) ui.hiddenJob = null;
  if (ui.theme === null) ui.theme = next.themes.find((t) => t.id === localStorage.getItem("ail-theme"))?.id ?? null;
  const job = shownJob();
  if (job && job.id !== before?.job?.id) { ui.subject = "job"; traces.job = null; }
  if (next.drill && next.drill.trace_id !== ui.drillSeen) { ui.drillSeen = next.drill.trace_id; if (before) ui.subject = "drill"; traces.drill = null; }
  render();
  refreshTrace();
}
// The job the page shows: the application's latest, unless a new photo was begun since.
const shownJob = () => (server?.job && server.job.id !== ui.hiddenJob ? server.job : null);
const busy = () => Boolean(ui.uploading || server?.busy);

// -- the photo: the camera, a file, or the test card -------------------------------------------
const cameraPossible = () => window.isSecureContext && Boolean(navigator.mediaDevices?.getUserMedia);
function stopCamera() {
  for (const track of ui.camera.stream?.getTracks() ?? []) track.stop();
  ui.camera.stream = null; $("video").srcObject = null;
  if (ui.camera.state === "live" || ui.camera.state === "starting") ui.camera.state = "off";
}
async function startCamera(deviceId) {
  const camera = ui.camera;
  if (!cameraPossible()) {
    camera.state = "unavailable";
    beginNewPhoto();
    camera.message = `A browser gives a page the camera only over HTTPS or on http://127.0.0.1; this page is on ${location.protocol}//${location.host}. Pick a file (P), or drop a photo on the left picture.`;
    return render();
  }
  stopCamera();
  camera.state = "starting"; camera.message = ""; ui.photoError = ""; beginNewPhoto(); render();
  try {
    const video = { width: { ideal: 1920 }, height: { ideal: 1440 } };
    if (deviceId) video.deviceId = { exact: deviceId };
    camera.stream = await navigator.mediaDevices.getUserMedia({ video, audio: false });
  } catch (problem) {
    if (deviceId && ["OverconstrainedError", "NotFoundError"].includes(problem.name)) {
      camera.deviceId = ""; localStorage.removeItem("ail-camera");
      return startCamera("");                // the camera chosen last time is not there: any camera
    }
    camera.state = { NotAllowedError: "denied", SecurityError: "denied", NotFoundError: "none" }[problem.name] ?? "error";
    camera.message = {
      denied: "The browser did not allow the camera. Pick a file (P), or drop a photo on the left picture. To allow it: the camera symbol in the address bar, then reload.",
      none: "No camera was found. Pick a file (P), or drop a photo on the left picture.",
      error: `The camera did not start (${problem.name}): another application may be using it. Pick a file (P), or try again.`,
    }[camera.state];
    return render();
  }
  const video = $("video");
  video.srcObject = camera.stream;
  try { await video.play(); } catch { /* shown once it can play */ }
  const track = camera.stream.getVideoTracks()[0];
  camera.state = "live";
  camera.deviceId = track.getSettings().deviceId || deviceId || "";
  if (camera.deviceId) localStorage.setItem("ail-camera", camera.deviceId);
  track.onended = () => { if (camera.stream?.getVideoTracks()[0] === track) { stopCamera(); camera.state = "error"; camera.message = "The camera was disconnected. C starts it again; P picks a file."; render(); } };
  await listCameras();
  render();
}
async function listCameras() {
  if (!navigator.mediaDevices?.enumerateDevices) return;
  const cameras = (await navigator.mediaDevices.enumerateDevices()).filter((d) => d.kind === "videoinput" && d.deviceId);
  const list = $("camera-list");
  if (!cameras.length) return;
  list.replaceChildren(...cameras.map((device, n) => {
    const option = el("option", null, device.label || `Camera ${n + 1}`); option.value = device.deviceId;
    option.selected = device.deviceId === ui.camera.deviceId; return option;
  }));
}
// A new photo is being made: the job that was on the page gives way to it.
function beginNewPhoto() { ui.hiddenJob = server?.job?.id ?? null; ui.startError = ""; traces.job = null; }
function setPhoto(blob, width, height, from) {
  if (ui.photo) URL.revokeObjectURL(ui.photo.url);
  ui.photo = { blob, url: URL.createObjectURL(blob), width, height, from };
  ui.photoError = blob.size > (server?.max_upload_bytes ?? Infinity) ? "This photo is larger than the upload limit." : "";
  beginNewPhoto(); render();
}
function clearPhoto() { if (ui.photo) URL.revokeObjectURL(ui.photo.url); ui.photo = null; }
// Scale to at most 1536 px and re-encode: a smaller upload, and no EXIF (no GPS position).
async function toJpeg(source, width, height) {
  const scale = Math.min(1, MAX_SIDE / Math.max(width, height));
  const canvas = el("canvas"); canvas.width = Math.round(width * scale); canvas.height = Math.round(height * scale);
  canvas.getContext("2d").drawImage(source, 0, 0, canvas.width, canvas.height);
  const blob = await new Promise((resolve) => canvas.toBlob(resolve, "image/jpeg", 0.85));
  return { blob, width: canvas.width, height: canvas.height };
}
async function capture() {
  const video = $("video");
  if (ui.camera.state !== "live" || !video.videoWidth) return;
  const still = await toJpeg(video, video.videoWidth, video.videoHeight);
  setPhoto(still.blob, still.width, still.height, "camera");
}
async function useFile(file) {
  if (!file || busy()) return;
  try {
    const bitmap = await createImageBitmap(file, { imageOrientation: "from-image" });
    const still = await toJpeg(bitmap, bitmap.width, bitmap.height);
    setPhoto(still.blob, still.width, still.height, "file");
  } catch {
    ui.photoError = `The browser cannot read "${file.name}" as a picture. Use a JPEG or PNG file.`; render();
  }
}
async function useTestcard() {
  if (busy()) return;
  const reply = await fetch("/static/testcard.jpg");
  if (!reply.ok) { ui.photoError = "The test card could not be loaded."; return render(); }
  const blob = await reply.blob(); const bitmap = await createImageBitmap(blob);
  setPhoto(blob, bitmap.width, bitmap.height, "testcard");
}
function cameraButton() {
  if (busy()) return;
  if (ui.camera.state === "live" && !ui.photo) return capture();
  if (ui.camera.state === "live") { clearPhoto(); beginNewPhoto(); return render(); }   // retake: the camera is still on
  clearPhoto(); return startCamera(ui.camera.deviceId);
}

// -- Start: the photo and the theme in one request ---------------------------------------------
const startBlock = () => (ui.uploading ? "Uploading the photo…" : server?.busy ? "A job is running: one at a time."
  : !ui.photo ? "First a photo: the camera, a file, or the test card." : ui.photoError ? ui.photoError
  : !ui.theme ? "Choose a theme." : "");
async function start() {
  if (startBlock() || !server) return;
  ui.uploading = { began: performance.now(), bytes: ui.photo.blob.size }; ui.startError = ""; ui.subject = "job";
  stopCamera(); render();
  const form = new FormData(); form.append("theme", ui.theme); form.append("photo", ui.photo.blob, "photo.jpg");
  try {
    const reply = await fetch("/api/jobs", { method: "POST", body: form });
    if (reply.ok) {
      ui.uploaded[(await reply.json()).id] = performance.now() - ui.uploading.began;
      ui.hiddenJob = null;
    } else {
      const said = (await reply.json().catch(() => ({}))).error;
      ui.startError = reply.status === 429 && !said ? "The gateway's rate limit on new jobs refused it (429). Wait a moment."
        : reply.status === 403 ? "The presenter token is needed again: open the link once more."
        : `Not started: ${said || `HTTP ${reply.status}`}.`;
    }
  } catch {
    ui.startError = "Not started: no answer from the demo. Is the entry up?";
  }
  ui.uploading = null; render();
}

// -- Act 3 (a): a burst at the gateway's rate limit --------------------------------------------
const counters = async () => { try { const r = await fetch("/api/guardrails", { cache: "no-store" }); return r.ok ? await r.json() : null; } catch { return null; } };
async function burst() {
  if (ui.burst?.running || !server) return;
  const total = 200;
  const run = ui.burst = { running: true, total, passed: 0, rejected: 0, other: 0, answers: [], refusal: null, began: 0, ms: null, before: null, after: null };
  ui.subject = "burst"; render();
  run.before = await counters();
  run.began = performance.now();
  await Promise.all(Array.from({ length: total }, async () => {
    try {
      const reply = await fetch("/api/tap", { method: "POST", cache: "no-store" });
      const at = performance.now() - run.began;
      if (reply.status === 429) {
        run.rejected += 1; run.answers.push({ at, ok: false });
        if (!run.refusal) {
          const head = ["retry-after", "x-ratelimit-limit", "x-ratelimit-remaining", "x-ratelimit-reset"].filter((h) => reply.headers.get(h) != null).map((h) => `${h}: ${reply.headers.get(h)}`);
          run.refusal = { status: `HTTP 429 ${reply.statusText}`.trim(), head, body: (await reply.text()).slice(0, 160).trim() };
        }
      } else if (reply.ok) { run.passed += 1; run.answers.push({ at, ok: true }); } else run.other += 1;
    } catch { run.other += 1; }
    paintSoon();
  }));
  run.ms = performance.now() - run.began; run.running = false; render();
  // The gateway's own counters reach Prometheus with its next scrape (every 5 s).
  for (let round = 0; round < 8 && ui.burst === run; round += 1) {
    await sleep(2000);
    run.after = await counters();
    render();
    const moved = (key) => run.before?.[key] != null && run.after?.[key] != null && run.after[key] - run.before[key];
    if (moved("tap_passed") + moved("tap_limited") >= run.passed + run.rejected) break;
  }
  run.settled = true; render();
}
async function drill() {
  if (server?.drill?.status === "running" || ui.drillAsked) return;
  ui.drillAsked = true; ui.drillError = ""; render();
  try {
    const reply = await fetch("/api/control/drill", { method: "POST" });
    if (!reply.ok) ui.drillError = `Not started: ${(await reply.json().catch(() => ({}))).error || `HTTP ${reply.status}`}.`;
  } catch { ui.drillError = "Not started: no answer from the demo."; }
  ui.drillAsked = false; render();
}
async function purge() {
  if (busy()) return;
  if (Date.now() - ui.purgeArmed > 4000) { ui.purgeArmed = Date.now(); render(); setTimeout(render, 4100); return; }
  ui.purgeArmed = 0;
  await fetch("/api/control/purge", { method: "POST" });
  clearPhoto(); ui.hiddenJob = null; render();
}

// -- the timeline's rows, from the application -------------------------------------------------
let traceBusy = false;
async function refreshTrace() {
  const subject = ui.subject === "drill" ? "drill" : "job";
  const target = subject === "drill" ? server?.drill : shownJob();
  if (!target || traceBusy || (subject === "job" && target.status === "queued")) return;
  const known = traces[subject];
  const running = target.status === "running" || Boolean(known?.id === target.trace_id && known.data.running);
  // Asked again while it runs, and afterwards until the same trace came twice: spans reach
  // Jaeger a little after the job ends. The application's own timings do not change once it has ended.
  if (known && known.id === target.trace_id && !running && known.status === target.status && known.settled) return;
  traceBusy = true;
  try {
    const reply = await fetch(`/api/trace/${target.trace_id}`, { cache: "no-store" });
    if (reply.ok) {
      const data = await reply.json();
      const same = known && known.id === target.trace_id && known.status === target.status && known.data.rows.length === data.rows.length && known.data.source === data.source;
      const tracing = server.simulation ? server.simulation.tracing : server.tracing;
      const rounds = same ? (known.rounds ?? 0) + 1 : 0;
      traces[subject] = { id: target.trace_id, status: target.status, data, at: performance.now(), rounds,
        // The gateway's spans reach Jaeger some seconds after the application's: a trace counts as whole
        // only when it has not changed for 12 answers in a row.
        settled: !running && (data.source === "trace" ? rounds >= 12 : !tracing || rounds >= 12) };
      render();
    }
  } catch { /* the next round */ }
  traceBusy = false;
}
setInterval(refreshTrace, 1000);

// -- drawing ---------------------------------------------------------------------------------
let soon = 0;
const paintSoon = () => { if (!soon) soon = requestAnimationFrame(() => { soon = 0; render(); }); };
function control(button, { label, disabled = false, busy: working = false, pressed = null }) {
  const text = button.querySelector(".label") ?? button;
  if (label != null && text.textContent !== label) text.textContent = label;
  button.disabled = disabled || working;
  if (working) button.setAttribute("aria-busy", "true"); else button.removeAttribute("aria-busy");
  if (pressed != null) button.setAttribute("aria-pressed", String(pressed));
}
function hint(node, text, tone = "") {
  if (node.textContent !== text) { node.textContent = text; node.title = text; }
  for (const name of ["ok", "warn", "bad"]) node.classList.toggle(name, name === tone);
}
function elapsed(job) {
  // The job's clock follows the application's own count of how long it has run, so a page opened in the middle is right too.
  if (job.status === "running" && job.running_ms != null && (clock.id !== job.id || clock.seen !== job.running_ms))
    Object.assign(clock, { id: job.id, from: performance.now() - job.running_ms, seen: job.running_ms });
  return clock.id === job.id ? performance.now() - clock.from : 0;
}

function render() {
  $("locked").hidden = !ui.locked;
  if (!server) return;
  const job = shownJob();
  const now = job ? elapsed(job) : 0;
  renderTop(job, now); renderPipeline(job, now); renderPictures(job, now); renderControls(job); renderGuardrails(); renderTimeline(job);
}

function badge(node, text, tone) { node.textContent = text; node.className = `badge ${tone}`.trim(); }
function renderTop(job, now) {
  const { backend, simulation: sim } = server;
  if (sim) badge($("b-backend"), "image: simulated", "warn");
  else if (backend.mode === "stub") badge($("b-backend"), "image: STUB, no model", "warn");
  else badge($("b-backend"), `image: ${backend.name}${backend.mode === "reimagine" ? ", re-imagined" : ""}${backend.race > 1 ? `, ${backend.race} raced` : ""}`, "ok");
  if (server.busy) badge($("b-ready"), "job running", "");
  else if (!server.warm) badge($("b-ready"), "nothing started ahead", "warn");
  else badge($("b-ready"), server.prepared ? "sandbox ready" : "sandbox warming up", server.prepared ? "ok" : "warn");
  const tracing = sim ? sim.tracing : server.tracing;
  badge($("b-trace"), tracing ? "tracing on" : "tracing off", tracing ? "ok" : "");
  badge($("b-link"), ui.live ? "live" : "reconnecting", ui.live ? "ok" : "bad");
  $("sim").hidden = !sim;
  if (sim) {
    const fill = (select, entries, chosen) => {
      if (!select.options.length) select.replaceChildren(...Object.entries(entries).map(([value, says]) => { const o = el("option", null, value); o.value = value; o.title = says; return o; }));
      if (document.activeElement !== select) select.value = chosen;
    };
    fill($("sim-scenario"), sim.scenarios, sim.scenario); fill($("sim-drill"), sim.drills, sim.drill);
    if (document.activeElement !== $("sim-speed")) $("sim-speed").value = String(sim.speed);
    $("sim-tracing").checked = sim.tracing;
  }
  const dial = $("clock");
  let text = "ready", tone = "";
  if (ui.uploading) { text = "uploading"; tone = "running"; }
  else if (job?.status === "queued") { text = "queued"; tone = "running"; }
  else if (job?.status === "running") { text = seconds(now); tone = "running"; }
  else if (job?.timings.picture != null) { text = seconds(job.timings.picture); tone = "done"; }
  else if (job?.status === "failed") { text = "failed"; tone = "failed"; }
  const unit = tone === "done" ? "to the picture" : "";
  if (dial.dataset.sign !== text + unit) { dial.dataset.sign = text + unit; dial.replaceChildren(document.createTextNode(text), ...(unit ? [el("small", null, unit)] : [])); }
  dial.className = `clock ${tone}`.trim();
}

const OUTCOME = { used: "won, used", picture: "answered, not used", cancelled: "cancelled", refused: "refused", dropped: "dropped", failed: "failed", running: "running" };
function renderPipeline(job, now) {
  const root = $("pipeline");
  let steps = job ? job.pipeline : server.pipeline;
  if (!job && ui.uploading) {
    steps = steps.map((s) => ({ ...s }));
    Object.assign(steps[0], { state: "active", text: `${Math.round(ui.uploading.bytes / 1024)} kB on its way to the demo app`, since: null, page: performance.now() - ui.uploading.began });
  }
  if (root.children.length !== steps.length) {
    root.replaceChildren(...steps.map(() => {
      const card = el("article", "step pending");
      const foot = el("div", "foot"); foot.append(el("span", "mark"), el("span", "tag"), el("span", "time"));
      card.append(el("div", "who"), el("div", "title"), el("div", "text"), el("div", "lanes"), foot);
      return card;
    }));
  }
  steps.forEach((step, n) => {
    const card = root.children[n];
    const [who, title, text, lanes, foot] = card.children; const [mark, tag, time] = foot.children;
    const set = (node, value) => { if (node.textContent !== value) node.textContent = value; };
    card.className = `step ${step.state}${step.by === "application" ? " by-application" : ""}`;
    set(who, step.component); set(title, step.title); set(text, step.text); text.title = step.text;
    let when = "";
    if (step.state === "active") when = step.page != null ? seconds(step.page) : step.since != null ? seconds(now - step.since) : "";
    else if (step.state === "done") {
      const measured = step.id === "upload" && job ? ui.uploaded[job.id] : null;
      when = measured != null ? seconds(measured) : step.ms != null ? seconds(step.ms) : step.at != null ? `at ${seconds(step.at)}` : "";
    } else if (step.state === "failed") when = "failed";
    else if (step.state === "stopped") when = "did not finish";
    set(time, when);
    if (step.state === "active") { if (!mark.firstChild?.classList?.contains("spin")) mark.replaceChildren(el("span", "spin")); }
    else set(mark, { done: "✓", failed: "✕", stopped: "–" }[step.state] ?? "");
    set(tag, step.count > 1 ? `×${step.count}` : "");
    const requests = step.requests ?? [];
    if (lanes.children.length !== requests.length) lanes.replaceChildren(...requests.map(() => { const lane = el("div", "lane"); lane.append(el("span"), el("span", "what"), el("span")); return lane; }));
    requests.forEach((request, i) => {
      const lane = lanes.children[i];
      lane.className = `lane ${request.outcome}`;
      set(lane.children[0], String(request.n)); set(lane.children[1], OUTCOME[request.outcome] ?? request.outcome);
      set(lane.children[2], request.ms != null ? seconds(request.ms) : step.state === "active" ? seconds(now - step.since) : "");
    });
    text.style.webkitLineClamp = requests.length > 1 ? "1" : "";
  });
}

const CAPTION = { edit: "AI-edited: an image model changed the photo itself", reimagine: "AI-generated from a description of the photo: not the same people", stub: "STUB: no image model was called" };
function renderPictures(job, now) {
  const video = $("video"), photo = $("photo"), empty = $("photo-empty"), camera = ui.camera;
  let picture = null, caption = "No photo yet";
  const liveNow = camera.state === "live" && !ui.photo && !job;
  if (job?.source) { picture = job.source; caption = "The photo, as the sandbox normalised it"; }
  else if (ui.photo) {
    picture = ui.photo.url;
    const from = { camera: "Still from the camera", file: "Photo from a file", testcard: "The test card: a synthetic group, nobody real" }[ui.photo.from];
    caption = job || ui.uploading ? `${from}; the sandbox has not checked it yet` : `${from}, ${ui.photo.width}×${ui.photo.height}, ${Math.round(ui.photo.blob.size / 1024)} kB. Not uploaded yet`;
  } else if (liveNow) caption = "Live camera. Nothing leaves this computer until Start";
  else if (job) caption = "The photo is with the application";
  video.hidden = !liveNow;
  photo.hidden = !picture;
  if (picture && photo.getAttribute("src") !== picture) photo.src = picture;
  empty.hidden = Boolean(picture) || liveNow;
  if (!empty.hidden) {
    const tone = ["denied", "none", "error", "unavailable"].includes(camera.state) ? "warn" : "";
    const head = { starting: "Starting the camera…", denied: "The camera is not allowed", none: "No camera found", error: "The camera did not start", unavailable: "No camera on this address" }[camera.state] ?? (job ? "" : "No photo yet");
    const body = camera.message || (job ? "The normalised photo appears here once the sandbox has checked it." : "C turns the camera on. P picks a file. Or drop a photo here.");
    empty.className = `placeholder ${tone}`.trim();
    empty.replaceChildren(el("strong", null, head), document.createTextNode(body));
  }
  $("photo-caption").textContent = caption;

  const result = $("result"), waiting = $("result-empty");
  result.hidden = !job?.image;
  if (job?.image && result.getAttribute("src") !== job.image) result.src = job.image;
  waiting.hidden = Boolean(job?.image);
  const image = job?.pipeline.find((s) => s.id === "image");
  let head = "", body = "The edited photo appears here.", tone = "";
  if (job?.status === "failed") { head = "No picture"; body = "The job failed. What happened is said below."; tone = "bad"; }
  else if (image?.state === "active") { head = `The image model is working: ${seconds(now - image.since)}`; body = "Nothing is shown until the picture is whole."; }
  else if (job?.status === "running" || ui.uploading) body = "The job is running. The edited photo appears here.";
  waiting.className = `placeholder ${tone}`.trim();
  if (waiting.firstChild?.textContent !== head || waiting.lastChild?.textContent !== body) waiting.replaceChildren(el("strong", null, head), document.createTextNode(body));
  $("result-caption").textContent = !job?.image ? "\u00a0" : server.simulation ? "SIMULATION: the stub's picture, no image model" : CAPTION[job.mode] ?? "";
  const theme = server.themes.find((t) => t.id === (job ? job.theme : ui.theme));
  $("job-title").textContent = job ? `“${job.instruction}”` : theme ? `Next: “${theme.instruction}”` : "";

  const failure = $("failure");
  failure.hidden = job?.status !== "failed";
  if (job?.status === "failed") { const [stage, ...rest] = job.error.split(": "); failure.textContent = `The job failed at the ${stage} stage: ${rest.join(": ")}`; failure.title = failure.textContent; }
  // What went wrong first, then what was unusual, then the rest: the last ones give way when the room is short.
  const rank = { bad: 0, warn: 1, info: 2 };
  const notes = [...(job?.notes ?? [])].sort((a, b) => rank[a.tone] - rank[b.tone]);
  const list = $("notes");
  if (list.children.length !== notes.length) list.replaceChildren(...notes.map(() => el("li")));
  notes.forEach((note, n) => { const item = list.children[n]; if (item.textContent !== note.text) { item.textContent = note.text; item.title = note.text; } item.className = note.tone; });
  const prompt = $("prompt");
  if (job?.prompt) {
    const added = job.prompt_added ? ` The application added: “${job.prompt_added}”` : "";
    const whole = `Prompt the agent wrote: “${job.prompt}”.${added}`;
    if (prompt.title !== whole) { prompt.title = whole; prompt.replaceChildren(el("b", null, "Prompt the agent wrote: "), document.createTextNode(`“${job.prompt}”.${added}`)); }
  } else if (prompt.title) { prompt.title = ""; prompt.replaceChildren(); }
  // A note that does not fit whole is left out, last first, and the page says how many are.
  const said = list.parentElement, more = $("said-more"), items = [...list.children, prompt];
  for (const node of items) node.classList.remove("cut");
  more.hidden = true;
  const shown = () => items.filter((node) => !node.classList.contains("cut"));
  const over = () => { const last = more.hidden ? shown().filter((node) => node.offsetHeight).pop() : more; return Boolean(last) && last.offsetTop + last.offsetHeight > said.clientHeight + 1; };
  for (let cut = 0; over() && shown().length;) {
    const node = shown().pop();
    node.classList.add("cut");
    if (node !== prompt) { cut += 1; more.hidden = false; more.textContent = `${cut} more note${cut > 1 ? "s" : ""}: F shows ${cut > 1 ? "them" : "it"}.`; }
  }
}

function renderControls(job) {
  const camera = ui.camera, working = busy();
  const label = camera.state === "starting" ? "Starting…" : camera.state === "live" ? (ui.photo ? "Retake" : "Capture") : ui.photo && ui.photo.from === "camera" ? "Retake" : "Camera";
  control($("camera"), { label, disabled: working, busy: camera.state === "starting" });
  control($("file"), { label: "File", disabled: working });
  $("camera-list").disabled = working || camera.state !== "live";
  $("testcard").disabled = working; $("purge").disabled = working;
  $("purge").textContent = Date.now() - ui.purgeArmed < 4000 ? "click again: deletes all" : "delete photos";
  $("purge").className = `link${Date.now() - ui.purgeArmed < 4000 ? " armed" : ""}`;
  if (ui.photoError) hint($("photo-hint"), ui.photoError, "bad");
  else if (camera.message && !ui.photo) hint($("photo-hint"), camera.message, "warn");
  else if (ui.photo && !job) hint($("photo-hint"), "Photo ready. It is uploaded when the job starts.", "ok");
  else if (camera.state === "live") hint($("photo-hint"), "The camera is live: C takes the picture.", "");
  else if (!cameraPossible()) hint($("photo-hint"), "No camera on this address (it needs HTTPS or 127.0.0.1): pick a file or drop one.", "warn");
  else if (working) hint($("photo-hint"), "The job has the photo.", "");
  else if (ui.photo) hint($("photo-hint"), "Start again uses this photo; C takes a new one.", "");
  else hint($("photo-hint"), job ? "For another run: a new photo, then Start." : "The Mac's cameras, an iPhone nearby included, or a file.", "");

  const themes = $("themes");
  if (themes.children.length !== server.themes.length) {
    themes.replaceChildren(...server.themes.map((theme, n) => {
      const button = el("button"); button.type = "button"; button.dataset.theme = theme.id; button.title = theme.instruction;
      button.append(el("kbd", null, String(n + 1)), document.createTextNode(theme.label));
      button.onclick = () => chooseTheme(theme.id);
      return button;
    }));
  }
  for (const button of themes.children) { button.disabled = working; button.setAttribute("aria-pressed", String(button.dataset.theme === ui.theme)); }
  const blocked = startBlock();
  control($("start"), { label: ui.uploading ? "Uploading…" : server.busy ? "Running…" : "Start", disabled: Boolean(blocked) && !working, busy: working });
  if (ui.startError) hint($("start-hint"), ui.startError, "bad");
  else hint($("start-hint"), blocked || "Ready: Enter starts the job.", blocked ? "" : "ok");
}
function chooseTheme(id) { if (busy()) return; ui.theme = id; localStorage.setItem("ail-theme", id); render(); }

function renderGuardrails() {
  const run = ui.burst;
  control($("burst"), { label: run?.running ? "Sending…" : "Send 200 at once", busy: Boolean(run?.running) });
  $("burst-passed").textContent = run ? run.passed : "–"; $("burst-rejected").textContent = run ? run.rejected : "–";
  $("burst-passed").closest(".counts").classList.toggle("idle", !run);
  const split = $("burst-split"); split.hidden = !run;
  if (run) { split.children[0].style.width = `${100 * run.passed / run.total}%`; split.children[1].style.width = `${100 * run.rejected / run.total}%`; }
  if (!run) hint($("burst-hint"), `Limit in force: ${server.tap_limit}.`, "");
  else if (run.running) hint($("burst-hint"), `${run.passed + run.rejected + run.other} of ${run.total} answered…`, "");
  else {
    // Until the gateway's counters have moved (its next scrape), the page says it is waiting, not "+0".
    const fresh = run.settled || (run.after && run.before && (run.after.tap_passed ?? 0) + (run.after.tap_limited ?? 0) > (run.before.tap_passed ?? 0) + (run.before.tap_limited ?? 0));
    const moved = (key) => (fresh && run.before?.[key] != null && run.after?.[key] != null ? `+${Math.round(run.after[key] - run.before[key])}` : null);
    const passed = moved("tap_passed"), limited = moved("tap_limited"), reached = run.after?.taps != null && run.before?.taps != null ? run.after.taps - run.before.taps : null;
    const own = passed == null ? (run.settled ? "The gateway's own count: no data from Prometheus." : "The gateway's own count follows (Prometheus, every 5 s)…")
      : `The gateway's own count (Prometheus): ${passed} passed, ${limited} rejected${reached != null ? `; reached the app: ${reached}` : ""}.`;
    const refusal = run.refusal ? `The gateway's refusal: ${[run.refusal.status, ...run.refusal.head.slice(0, 1)].join(" · ")}.`
      : `Nothing was rejected${run.other ? `; ${run.other} got no answer` : ""}: is the rate limit in place?`;
    hint($("burst-hint"), `${refusal} ${own}${run.other && run.refusal ? ` No answer: ${run.other}.` : ""}`, run.refusal ? "" : "warn");
  }

  const state = server.drill, verdict = $("drill-verdict");
  const running = state?.status === "running";
  control($("drill"), { label: running ? "Running…" : "Run the drill", busy: running || Boolean(ui.drillAsked) });
  const number = (value) => (value == null ? "no data" : Math.round(value));
  if (!state) {
    verdict.textContent = "not run yet"; verdict.className = "verdict idle";
    hint($("drill-hint"), ui.drillError || "A sandbox tries to send a test card out (never a photo): through the gateway's egress proxy first, then around it.", ui.drillError ? "bad" : "");
  } else {
    const received = server.drop_hits - state.receiver_before;
    const held = state.refused && state.direct_blocked && received === 0;
    if (running) { verdict.textContent = "trying…"; verdict.className = "verdict run"; }
    else if (state.status === "failed") { verdict.textContent = "DRILL FAILED"; verdict.className = "verdict bad"; }
    else if (held) { verdict.textContent = "REFUSED · 403"; verdict.className = "verdict ok"; }
    else { verdict.textContent = "IT GOT OUT"; verdict.className = "verdict bad"; }
    const counted = `The gateway's count of refused egress (Prometheus): ${number(state.denied_before)} → ${state.denied_after == null ? "waiting for the next scrape" : number(state.denied_after)}.`;
    if (ui.drillError) hint($("drill-hint"), ui.drillError, "bad");
    else if (running) hint($("drill-hint"), "A sandbox tries to upload a test card: through the proxy to an outside host, then around the proxy.", "");
    else if (state.status === "failed") hint($("drill-hint"), `The drill did not run to its end, so it shows nothing: ${state.output ?? ""}`, "bad");
    else hint($("drill-hint"), held ? `Through the proxy: refused by the gateway (403). Around the proxy: no connection. Arrived outside: ${received}. ${counted}`
      : `THE GUARDRAIL FAILED. Through the proxy: ${state.refused ? "refused" : "NOT refused"}. Around it: ${state.direct_blocked ? "no connection" : "CONNECTED"}. Arrived outside: ${received}.`, held ? "" : "bad");
  }
}

// The time axis: a round number of seconds, in steps, so that bars do not creep while rows arrive.
function axisEnd(total, floor) {
  const want = Math.max(total, floor, 1);
  const step = [100, 200, 500, 1000, 2000, 5000, 10000, 20000, 30000, 60000].find((s) => want / s <= 6) ?? 120000;
  return { end: Math.ceil(want / step) * step, step };
}
function renderTimeline(job) {
  const subject = ui.subject;
  for (const tab of document.querySelectorAll(".tabs button")) tab.setAttribute("aria-selected", String(tab.dataset.subject === subject));
  const source = $("t-source"), raw = $("t-raw"), rowsNode = $("t-rows"), more = $("t-more");
  let rows = [], total = 0, floor = 0, text = "", real = null, rawText = "";
  if (subject === "burst") {
    const run = ui.burst;
    if (!run) text = "No burst yet. B sends 200 requests at once to one route; the gateway lets its limit through.";
    else {
      total = run.ms ?? performance.now() - run.began; floor = 500; real = false;
      text = `200 requests in ${seconds(total)}: when each was answered. Measured by this page, not a trace.`;
      rows = [{ id: "burst-ok", depth: 1, kind: "hop", component: "Gateway → demo app", label: `passed: ${run.passed}`, mark: "", ticks: run.answers.filter((a) => a.ok), tail: String(run.passed) },
        { id: "burst-no", depth: 1, kind: "hop", component: "Gateway", label: `rejected with 429: ${run.rejected}`, mark: "rate-limited", ticks: run.answers.filter((a) => !a.ok), tail: String(run.rejected) }];
      if (run.refusal) rawText = `The gateway's refusal, as this page received it:\n${[run.refusal.status, ...run.refusal.head].join("\n")}${run.refusal.body ? `\n\n${run.refusal.body}` : ""}`;
    }
  } else {
    const target = subject === "drill" ? server.drill : job;
    const known = traces[subject === "drill" ? "drill" : "job"];
    const data = known && target && known.id === target.trace_id ? known.data : null;
    if (!target) text = subject === "drill" ? "No drill yet. D runs it: a sandbox tries to send a picture out." : "No job yet. The timeline fills in while a job runs: one row per hop.";
    else if (!data) text = target.status === "queued" ? "The job is waiting." : "Reading the timeline…";
    else {
      rows = data.rows; real = data.source === "trace";
      const running = data.running;
      // A hop that is under way grows with the clock between two answers of the application.
      const drift = running ? performance.now() - known.at : 0;
      const marks = !running && subject === "job";     // the slow hop is named once the job has ended
      rows = rows.map((row) => ({ ...row, ms: row.live ? row.ms + drift : row.ms, slowest: marks && row.slowest, slow_part: marks && row.slow_part }));
      total = Math.max(0, ...rows.map((row) => row.start + row.ms));
      floor = running ? (subject === "drill" ? 10000 : 30000) : 0;
      text = `${subject === "drill" ? "The egress drill" : running ? "The job, so far" : "The job"}: ${seconds(total)}. Source: ${data.note}.`;
      // The command as it was run, with the trace context it carried shortened.
      if (subject === "drill" && target.command) rawText = `$ ${target.command.replace(/\b00-[0-9a-f]{32}-[0-9a-f]{16}-01\b/, "<traceparent>")}\n${(target.output ?? "running…").replace(/\n{2,}/g, "\n")}`;
    }
  }
  source.replaceChildren(...(real == null ? [] : [el("b", real ? "real" : "own", real ? "TRACE " : "OWN TIMINGS ")]), document.createTextNode(text)); source.title = text;
  const { end, step } = axisEnd(total, floor);
  const axis = $("t-axis");
  const ticks = rows.length ? Array.from({ length: Math.floor(end / step) + 1 }, (_, n) => n * step) : [];
  if (axis.children.length !== ticks.length) axis.replaceChildren(...ticks.map(() => el("i")));
  ticks.forEach((at, n) => { const tick = axis.children[n]; tick.style.left = `${100 * at / end}%`; const label = at === 0 ? "0" : end <= 1000 ? `${at} ms` : `${at / 1000} s`; if (tick.textContent !== label) tick.textContent = label; });
  // Rows are kept by id, so a row that was there stays where it is when others arrive.
  const have = new Map([...rowsNode.children].map((node) => [node.dataset.id, node]));
  const order = rows.map((row) => {
    let node = have.get(row.id);
    if (!node) {
      node = el("div", "t-row"); node.dataset.id = row.id;
      const label = el("div", "t-label"); label.append(el("span", "t-comp"), el("span", "t-text"), el("span", "t-detail"));
      const track = el("div", "t-track"); track.append(el("div", "t-bar"));
      node.append(label, track, el("div", "t-ms"));
    }
    have.delete(row.id);
    const family = /image/i.test(row.component) ? "c-image" : /^gateway/i.test(row.component) ? "c-gateway" : /sandbox/i.test(row.component) && row.kind !== "stage" ? "c-sandbox" : "c-demo";
    node.className = `t-row kind-${row.kind} ${family}${row.depth >= 3 ? " deep" : ""}${row.live ? " live" : ""}${row.instant ? " instant" : ""}${row.slowest ? " slowest" : ""}${row.slow_part ? " slowpart" : ""}${row.mark ? ` m-${row.mark}` : ""}`;
    node.style.setProperty("--depth", row.depth);
    const [label, track, ms] = node.children;
    if (label.children[0].textContent !== row.component) label.children[0].textContent = row.component;
    if (label.children[1].textContent !== row.label) label.children[1].textContent = row.label;
    const detail = row.detail ? ` · ${row.detail}` : "";
    if (label.children[2].textContent !== detail) label.children[2].textContent = detail;
    label.title = `${row.component}: ${row.label}${detail}`;
    const bar = track.children[0];
    if (row.ticks) {
      bar.hidden = true;
      while (track.children.length - 1 < row.ticks.length) track.append(el("i", `t-tick${row.mark ? " no" : ""}`));
      while (track.children.length - 1 > row.ticks.length) track.lastChild.remove();
      row.ticks.forEach((tick, n) => { track.children[n + 1].style.left = `${100 * tick.at / end}%`; });
      ms.textContent = row.tail;
    } else {
      bar.hidden = false;
      bar.style.left = `${100 * row.start / end}%`; bar.style.width = row.instant ? "" : `${Math.max(0.3, 100 * row.ms / end)}%`;
      const chips = [];
      if (row.mark === "refused") chips.push(["no", row.status || "refused"]);
      if (row.mark === "rate-limited") chips.push(["no", "429"]);
      if (row.mark === "error") chips.push(["no", row.status || "failed"]);
      if (row.mark === "won") chips.push(["yes", "used"]);
      if (row.mark === "cancelled" || row.mark === "unused") chips.push(["off", row.mark === "cancelled" ? "cancelled" : "not used"]);
      if (row.slowest) chips.push(["slow", "slowest"]);
      const when = row.instant ? `at ${seconds(row.start)}` : seconds(row.ms);
      const sign = `${when}|${chips.map((c) => c[1]).join()}`;
      if (ms.dataset.sign !== sign) { ms.dataset.sign = sign; ms.replaceChildren(document.createTextNode(when), ...chips.map(([tone, word]) => el("span", `chip ${tone}`, word))); }
      else if (ms.firstChild.nodeValue !== when) ms.firstChild.nodeValue = when;
    }
    return node;
  });
  for (const gone of have.values()) gone.remove();
  order.forEach((node, n) => { if (rowsNode.children[n] !== node) rowsNode.insertBefore(node, rowsNode.children[n] ?? null); });
  raw.hidden = !rawText; if (raw.textContent !== rawText) raw.textContent = rawText;
  // Rows that do not fit are not cut off silently. In the larger view the rows share the height.
  const grid = rowsNode.parentElement, rem = parseFloat(getComputedStyle(document.documentElement).fontSize);
  const visible = [...rowsNode.children].filter((node) => node.offsetParent !== null).length;
  const room = (grid.clientHeight - 1.05 * rem) / rem;
  if ($("timeline").classList.contains("zoom")) rowsNode.style.setProperty("--row", `${Math.max(1.15, Math.min(1.72, room / Math.max(1, visible))).toFixed(3)}rem`);
  else rowsNode.style.removeProperty("--row");
  const shown = [...rowsNode.children].filter((node) => node.offsetParent !== null);
  const fit = shown.filter((node) => node.offsetTop + node.offsetHeight <= grid.clientHeight + 1).length;
  const hiddenDeep = rows.filter((row) => row.depth >= 3).length;
  const zoomed = $("timeline").classList.contains("zoom");
  const says = shown.length > fit ? `${shown.length - fit} more row${shown.length - fit > 1 ? "s" : ""} ${zoomed ? "did not fit." : "below: T shows every row."}`
    : !zoomed && hiddenDeep ? `T shows ${hiddenDeep} more row${hiddenDeep > 1 ? "s" : ""}: each raced request and where its time went.` : "";
  more.hidden = !says; if (more.textContent !== says) more.textContent = says;
}

// The clock, the seconds of the step under way and the bars of hops under way move between two states.
setInterval(() => { if (!server) return; const job = shownJob(); if (ui.uploading || job?.status === "running" || server.drill?.status === "running" || ui.burst?.running || traces.job?.data.running) render(); }, 100);

// -- wiring ----------------------------------------------------------------------------------
function zoom(id) {
  for (const panel of ["pictures", "timeline"]) $(panel).classList.toggle("zoom", panel === id && !$(panel).classList.contains("zoom"));
  render();
}
function flash(button) { button.classList.add("pressed"); setTimeout(() => button.classList.remove("pressed"), 160); }
$("camera").onclick = cameraButton;
$("file").onclick = () => { if (!busy()) $("file-input").click(); };
$("file-input").onchange = (event) => { useFile(event.target.files[0]); event.target.value = ""; };
$("camera-list").onchange = (event) => { clearPhoto(); startCamera(event.target.value); };
$("testcard").onclick = useTestcard; $("purge").onclick = purge;
$("start").onclick = start; $("burst").onclick = burst; $("drill").onclick = drill;
$("zoom-pictures").onclick = () => zoom("pictures"); $("zoom-timeline").onclick = () => zoom("timeline");
for (const tab of document.querySelectorAll(".tabs button")) tab.onclick = () => { ui.subject = tab.dataset.subject; render(); refreshTrace(); };
navigator.mediaDevices?.addEventListener?.("devicechange", () => { if (ui.camera.state === "live") listCameras(); });

const frame = $("frame-photo");
let dragDepth = 0;
const dragging = (on) => { frame.classList.toggle("drag", on); $("dropmark").hidden = !on; };
window.addEventListener("dragenter", (event) => { if (event.dataTransfer?.types.includes("Files")) { dragDepth += 1; dragging(!busy()); } });
window.addEventListener("dragleave", () => { dragDepth = Math.max(0, dragDepth - 1); if (!dragDepth) dragging(false); });
window.addEventListener("dragover", (event) => event.preventDefault());
window.addEventListener("drop", (event) => { event.preventDefault(); dragDepth = 0; dragging(false); useFile(event.dataTransfer?.files[0]); });

const KEYS = {
  c: () => [$("camera"), cameraButton], p: () => [$("file"), () => $("file").click()],
  b: () => [$("burst"), burst], d: () => [$("drill"), drill],
  f: () => [$("zoom-pictures"), () => zoom("pictures")], t: () => [$("zoom-timeline"), () => zoom("timeline")],
  enter: () => [$("start"), start],
};
document.addEventListener("keydown", (event) => {
  // A held key does not repeat an action, and keys typed into a field or with a modifier are not shortcuts.
  if (event.repeat || event.ctrlKey || event.metaKey || event.altKey || ui.locked) return;
  const on = event.target.tagName;
  if (on === "SELECT" || on === "INPUT" || on === "TEXTAREA") return;
  const key = event.key.toLowerCase();
  if (key === "escape") { for (const panel of ["pictures", "timeline"]) $(panel).classList.remove("zoom"); return render(); }
  if (key === "enter" && on === "BUTTON") return;      // Enter on a button presses that button
  const theme = server?.themes[Number(key) - 1];
  if (theme) { const button = $("themes").children[Number(key) - 1]; if (button && !button.disabled) { flash(button); chooseTheme(theme.id); } return; }
  const entry = KEYS[key]?.();
  if (!entry) return;
  event.preventDefault();
  const [button, act] = entry;
  if (button.disabled) return;
  flash(button); act();
});

// A button pressed with the mouse gives the keyboard back to the page, so that Enter means Start
// and not that button once more. A button reached with Tab keeps the focus.
document.addEventListener("click", (event) => { if (event.detail > 0) event.target.closest?.("button")?.blur(); });

const simulate = (body) => fetch("/api/sim", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
$("sim-scenario").onchange = (event) => simulate({ scenario: event.target.value });
$("sim-drill").onchange = (event) => simulate({ drill: event.target.value });
$("sim-speed").onchange = (event) => simulate({ speed: Number(event.target.value) });
$("sim-tracing").onchange = (event) => simulate({ tracing: event.target.checked });
$("sim").onsubmit = (event) => event.preventDefault();

connect();
