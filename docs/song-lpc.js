// SPDX-License-Identifier: GPL-3.0-only
// LPC1 is scattered across the space after each PKS2 spelling's NUL.
function space(d) {
  const pos = [];
  for (let start = 6296; start < 7448; start += 48) {
    const end = start + 48;
    let i = start;
    while (i < end && d[i]) i++;
    if (i === end) throw new Error("Missing lyric terminator");
    while (++i < end) pos.push(i);
  }
  return pos;
}

function crc(bytes) {
  let c = 65535;
  for (const b of bytes) {
    c ^= b << 8;
    for (let i = 0; i < 8; i++) c = ((c << 1) ^ ((c & 32768) ? 0x1021 : 0)) & 65535;
  }
  return c;
}

export function keepRecordings(original, edited, changed) {
  const bytes = Uint8Array.from(space(original), i => original[i]);
  if (String.fromCharCode(...bytes.slice(0, 4)) !== "LPC1") return edited;
  const end = 8 + bytes[4] + 256 * bytes[5];
  if (end > bytes.length || crc(bytes.slice(8, end)) !== bytes[6] + 256 * bytes[7])
    throw new Error("Damaged song recording");
  const payload = [];
  for (let i = 8; i < end;) {
    const count = bytes[i + 3], next = i + 4 + 7 * count;
    if (!count || next > end) throw new Error("Invalid recording length");
    const mask = (bytes[i] | bytes[i+1] << 8 | bytes[i+2] << 16) & ~changed;
    if (mask) payload.push(mask & 255, (mask >> 8) & 255, mask >> 16, ...bytes.slice(i+3, next));
    i = next;
  }
  const pos = space(edited), sum = crc(payload);
  const out = payload.length ? [76, 80, 67, 49, payload.length & 255, payload.length >> 8,
    sum & 255, sum >> 8, ...payload] : [];
  if (out.length > pos.length) throw new Error("Shorten the lyrics to leave room for the recordings.");
  pos.forEach((at, i) => { edited[at] = out[i] || 0; });
  return edited;
}
