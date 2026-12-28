/* The same steps as core/meeting.py and core/exports.py, for the browser.
   Both read the patterns in core/rules.json. tests/test_browser.py compares them. */
"use strict";

const rule = (name, flags = "") => new RegExp(RULES[name], flags);
const STOP = new Set(RULES.stop.split(" "));
const NOT_NAMES = new Set(RULES.not_names.split(" "));
const MAX_CHARS = 200000, MAX_WORDS = 80;
const ASK = ["questions", "decisions", "actions"].map((kind) => [kind, rule(`ask_${kind}`, "i")]);
const WANTS = [["when", "time"], ["amount", "amount"]].map(([asks, has]) => [rule(`ask_${asks}`, "i"), rule(`has_${has}`, "i")]);

const toSeconds = (value) => value.split(":").reduce((total, part) => total * 60 + Number(part), 0);
const two = (n) => String(n).padStart(2, "0");
const stamp = (s) => `${s >= 3600 ? `${Math.floor(s / 3600)}:` : ""}${two(Math.floor((s % 3600) / 60))}:${two(s % 60)}`;
const sourceOf = (line) => (line.start === null ? `line ${line.number}` : stamp(line.start));

function readTranscript(transcript) {
  if (!transcript.trim()) throw new Error("Enter a transcript first.");
  if (transcript.length > MAX_CHARS) throw new Error("Use at most 200,000 characters per transcript.");
  const lines = [];
  let parts = [], start = null, speaker = null;
  const flush = () => {
    const words = parts.join(" ").split(/\s+/).filter(Boolean);
    for (let at = 0; at < words.length; at += MAX_WORDS) {
      lines.push({ number: lines.length + 1, text: words.slice(at, at + MAX_WORDS).join(" "), start, speaker });
    }
    parts = [];
  };
  for (const raw of transcript.replace(/^\ufeff/, "").split(/\r\n|\r|\n/)) {
    let text = raw.trim();
    if (!text || text.startsWith("WEBVTT") || text.startsWith("NOTE ")) { flush(); start = null; speaker = null; continue; }
    if (/^\d+$/.test(text) && !parts.length) continue;
    let match = rule("timing").exec(text);
    if (match) { flush(); start = toSeconds(match[1]); speaker = null; continue; }
    match = rule("inline").exec(text);
    if (match) { flush(); start = toSeconds(match[1]); speaker = null; text = text.slice(match[0].length); }
    match = rule("voice").exec(text) || rule("speaker").exec(text);
    if (match) { flush(); speaker = match[1].trim(); text = text.slice(match[0].length); }
    text = text.replace(/<\/?[a-z][^>]*>/g, "");
    if (text) parts.push(text);
  }
  flush();
  if (!lines.length) throw new Error("No spoken text was found in this transcript.");
  return lines;
}

/* ---------- Notes ---------- */
const capital = (text) => text.slice(0, 1).toUpperCase() + text.slice(1);
const tidy = (text) => capital(text.trim().replace(/[.!]+$/, ""));
const isName = (text) => !text.split(/\s+/).some((word) => NOT_NAMES.has(word));
function dueIn(text) {
  const match = rule("due", "i").exec(text);
  return match ? match[1] || match[2] : null;
}

function actionIn(sentence, line) {
  if (sentence.endsWith("?") && !/\b(?:can|could|would) you\b/i.test(sentence)) return null;
  if (rule("not_action", "i").test(sentence)) return null;
  const note = (text, owner) => ({ text: tidy(text), line: line.number, owner, due: dueIn(sentence) });
  let match = rule("marked_action", "i").exec(sentence);
  if (match) {
    const inner = rule("named_action").exec(match[1]);
    return inner && isName(inner[1]) ? note(inner[2], inner[1]) : note(match[1], null);
  }
  match = rule("own_action", "i").exec(sentence);
  if (match) return note(match[1], line.speaker);
  match = rule("named_action").exec(sentence);
  return match && isName(match[1]) ? note(match[2].replace(/\?+$/, ""), match[1]) : null;
}

function findNotes(lines) {
  const notes = { actions: [], decisions: [], questions: [] };
  for (const line of lines) {
    for (const raw of line.text.split(rule("sentence"))) {
      const sentence = capital(raw.trim().replace(rule("lead", "i"), ""));
      if (sentence.split(/\s+/).filter(Boolean).length < 3) continue;
      const action = actionIn(sentence, line);
      const plain = { text: tidy(sentence), line: line.number, owner: null, due: null };
      if (rule("question", "i").test(sentence)) notes.questions.push(plain);
      else if (action) notes.actions.push(action);
      else if (sentence.endsWith("?")) {
        if (!rule("answered_question", "i").test(sentence)) notes.questions.push({ ...plain, text: sentence });
      } else if (rule("decision", "i").test(sentence) && !rule("undecided", "i").test(sentence)) notes.decisions.push(plain);
    }
  }
  return notes;
}

/* ---------- Search ---------- */
function stem(word) {
  for (const ending of ["ingly", "edly", "ing", "ies", "ed", "es", "ly", "s", "e"]) {
    if (word.endsWith(ending) && word.length - ending.length >= 3) {
      word = word.slice(0, -ending.length) + (ending === "ies" ? "y" : "");
      break;
    }
  }
  return word.length > 4 && word.at(-1) === word.at(-2) ? word.slice(0, -1) : word;
}
const terms = (text) => (text.toLowerCase().replaceAll("'s", "").replaceAll("\u2019s", "").match(/[\p{L}\p{N}]+/gu) || [])
  .filter((word) => !STOP.has(word)).map(stem);

function wordScores(question, lines) {
  const wanted = [...new Set(terms(question))];
  const bags = lines.map((line) => {
    const bag = new Map();
    terms(`${line.speaker || ""} ${line.text}`).forEach((t) => bag.set(t, (bag.get(t) || 0) + 1));
    return bag;
  });
  const size = (bag) => [...bag.values()].reduce((a, b) => a + b, 0);
  const average = bags.reduce((sum, bag) => sum + size(bag), 0) / bags.length || 1;
  return bags.map((bag) => wanted.reduce((sum, word) => {
    const count = bag.get(word) || 0;
    const spread = bags.filter((b) => b.has(word)).length;
    return sum + Math.log(1 + (bags.length - spread + 0.5) / (spread + 0.5))
      * count * 2.2 / (count + 1.2 * (0.25 + 0.75 * size(bag) / average));
  }, 0));
}

function findPassages(question, lines, limit = 4, meaning = null) {
  const own = wordScores(question, lines);
  if (meaning) return byMeaning(own, lines, limit, ...meaning);
  const boosts = WANTS.filter(([asks]) => asks.test(question.trim())).map(([, has]) => has);
  const scores = own.map((score, i) => score && score + 0.2 * ((own[i - 1] || 0) + (own[i + 1] || 0)))
    .map((score, i) => boosts.reduce((s, has) => (has.test(lines[i].text) ? s * 1.5 : s), score));
  const best = Math.max(...scores);
  return scores.map((score, i) => ({ score, i })).filter((x) => x.score > 0 && x.score >= best * 0.35)
    .sort((a, b) => b.score - a.score || a.i - b.i).slice(0, limit).map((x) => lines[x.i]);
}

/* Add up how close the line is, how close the talk around it is, and the shared words. */
const NEARBY = [0.1, 0.3, 0.6, 1, 0.6, 0.3, 0.1], CLOSE = 0.25;
const worthReading = (line) => line.text.split(/\s+/).length > 3;
const dot = (a, b) => a.reduce((sum, v, i) => sum + v * b[i], 0);
function standard(values) {
  const mean = values.reduce((a, b) => a + b, 0) / values.length;
  const spread = Math.sqrt(values.reduce((a, v) => a + (v - mean) ** 2, 0) / values.length);
  return values.map((v) => (v - mean) / (spread + 1e-9));
}
function byMeaning(own, lines, limit, vectors, wanted) {
  const count = lines.length, reach = Math.min(8, Math.floor(count / 20));
  const weights = lines.map((line, i) => (vectors[i].some(Boolean) ? Math.min(40, line.text.split(/\s+/).length) : 0));
  const alike = vectors.map((vector) => dot(vector, wanted));
  const totals = [wanted.map(() => 0)];
  vectors.forEach((vector, i) => totals.push(vector.map((v, d) => totals[i][d] + v * weights[i])));
  const around = lines.map((_, i) => {
    const low = totals[Math.max(0, i - reach)], total = totals[Math.min(count, i + reach + 1)].map((v, d) => v - low[d]);
    const length = Math.sqrt(dot(total, total));
    return length > 1e-9 ? dot(total, wanted) / length : 0;
  });
  const words = lines.map((_, i) => NEARBY.reduce((sum, weight, step) => sum + weight * (own[i + step - 3] || 0), 0));
  const most = Math.max(...words), a = standard(alike), b = standard(around);
  const scores = lines.map((_, i) => a[i] + b[i] + (most ? (1.5 * words[i]) / most : 0));
  return lines.map((_, i) => i).filter((i) => own[i] > 0 || alike[i] >= CLOSE)
    .sort((x, y) => scores[y] - scores[x] || x - y).slice(0, limit).map((i) => lines[i]);
}

const FILLER = new Set(["meet", "team", "list", "tell", "get", "made", "mak", "still"]);
function reply(question, lines, notes, meaning = null) {
  const asked = ASK.find(([, pattern]) => pattern.test(question));
  if (asked) {
    const [kind, pattern] = asked;
    const extra = terms(question.replace(new RegExp(pattern.source, "gi"), " ")).filter((t) => !FILLER.has(t));
    const chosen = notes[kind].filter((note) => {
      const words = new Set(terms(`${note.owner || ""} ${note.text} ${lines[note.line - 1].text}`));
      return extra.every((t) => words.has(t));
    });
    if (chosen.length || !extra.length) {
      const numbers = [...new Set(chosen.map((n) => n.line))].sort((a, b) => a - b);
      return { kind, notes: chosen, lines: numbers.map((n) => lines[n - 1]) };
    }
  }
  const found = findPassages(question, lines, 4, meaning);
  return { kind: found.length ? "passages" : "none", notes: [], lines: found };
}

/* ---------- Exports ---------- */
const DAYS = ["sunday", "monday", "tuesday", "wednesday", "thursday", "friday", "saturday"];
const MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"];
const isoDate = (d) => d.toISOString().slice(0, 10);

/* Dates are "YYYY-MM-DD" text, handled in UTC so time zones cannot shift the day. */
function dueDate(phrase, meeting) {
  if (!phrase) return null;
  const day0 = new Date(`${meeting}T00:00:00Z`);
  const later = (days) => isoDate(new Date(day0.getTime() + days * 86400000));
  let words = phrase.toLowerCase().replace(/^the /, "");
  if (/^(?:today|tonight|end of (?:the |this )?day)$/.test(words)) return later(0);
  if (words === "tomorrow") return later(1);
  if (/^end of (?:the |this )?week$/.test(words)) words = "friday";
  if (/^end of (?:the |this )?month$/.test(words)) return isoDate(new Date(Date.UTC(day0.getUTCFullYear(), day0.getUTCMonth() + 1, 0)));
  const day = DAYS.indexOf(words.split(" ").at(-1));
  if (day >= 0) {
    const weekday = (day0.getUTCDay() + 6) % 7;
    let ahead = (day - day0.getUTCDay() + 7) % 7 || 7;
    if (words.startsWith("next ") && ahead + weekday < 7) ahead += 7;
    return later(ahead);
  }
  const month = MONTHS.findIndex((name) => words.includes(name));
  const number = /\d{1,2}/.exec(words);
  if (month >= 0 && number) {
    for (const year of [day0.getUTCFullYear(), day0.getUTCFullYear() + 1]) {
      const found = new Date(Date.UTC(year, month, Number(number[0])));
      if (found.getUTCMonth() !== month) return null;
      if (found >= day0) return isoDate(found);
    }
  }
  return null;
}

function toMarkdown(title, notes, lines, done = new Set(), summary = "") {
  const source = (note) => sourceOf(lines[note.line - 1]);
  const parts = [`# ${title}`, ""];
  if (summary) parts.push(summary, "");
  parts.push("## Action items", "");
  notes.actions.forEach((note, i) => {
    const detail = [note.owner, note.due && `due ${note.due}`, source(note)].filter(Boolean).join(", ");
    parts.push(`- [${done.has(i) ? "x" : " "}] ${note.text} (${detail})`);
  });
  for (const [heading, kind] of [["Decisions", "decisions"], ["Open questions", "questions"]]) {
    parts.push("", `## ${heading}`, "", ...notes[kind].map((note) => `- ${note.text} (${source(note)})`));
  }
  parts.push("", "## Transcript", "", ...lines.map((l) => `[${sourceOf(l)}] ${l.speaker ? `${l.speaker}: ` : ""}${l.text}  `));
  return `${parts.join("\n")}\n`;
}

const bytes = (text) => new TextEncoder().encode(text).length;
function fold(line) {
  const pieces = [];
  let current = "";
  for (const letter of line) {
    if (bytes(current + letter) > (pieces.length ? 74 : 75)) { pieces.push(current); current = ""; }
    current += letter;
  }
  return [...pieces, current].join("\r\n ");
}
function toCalendar(title, actions, meeting) {
  const escape = (t) => t.replaceAll("\\", "\\\\").replaceAll(";", "\\;").replaceAll(",", "\\,").replaceAll("\n", "\\n");
  const compact = (d) => d.replaceAll("-", "");
  const rows = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Meeting notes//EN"];
  let count = 0;
  actions.forEach((note, i) => {
    const due = dueDate(note.due, meeting);
    if (!due) return;
    count += 1;
    const next = isoDate(new Date(new Date(`${due}T00:00:00Z`).getTime() + 86400000));
    rows.push("BEGIN:VEVENT", `UID:${compact(meeting)}-${i}-${note.line}@meeting-notes`, `DTSTAMP:${compact(meeting)}T000000Z`,
      `DTSTART;VALUE=DATE:${compact(due)}`, `DTEND;VALUE=DATE:${compact(next)}`,
      `SUMMARY:${escape(note.owner ? `${note.owner}: ${note.text}` : note.text)}`, `DESCRIPTION:${escape(`From ${title}`)}`, "END:VEVENT");
  });
  rows.push("END:VCALENDAR");
  return { text: `${rows.map(fold).join("\r\n")}\r\n`, count };
}

function videoLink(address, start) {
  const match = /^https:\/\/(?:(?:www\.|m\.)?youtube\.com\/watch\?(?:.*&)?v=|youtu\.be\/)([\w-]{11})(?:[?&#].*)?$/.exec(address.trim());
  return match && start !== null ? `https://www.youtube.com/watch?v=${match[1]}&t=${start}s` : null;
}
