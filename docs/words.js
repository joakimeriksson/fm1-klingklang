// SPDX-License-Identifier: GPL-3.0-only
// The song-words page: a KLINGKLANG song's lines rewritten in English and sent to the unit (or downloaded).
// A song (tools/song.py, fm1-dock's tracker.h, PKS2): magic, bpm, n_order, w_part, n_words at 0..7, len[16] at 8,
// order[128] at 24, cells[16][16][4] (6 bytes each: notes[3], vel, FX CC, its value) at 152, words[24][48] at 6296
// (the speaker's spelling: '~' and a character a phoneme, tools/tts_text.py), text[24][24] at 7448 (as written,
// for the VOCODER's screen; 8024 bytes in all). A line's spelling here is song.py's: each word from the dictionary
// (cmu-codes.txt, tools/web_dict.py), ',' a pause.
import { Dock, hbkPack, hbkUnpack } from "./dock.js";

const WORDS_AT = 6296, WLEN = 48, TEXT_AT = 7448, TLEN = 24, SIZE = 8024, CELLS_AT = 152;
const $ = (id) => document.getElementById(id);
let dict = null, song = null, access = null;

async function loadDict() {
  const t = await (await fetch("cmu-codes.txt")).text();
  const m = new Map();
  for (const l of t.split("\n")) {
    const sp = l.indexOf(" ");
    if (sp > 0) m.set(l.slice(0, sp), l.slice(sp + 1));
  }
  return m;
}

// a line as the speaker spells it: { code } or { unknown: [words] } (song.py words(): each word, ' ' between)
function spell(line) {
  const parts = [], unknown = [];
  for (const tok of line.toLowerCase().match(/[a-z']+|[,;:.!?]/g) || []) {
    if (",;:".includes(tok)) { parts.push(","); continue; }
    if (".!?".includes(tok)) continue;
    const c = dict.get(tok) ?? dict.get(tok.replace(/'/g, ""));
    if (c === undefined) unknown.push(tok.toUpperCase()); else parts.push(c);
  }
  if (unknown.length) return { unknown };
  let s = "~";
  for (const x of parts) s += x === "," || s.endsWith(",") || s.endsWith("~") ? x : " " + x;
  return { code: s };
}

const cstr = (b, at, n) => { let s = ""; for (let i = 0; i < n && b[at + i]; i++) s += String.fromCharCode(b[at + i]); return s; };

// how often the song sings each line (its VOCODER track's CC 75 64 + i), and whether it steps through them (127)
function sung(d) {
  const n = new Array(24).fill(0), part = d[6];
  let cue = false;
  for (let k = 0; k < d[5]; k++) {
    const p = d[24 + k];
    for (let r = 0; r < d[8 + p]; r++) {
      const c = CELLS_AT + ((p * 16 + r) * 4 + part) * 6;
      if (d[c + 4] !== 75) continue;
      if (d[c + 5] >= 64 && d[c + 5] < 88) n[d[c + 5] - 64]++;
      else if (d[c + 5] === 127) cue = true;
    }
  }
  return { n, cue };
}

async function loadSong(name) {
  const e = hbkUnpack(new Uint8Array(await (await fetch(`songs/${name}.hbk`)).arrayBuffer()))[0];
  const d = new Uint8Array(SIZE);
  d.set(e.data.subarray(0, SIZE));
  const lines = [];
  for (let i = 0; i < d[7]; i++) {
    const code = cstr(d, WORDS_AT + i * WLEN, WLEN), text = cstr(d, TEXT_AT + i * TLEN, TLEN);
    lines.push({ code, text, orig: text });
  }
  return { name, e, d, lines, sung: sung(d) };
}

function check(l) {
  const t = l.text.trim();
  if (!t) return { bad: "empty: it says nothing" };
  if (t.length > TLEN - 1) return { bad: `${t.length} letters, ${TLEN - 1} at most` };
  if (t.toUpperCase() === l.orig.toUpperCase()) return { code: l.code, same: true };
  const s = spell(t);
  if (s.unknown) return { bad: `not in the dictionary: ${s.unknown.join(", ")}` };
  if (s.code.length > WLEN - 1) return { bad: `${s.code.length} sounds long, ${WLEN - 1} at most: shorten it` };
  return { code: s.code };
}

function render() {
  const tb = $("lines");
  tb.innerHTML = "";
  const { n, cue } = song.sung;
  song.lines.forEach((l, i) => {
    const tr = document.createElement("tr");
    const inp = Object.assign(document.createElement("input"), { type: "text", value: l.text, maxLength: TLEN - 1,
      spellcheck: false, ariaLabel: `line ${i + 1}` });
    const st = document.createElement("td");
    st.className = "st";
    const show = () => {
      const c = check(l);
      st.innerHTML = c.bad ? `<span class="bad">${c.bad}</span>`
        : `<span class="ok">${c.same ? "as the song has it" : "✓ can be sung"}</span><span class="code">${c.code}</span>`;
      update();
    };
    inp.addEventListener("input", () => { l.text = inp.value.toUpperCase(); show(); });
    tr.innerHTML = `<td class="i">${i + 1}</td>`;
    const td = document.createElement("td");
    td.append(inp);
    tr.append(td);
    tr.insertAdjacentHTML("beforeend", `<td class="n">${n[i] ? `${n[i]}×` : cue ? "in order" : "not sung"}</td>`);
    tr.append(st);
    tb.append(tr);
    show();
  });
  $("songinfo").textContent = `${song.e.name}, ${song.d[4]} BPM, ${song.lines.length} lines` +
    (cue ? " (the song steps through its lines in order)" : "");
}

function ready() { return song && song.lines.every((l) => !check(l).bad); }
function update() { const ok = ready(); $("download").disabled = !ok; $("send").disabled = !ok; }

// the song with the lines as written now: each line's spelling and text in their places
function build() {
  const d = song.d.slice();
  song.lines.forEach((l, i) => {
    const c = check(l), w = new TextEncoder().encode(c.code), t = new TextEncoder().encode(l.text.trim().toUpperCase());
    d.fill(0, WORDS_AT + i * WLEN, WORDS_AT + (i + 1) * WLEN);
    d.set(w, WORDS_AT + i * WLEN);
    d.fill(0, TEXT_AT + i * TLEN, TEXT_AT + (i + 1) * TLEN);
    d.set(t, TEXT_AT + i * TLEN);
  });
  return d;
}

function say(text, cls = "") { $("status").className = `status ${cls}`; $("status").textContent = text; }

$("download").addEventListener("click", () => {
  const blob = new Blob([hbkPack([{ name: song.e.name, idx: song.e.idx, version: song.e.version, data: build() }])]);
  const a = Object.assign(document.createElement("a"), { href: URL.createObjectURL(blob), download: `${song.name}-my-words.hbk` });
  a.click();
  URL.revokeObjectURL(a.href);
  say("Downloaded. Put it on with fm1-dock's page: Presets, Restore from a file…", "ok");
});

async function ports() {
  if (!navigator.requestMIDIAccess) throw new Error("this browser has no WebMIDI: use Chrome or Edge");
  access ??= await navigator.requestMIDIAccess({ sysex: true });
  const outs = [...access.outputs.values()];
  if (!outs.length) throw new Error("no MIDI ports: is the unit on USB?");
  const sel = $("port");
  if (sel.hidden) {
    sel.innerHTML = "";
    for (const o of outs) sel.add(new Option(o.name, o.id));
    const unit = outs.find((o) => /fm-?1|smk|felucca|hub/i.test(o.name));
    if (unit) sel.value = unit.id;
    sel.hidden = false;
  }
  const out = access.outputs.get(sel.value);
  const inp = [...access.inputs.values()].find((i) => i.name === out.name) || [...access.inputs.values()][0];
  if (!inp) throw new Error("no MIDI input from the unit");
  return { inp, out };
}

$("send").addEventListener("click", async () => {
  $("send").disabled = true;
  let dock = null;
  try {
    const { inp, out } = await ports();
    say(`Sending to ${out.name}…`);
    dock = new Dock(inp, out);
    await dock.hello();
    const r = await dock.bankWrite(song.e.name, song.e.idx, build());
    if (r !== "done") throw new Error(`the unit said: ${r}`);
    say("Sent. KLINGKLANG starts again with your words: SEL four times, GLO, PLAY.", "ok");
  } catch (err) {
    say(`Not sent: ${err.message || err}`, "bad");
  } finally {
    dock?.close();
    update();
  }
});

$("song").addEventListener("change", async () => { song = await loadSong($("song").value); render(); });

(async () => {
  try {
    [dict, song] = await Promise.all([loadDict(), loadSong($("song").value)]);
    render();
  } catch (err) {
    $("lines").innerHTML = `<tr><td colspan="4" class="bad">Could not load: ${err.message || err}</td></tr>`;
  }
})();
