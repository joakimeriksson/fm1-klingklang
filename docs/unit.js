// SPDX-License-Identifier: GPL-3.0-only
// Connect to the unit over USB MIDI (WebMIDI, fm1-dock's protocol in dock.js): a Connect button, a port picker shown
// when there is more than one port, and a status line. Used by KLINGKLANG's page and the song-words page.
import { Dock } from "./dock.js";
import { pairPorts } from "./ports.js";

export function unit({ button, port, status, onChange = () => {} }) {
  let access = null, dock = null, pairs = [];
  const say = (text, cls = "") => { status.className = `status note ${cls}`; status.textContent = text; };

  function drop(why) {
    dock?.close();
    dock = null;
    button.textContent = "Connect";
    onChange(null);
    if (why) say(why, "bad");
  }

  async function tryPair(p) {
    const d = new Dock(p.input, p.output);
    try { await d.hello(); return d; } catch (_) { d.close(); return null; }
  }

  // the unit among the ports (ports.js pairs an input with its output, Windows' names too): the one picked, else
  // each pair in turn, the device-looking ones first, until one answers fm1-dock's HELLO
  async function connect() {
    if (!navigator.requestMIDIAccess) throw new Error("this browser has no WebMIDI: use Chrome or Edge");
    access ??= await navigator.requestMIDIAccess({ sysex: true });
    access.onstatechange = (e) => {
      if (dock && e.port.state === "disconnected" && (e.port === dock.input || e.port === dock.output))
        drop("The unit went away: connect again.");
    };
    pairs = pairPorts(access.inputs, access.outputs);
    if (!pairs.length) throw new Error("no MIDI ports: is the unit on USB?");
    const keep = port.value;
    port.innerHTML = "";
    pairs.forEach((p, k) => port.add(new Option(p.name, k)));
    const picked = keep !== "" && pairs[+keep] && pairs[+keep].name === port.dataset.name ? [pairs[+keep]] : null;
    let d = null, got = null;
    for (const p of picked || pairs) {
      say(`Looking for the unit: ${p.name}…`);
      if ((d = await tryPair(p))) { got = p; break; }
    }
    port.hidden = pairs.length < 2;
    if (!d) throw new Error("no unit answered: is it on USB with fm1-dock 1.1 or later?");
    port.value = String(pairs.indexOf(got));
    port.dataset.name = got.name;
    const info = await d.info();
    dock = d;
    button.textContent = "Connected";
    say(`Connected: ${info ? `${info.model || got.name}, fm1-dock ${info.version}` : got.name}.`, "ok");
    onChange(dock);
  }

  button.addEventListener("click", async () => {
    if (dock) drop();
    button.disabled = true;
    try { await connect(); } catch (err) { drop(); say(`Not connected: ${err.message || err}`, "bad"); }
    finally { button.disabled = false; }
  });
  port.addEventListener("change", () => { port.dataset.name = pairs[+port.value]?.name || ""; button.click(); });
  return { get dock() { return dock; }, say };
}
