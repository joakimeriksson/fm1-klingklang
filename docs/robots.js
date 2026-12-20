// SPDX-License-Identifier: GPL-3.0-only
// This local practice loop never opens a MIDI port or changes the keyboard.
const audio = document.querySelector("#robot-audio");
const button = document.querySelector("#robot-loop");
const slow = document.querySelector("#robot-slow");
const status = document.querySelector("#robot-status");
const steps = [...document.querySelectorAll(".robot-count:not(:first-child) span")];
let frame, active;
function draw() {
  const step = Math.min(15, Math.floor(audio.currentTime * 16 / audio.duration));
  if (active !== steps[step]) {
    active?.classList.remove("now");
    active = steps[step];
    active?.classList.add("now");
  }
  if (!audio.paused) frame = requestAnimationFrame(draw);
}
function setSpeed() {
  audio.preservesPitch = true;
  audio.playbackRate = slow.checked ? 0.5 : 1;
}
slow.addEventListener("change", setSpeed);
button.addEventListener("click", async () => {
  if (!audio.paused) { audio.pause(); return; }
  setSpeed();
  try { await audio.play(); }
  catch (e) { if (e.name !== "AbortError") status.textContent = "Could not play the loop. Try reloading."; }
});
audio.addEventListener("play", () => {
  status.textContent = "Browser audio only";
  button.textContent = "Stop practice loop";
  cancelAnimationFrame(frame);
  draw();
});
audio.addEventListener("pause", () => {
  cancelAnimationFrame(frame);
  button.textContent = "Play practice loop";
  active?.classList.remove("now");
  active = null;
  audio.currentTime = 0;
});
