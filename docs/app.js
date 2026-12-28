"use strict";

const $ = (id) => document.getElementById(id);
function el(tag, attributes = {}, ...children) {
  const node = document.createElement(tag);
  for (const [name, value] of Object.entries(attributes)) {
    if (value === null || value === undefined) continue;
    if (name.startsWith("on")) node.addEventListener(name.slice(2), value); else node.setAttribute(name, value);
  }
  node.append(...children.filter((c) => c !== null && c !== undefined));
  return node;
}

let meeting = null;

function openMeeting(title, transcript, video = "", sample = false) {
  const lines = readTranscript(transcript);
  meeting = { title, lines, notes: findNotes(lines), video, done: new Set(), sample };
  $("title").textContent = title;
  const speakers = new Set(lines.map((l) => l.speaker).filter(Boolean));
  $("about").textContent = [sample ? "An invented meeting to try." : null, `${lines.length} ${lines.length === 1 ? "line" : "lines"}`
    + (speakers.size ? `, ${speakers.size} ${speakers.size === 1 ? "speaker" : "speakers"}.` : ".")].filter(Boolean).join(" ");
  $("chat").replaceChildren();
  drawNotes();
  drawLines();
  drawTries();
  prepareMeaning();
}

/* ---------- Moments ---------- */
let returnTo = null;
function moment(line) {
  return el("button", { type: "button", class: "moment", "aria-label": `Go to ${sourceOf(line)} in the transcript`,
    onclick: (event) => { returnTo = event.currentTarget; mark([line]); jump(line); } }, sourceOf(line));
}
function mark(lines) {
  document.querySelectorAll("#lines .on").forEach((li) => li.classList.remove("on"));
  lines.forEach((line) => $(`line-${line.number}`).classList.add("on"));
}
function jump(line) {
  const target = $(`line-${line.number}`);
  const list = $("lines");
  if (list.scrollHeight > list.clientHeight + 4) {
    list.scrollTop = target.offsetTop - list.offsetTop - list.clientHeight / 3;
  } else {
    target.scrollIntoView({ block: "center" });
    $("back").hidden = false;
  }
  target.focus({ preventScroll: true });
}
$("back").addEventListener("click", () => {
  $("back").hidden = true;
  if (returnTo?.isConnected) { returnTo.scrollIntoView({ block: "center" }); returnTo.focus({ preventScroll: true }); }
});

function drawLines() {
  $("lines").replaceChildren(...meeting.lines.map((line) => {
    const link = videoLink(meeting.video, line.start);
    return el("li", { id: `line-${line.number}`, tabindex: "-1" },
      link ? el("a", { href: link, target: "_blank", rel: "noopener", "aria-label": `Play from ${sourceOf(line)}` }, sourceOf(line)) : el("span", { class: "time" }, line.start === null ? String(line.number) : stamp(line.start)),
      el("p", {}, line.speaker ? el("strong", {}, `${line.speaker} `) : null, line.text));
  }));
}

/* ---------- Notes ---------- */
function drawNotes() {
  const { notes, lines, done } = meeting;
  const none = (text) => el("li", { class: "none" }, text);
  $("actions").replaceChildren(...notes.actions.map((note, i) => {
    const box = el("input", { type: "checkbox", id: `action-${i}`, onchange: () => { if (box.checked) done.add(i); else done.delete(i); } });
    return el("li", {}, box, el("div", {}, el("label", { for: `action-${i}` }, note.text),
      el("p", {}, [note.owner || "No owner named", note.due ? `due ${note.due}` : "no date"].join(", "))), moment(lines[note.line - 1]));
  }), ...(notes.actions.length ? [] : [none("No action items found.")]));
  for (const [kind, text] of [["decisions", "No decisions found."], ["questions", "No open questions found."]]) {
    $(kind).replaceChildren(...notes[kind].map((note) => el("li", {}, el("div", {}, note.text), moment(lines[note.line - 1]))),
      ...(notes[kind].length ? [] : [none(text)]));
  }
}

/* ---------- Questions ---------- */
function drawTries() {
  const owner = meeting.notes.actions.find((n) => n.owner)?.owner;
  const tries = meeting.sample ? ["When is the launch?", "What does Ines need to do?", "What did we decide?", "What about the old site?"]
    : [owner ? `What does ${owner} need to do?` : "What are the action items?", "What did we decide?", "What is still undecided?"];
  $("tries").replaceChildren(...tries.map((text) => el("button", { type: "button", onclick: () => ask(text) }, text)));
}
const HEADS = { actions: "action item", decisions: "decision", questions: "open question", passages: "matching passage" };
async function ask(question) {
  const current = meeting, { lines, notes } = current;
  const meaning = current.vectors && $("meaning").checked ? [current.vectors, (await model.embed([question]))[0]] : null;
  if (current !== meeting) return;
  const answer = reply(question, lines, notes, meaning);
  const count = answer.notes.length || answer.lines.length;
  const body = el("div", { class: "answer" });
  if (!count) {
    body.append(el("p", {}, answer.kind === "none" ? meaning ? "Nothing in the transcript is close to that question."
      : "Nothing in the transcript matches those words. Try a name or term people used in the meeting, or turn on search by meaning."
      : `No ${HEADS[answer.kind]}s were found.`));
  } else {
    body.append(el("p", {}, `${count} ${HEADS[answer.kind]}${count === 1 ? "" : "s"}`));
    const quote = (line, text, who) => el("li", {}, moment(line), el("blockquote", {}, who ? el("strong", {}, `${who}: `) : null, text));
    body.append(el("ul", {}, ...(answer.notes.length
      ? answer.notes.map((n) => quote(lines[n.line - 1], n.text, answer.kind === "actions" ? n.owner : null))
      : answer.lines.map((line) => quote(line, line.text, line.speaker)))));
  }
  $("chat").append(el("li", {}, el("p", { class: "asked" }, question), body));
  if (answer.lines.length) mark(answer.lines);
  $("chat").lastElementChild.scrollIntoView({ block: "nearest" });
}
$("ask").addEventListener("submit", (event) => {
  event.preventDefault();
  const question = $("question").value.trim();
  if (!question) return;
  $("question").value = "";
  ask(question);
});

/* ---------- Search by meaning ---------- */
const OFFER = "Finds lines that say the same thing in other words. A small AI model downloads once (about 38 MB) and runs in this browser, so nothing is sent.";
let model = null;
const say = (text) => { $("meaning-note").textContent = text; };
async function prepareMeaning() {
  if (!$("meaning").checked) { say(OFFER); return; }
  const current = meeting, wanted = () => current === meeting && $("meaning").checked;
  if (current.vectors) { say("On for this meeting."); return; }
  try {
    say("Downloading the model.");
    const loaded = await import("./search.mjs");
    await loaded.load((share) => { if (wanted()) say(`Downloading the model, ${Math.round(share * 100)}%.`); });
    model = loaded;
    if (!wanted()) return;
    const read = current.lines.filter(worthReading), blank = new Array(384).fill(0);
    const vectors = await model.embed(read.map((line) => (line.speaker ? `${line.speaker}: ${line.text}` : line.text)),
      (share) => { if (wanted()) say(`Reading the meeting, ${Math.round(share * 100)}%. You can ask already, by words only.`); });
    current.vectors = current.lines.map((line) => (worthReading(line) ? vectors[read.indexOf(line)] : blank));
    if (wanted()) say("On for this meeting.");
  } catch {
    if (!wanted()) return;
    $("meaning").checked = false;
    say(location.protocol === "file:" ? "Search by meaning needs the live page, because browsers block it in a file opened from disk."
      : "The model could not be loaded here, so questions still search by words.");
  }
}
$("meaning").addEventListener("change", prepareMeaning);

/* ---------- Save ---------- */
function save(name, text, type) {
  const url = URL.createObjectURL(new Blob([text], { type }));
  el("a", { href: url, download: name }).click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
const now = new Date();
$("date").value = `${now.getFullYear()}-${two(now.getMonth() + 1)}-${two(now.getDate())}`;
$("save-md").addEventListener("click", () => save("meeting-notes.md", toMarkdown(meeting.title, meeting.notes, meeting.lines, meeting.done), "text/markdown"));
$("save-ics").addEventListener("click", () => {
  if (!$("date").reportValidity()) return;
  const open = meeting.notes.actions.filter((_, i) => !meeting.done.has(i));
  const { text, count } = toCalendar(meeting.title, open, $("date").value);
  const missing = open.length - count;
  $("save-note").textContent = count ? `${count} ${count === 1 ? "date" : "dates"} saved, worked out from the meeting date.${missing ? ` ${missing} left out because no clear date was named.` : ""}`
    : "No unfinished action item names a clear date.";
  if (count) save("meeting-due-dates.ics", text, "text/calendar");
});

/* ---------- Load ---------- */
$("open-load").addEventListener("click", () => { $("load-error").textContent = ""; $("load").showModal(); });
$("cancel").addEventListener("click", () => $("load").close());
$("sample").addEventListener("click", () => { openMeeting(SAMPLE.title, SAMPLE.transcript, "", true); $("load").close(); });
$("file").addEventListener("change", async () => {
  const file = $("file").files[0];
  if (!file) return;
  if (file.size > MAX_CHARS * 4) { $("load-error").textContent = "That file is too large."; return; }
  $("text").value = await file.text();
  if (!$("new-title").value) $("new-title").value = file.name.replace(/\.[^.]+$/, "");
});
$("load-form").addEventListener("submit", (event) => {
  event.preventDefault();
  const video = $("video").value.trim();
  if (video && !videoLink(video, 0)) { $("load-error").textContent = "Use a full YouTube link, or leave it empty."; return; }
  try {
    openMeeting($("new-title").value.trim() || "Your meeting", $("text").value, video);
    $("load").close();
    window.scrollTo(0, 0);
  } catch (error) {
    $("load-error").textContent = error.message;
  }
});

openMeeting(SAMPLE.title, SAMPLE.transcript, "", true);
