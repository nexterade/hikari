"use strict";
const $ = (id) => document.getElementById(id);
const params = new URLSearchParams(location.search);
let project = params.get("path") || localStorage.getItem("hk.path") || "~";
let cwd = project, entries = [], openFile = null, dirty = false, buttons = [], busy = false;
history.replaceState(null, "", "/");  // the token now lives in an HttpOnly cookie

function el(tag, text, cls) {  // textContent only: file names and git output are untrusted
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}
async function api(path, body) {
  const options = body ? {method: "POST", headers: {"X-Hikari": "1"}, body: JSON.stringify(body)} : {};
  const response = await fetch(path, options);
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || response.statusText);
  return data;
}
const query = (o) => new URLSearchParams(o).toString();
function log(text) { $("out").textContent = text; $("console").classList.add("open"); $("out").scrollTop = 0; }
const guard = (fn) => async (...args) => { try { await fn(...args); } catch (error) { log("✗ " + error.message); } };

function ask(question, value) {  // value === undefined: yes/no, else text input
  return new Promise((resolve) => {
    const box = $("ask"), input = $("answer");
    $("question").textContent = question;
    input.hidden = value === undefined;
    input.value = value || "";
    box.returnValue = "no";
    box.onclose = () => resolve(box.returnValue === "ok" ? (value === undefined ? true : input.value) : null);
    box.showModal();
  });
}

function item(name, onOpen, extra = []) {
  const row = el("div", undefined, "item");
  const main = el("button", name, "name");
  if (onOpen) main.onclick = guard(onOpen);
  row.append(main, ...extra.map(([label, fn]) => { const b = el("button", label); b.onclick = guard(fn); return b; }));
  return row;
}
function fill(id, rows, empty) { $(id).replaceChildren(...(rows.length ? rows : [el("div", empty, "dim")])); }

function show(tab) {
  for (const section of document.querySelectorAll("main > section")) section.hidden = section.id !== tab;
  for (const b of document.querySelectorAll("nav button")) b.classList.toggle("on", b.dataset.tab === tab);
}

async function refresh() {
  const state = await api("/api/state?" + query({path: project}));
  project = state.path;
  localStorage.setItem("hk.path", project);
  $("where").textContent = `${state.name}:${state.git ? state.branch : "local"} $ ${project}`;
  const labels = {status: "status", last_update: "last update", last_file: "last file", changed: "files changed", size: "size", release: "latest release"};
  const rows = Object.entries(labels).filter(([k]) => state.info[k]).map(([k, label]) => el("div", `${label.padEnd(15)} ${state.info[k]}`));
  if (state.version) rows.push(el("div", `${"version".padEnd(15)} ${state.version}`));
  if (state.remote) rows.push(el("div", `${"remote".padEnd(15)} ${state.remote}`, "dim"));
  fill("info", rows, "no information");
  fill("changes", state.changes.map((c) => item(`${c.icon} ${c.path}`, () => edit(state.path + "/" + c.path, false))), state.git ? "✓ clean" : "not a git repository");
  const open = (path) => async () => { project = path; cwd = path; await refresh(); };
  const list = state.projects.map((p) => item(p, open(p), [["×", async () => { await api("/api/project", {path: p, remove: true}); await refresh(); }]]));
  if (!state.projects.includes(state.path)) list.push(item("+ save current folder", async () => { await api("/api/project", {path: project}); await refresh(); }));
  fill("projects", list, "no saved folders");
}

async function browse(path) {
  const data = await api("/api/list?" + query({path, root: $("root").checked ? "1" : "0"}));
  cwd = data.path; entries = data.entries;
  $("cwd").textContent = (data.root ? "# " : "$ ") + cwd;
  draw();
}
function draw() {
  const needle = $("filter").value.toLowerCase(), root = $("root").checked;
  const join = (name) => cwd.replace(/\/$/, "") + "/" + name;
  fill("list", entries.filter((e) => e.name.toLowerCase().includes(needle)).map((e) => {
    const path = join(e.name);
    const actions = root ? [] : [
      ["mv", async () => { const name = await ask("Rename to:", e.name); if (name) { await api("/api/fs", {op: "rename", path, name}); await browse(cwd); } }],
      ["rm", async () => { if (await ask(`Move to HIKARI trash?\n${path}`)) { log("Trashed to " + (await api("/api/fs", {op: "trash", path})).path); await browse(cwd); } }],
    ];
    return item(e.dir ? `▸ ${e.name}/` : `  ${e.name}`, () => (e.dir ? browse(path) : edit(path, root)), actions);
  }), "empty folder");
}

async function edit(path, root) {
  if (dirty && !(await ask("Discard unsaved changes?"))) return;
  openFile = await api("/api/file?" + query({path, root: root ? "1" : "0"}));
  dirty = false;
  $("text").value = openFile.content;
  $("filename").textContent = (openFile.root ? "# " : "") + openFile.path;
  numbers();
  show("editor");
}
function numbers() {
  const count = $("text").value.split("\n").length;
  $("nums").textContent = Array.from({length: count}, (_, i) => i + 1).join("\n");
}

async function run(name, value = "") {
  if (busy) return;
  busy = true;
  log(`$ ${name} ${value}\n… running`);
  try {
    const result = await api("/api/command", {path: project, name, value});
    log(`$ ${name} ${value}\n${result.ok ? "✓" : "✗ failed"}\n${result.output}`);
    await refresh();
  } finally { busy = false; }
}

const GROUPS = {
  daily: [["status"], ["pull"], ["commit", "Commit message (blank = automatic):"], ["push"], ["sync"], ["fetch"]],
  inspect: [["scan"], ["diff"], ["log"], ["branches"], ["tags"], ["releases"]],
  careful: [["init"], ["switch", "Branch to switch to:"], ["release", "Version to release (v1.2.3):"], ["force-sync"]],
};
const CONFIRM = {sync: "Commit everything, merge remote commits and push?", init: "Create a local Git repository here?",
  push: "Push commits to origin?", "force-sync": "DANGER: reset this branch to origin and remove untracked files?\nA backup (ref + stash) is kept."};
for (const [group, commands] of Object.entries(GROUPS)) {
  for (const [name, prompt] of commands) {
    const b = el("button", name, name === "force-sync" ? "danger" : "");
    b.onclick = guard(async () => {
      let value = "";
      if (prompt) { value = await ask(prompt, ""); if (value === null) return; }
      if (name === "release" && !(await ask(`Tag ${value} and publish a GitHub Release?`))) return;
      if (CONFIRM[name] && !(await ask(CONFIRM[name]))) return;
      await run(name, value);
    });
    $(group).append(b);
  }
}

function drawButtons() {
  fill("mine", buttons.map((spec) => {
    const b = el("button", spec.label);
    b.onclick = guard(async () => {
      if (!(await ask(`Run in ${project}:\n${spec.cmd}`))) return;
      log(`$ ${spec.cmd}\n… running`);
      const result = await api("/api/run-button", {path: project, label: spec.label});
      log(`$ ${spec.cmd}\n${result.ok ? "✓" : "✗ failed"}\n${result.output}`);
      await refresh();
    });
    return b;
  }), "none yet");
}

async function loadActions() {
  fill("runs", [], "loading…"); fill("workflows", [], "loading…");
  let data;
  try { data = await api("/api/actions?" + query({path: project})); }
  catch (error) { fill("runs", [], error.message); fill("workflows", [], "—"); return; }
  fill("workflows", data.workflows.map((w) => item(`${w.name}  (${w.path})`, null, [["run", async () => { if (await ask(`Run ${w.name} on the current branch?`)) await run("workflow-run", String(w.id)); }]])), "no workflows");
  fill("runs", data.runs.map((r) => item(r.line, () => run("run-log", String(r.id)), [
    ["rerun", async () => { if (await ask("Re-run this run?")) await run("run-rerun", String(r.id)); }],
    ["stop", async () => { if (await ask("Cancel this run?")) await run("run-cancel", String(r.id)); }],
  ])), "no runs");
}

for (const b of document.querySelectorAll("nav button")) b.onclick = guard(async () => {
  show(b.dataset.tab);
  if (b.dataset.tab === "home") await refresh();
  if (b.dataset.tab === "files") await browse(cwd);
  if (b.dataset.tab === "actions") await loadActions();
});
document.querySelector('[data-fs="up"]').onclick = guard(() => browse(cwd + "/.."));
document.querySelector('[data-fs="use"]').onclick = guard(async () => { project = cwd; await refresh(); show("home"); });
for (const op of ["newfile", "mkdir"]) document.querySelector(`[data-fs="${op}"]`).onclick = guard(async () => {
  if ($("root").checked) throw new Error("Root mode can only view and edit existing files.");
  const name = await ask(op === "mkdir" ? "New folder name:" : "New file name:", "");
  if (name) { await api("/api/fs", {op, path: cwd, name}); await browse(cwd); }
});
$("root").onchange = guard(async () => { try { await browse(cwd); } catch (error) { $("root").checked = false; throw error; } });
$("filter").oninput = draw;
$("text").oninput = () => { dirty = true; numbers(); };
$("text").onscroll = () => { $("nums").scrollTop = $("text").scrollTop; };
$("save").onclick = guard(async () => {
  if (!openFile) return;
  if (openFile.root && !(await ask(`Overwrite as root?\n${openFile.path}\nThe old version is kept as .hv.bak`))) return;
  const result = await api("/api/save", {path: openFile.path, content: $("text").value, mtime: openFile.mtime, root: openFile.root});
  openFile.mtime = result.mtime; dirty = false; log("✓ saved " + result.path);
});
$("find").onclick = guard(async () => {
  const needle = await ask("Find:", "");
  if (!needle) return;
  const box = $("text"), text = box.value.toLowerCase();
  let at = text.indexOf(needle.toLowerCase(), box.selectionEnd);
  if (at < 0) at = text.indexOf(needle.toLowerCase());
  if (at < 0) return log("not found: " + needle);
  box.focus(); box.setSelectionRange(at, at + needle.length);
  box.scrollTop = Math.max(0, (box.value.slice(0, at).split("\n").length - 4) * 19.5);
});
$("close").onclick = guard(async () => {
  if (dirty && !(await ask("Discard unsaved changes?"))) return;
  dirty = false; openFile = null; show("files"); await browse(cwd);
});
$("addbtn").onclick = guard(async () => {
  const label = await ask("Button name:", "");
  if (!label) return;
  const cmd = await ask("Shell command (runs in the project folder):", "");
  if (cmd) { buttons = (await api("/api/button", {label, cmd})).buttons; drawButtons(); }
});
$("delbtn").onclick = guard(async () => {
  const label = await ask("Remove which button?", "");
  if (label) { buttons = (await api("/api/button", {label, cmd: ""})).buttons; drawButtons(); }
});
$("reload").onclick = guard(loadActions);
$("hide").onclick = () => $("console").classList.remove("open");
$("theme").value = localStorage.getItem("hk.theme") || "green";
$("theme").onchange = () => { document.documentElement.dataset.theme = $("theme").value; localStorage.setItem("hk.theme", $("theme").value); };
document.documentElement.dataset.theme = $("theme").value;
window.addEventListener("beforeunload", (event) => { if (dirty) event.preventDefault(); });

function buzz() {  // the app vibrates natively; a plain browser uses navigator.vibrate
  const ms = Number($("vib").value);
  if (!ms) return;
  try {
    if (window.hikariHaptics) window.hikariHaptics.pulse(ms);
    else if (navigator.vibrate) navigator.vibrate(ms);
  } catch (error) { /* no vibrator */ }
}
$("vib").value = localStorage.getItem("hk.vib") || "25";
$("vib").onchange = () => { localStorage.setItem("hk.vib", $("vib").value); buzz(); };
document.addEventListener("click", (event) => { if (event.target.closest("button, input[type=checkbox]")) buzz(); }, true);

show("home");
guard(async () => { await refresh(); buttons = (await api("/api/buttons")).buttons; drawButtons(); })();
