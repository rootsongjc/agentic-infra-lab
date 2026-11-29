// Shared by the phone page and the big screen: one WebSocket, the latest state, reconnects.
export function connect(onState) {
  let delay = 500, live = false;
  // The state also comes over plain HTTP: once at load, and every 2 s while the socket is
  // down, so a network that drops or blocks WebSockets still shows a current screen.
  const poll = async () => { try { const r = await fetch("/api/state"); if (r.ok) onState(await r.json()); } catch { /* next round */ } };
  poll();
  setInterval(() => { if (!live) poll(); }, 2000);
  const open = () => {
    const ws = new WebSocket(`${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/ws`);
    ws.onopen = () => { delay = 500; live = true; };
    ws.onmessage = (event) => onState(JSON.parse(event.data));
    ws.onclose = () => { live = false; setTimeout(open, delay); delay = Math.min(delay * 2, 5000); };
  };
  open();
}
export const post = (path, body) => fetch(path, body instanceof FormData ? { method: "POST", body }
  : { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body ?? {}) });
export const STAGES = { sandbox: "Sandbox (gVisor) created, photo placed in it", agent: "Agent at work", collect: "Result collected, sandbox deleted" };
export const TOOLS = { sandbox_command_run: "agent → sandbox", image_edit_image: "agent → image model", reminder: "demo application", application: "demo application",
  "application: sandbox": "application → sandbox (not the agent)", "application: image tool": "application → image model (not the agent)" };
// What ran a job's steps, in the words the screen uses.
export const MODES = { loop: "", decide: "Hybrid: the agent wrote the prompt and made the image call; the application ran the two sandbox steps.",
  script: "SCRIPT: no agent and no model took part. The application ran the three steps itself." };
export const seconds = (ms) => `${(ms / 1000).toFixed(1)} s`;
export const el = (tag, text, cls) => { const node = document.createElement(tag); if (text != null) node.textContent = text; if (cls) node.className = cls; return node; };
// Scale a photo to at most 1536 px and re-encode it: a smaller upload, and no EXIF (no GPS position).
export async function shrink(file, max = 1536) {
  const bitmap = await createImageBitmap(file, { imageOrientation: "from-image" });
  const scale = Math.min(1, max / Math.max(bitmap.width, bitmap.height));
  const canvas = document.createElement("canvas");
  canvas.width = Math.round(bitmap.width * scale); canvas.height = Math.round(bitmap.height * scale);
  canvas.getContext("2d").drawImage(bitmap, 0, 0, canvas.width, canvas.height);
  return new Promise((resolve) => canvas.toBlob(resolve, "image/jpeg", 0.85));
}
