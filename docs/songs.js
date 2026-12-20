// SPDX-License-Identifier: GPL-3.0-only
// KLINGKLANG's page: Connect, then Send puts one of the songs on the unit as it was (fm1-dock's bank write).
import { hbkUnpack } from "./dock.js";
import { unit } from "./unit.js";

const $ = (id) => document.getElementById(id);
let busy = false;
const sends = [...document.querySelectorAll("button.send")];
const buttons = () => { for (const b of sends) b.disabled = !u.dock || busy; };
const u = unit({ button: $("connect"), port: $("sport"), status: $("sstatus"), onChange: buttons });

for (const b of sends) {
  b.addEventListener("click", async () => {
    if (!u.dock || busy) return;
    busy = true;
    buttons();
    const title = b.dataset.title;
    try {
      u.say(`Sending ${title}…`);
      const e = hbkUnpack(new Uint8Array(await (await fetch(`songs/${b.dataset.song}.hbk`)).arrayBuffer()))[0];
      const r = await u.dock.bankWrite(e.name, e.idx, e.data);
      if (r !== "done") throw new Error(`the unit said: ${r}`);
      u.say(`${title} is on the unit. Select KLINGKLANG. FM-1 · SEL ×4 → GLO → PLAY. SMK-37 · SCALE ×4 → GLOBE → SEQ PLAY.`, "ok");
    } catch (err) {
      u.say(`${title} not sent: ${err.message || err}. Is KLINGKLANG on the unit?`, "bad");
    } finally {
      busy = false;
      buttons();
    }
  });
}
