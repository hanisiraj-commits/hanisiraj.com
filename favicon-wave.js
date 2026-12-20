// Every few seconds a 👋 pops into the corner of the tab icon and waves, then tucks away.
// Firefox and Chrome show it; Safari keeps the still favicon. Skipped for reduced-motion users.
(function () {
  "use strict";
  if (window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;

  var SIZE = 64;
  var EVERY_MS = 7000;
  var FRAME_MS = 120;
  // Hand angle per frame (degrees): pop in, wave back and forth, pop out.
  var ANGLES = [null, 0, -20, 15, -20, 15, -20, 0, null];

  var png = document.querySelector('link[rel="icon"][type="image/png"]');
  if (!png) return;
  var still = png.href;
  var link = null;

  // Chrome picks one of several icon links and ignores changes to the others, so once the frames
  // are ready this script owns the only icon link on the page, replacing it on every frame.
  function show(src) {
    var next = document.createElement("link");
    next.rel = "icon";
    next.type = "image/png";
    next.href = src;
    if (link) {
      link.replaceWith(next);
    } else {
      document.querySelectorAll('link[rel="icon"], link[rel="shortcut icon"]').forEach(function (el) { el.remove(); });
      document.head.appendChild(next);
    }
    link = next;
  }
  var face = new Image();
  face.onload = start;
  face.src = still;

  var canvas = document.createElement("canvas");
  canvas.width = canvas.height = SIZE;
  var ctx = canvas.getContext("2d");
  if (!ctx) return;

  function frame(angle) {
    ctx.clearRect(0, 0, SIZE, SIZE);
    ctx.drawImage(face, 0, 0, SIZE, SIZE);
    if (angle === null) return canvas.toDataURL("image/png");
    ctx.save();
    ctx.translate(SIZE * 0.77, SIZE * 0.77);
    ctx.rotate((angle * Math.PI) / 180);
    ctx.font = Math.round(SIZE * 0.42) + "px 'Apple Color Emoji','Segoe UI Emoji','Noto Color Emoji',sans-serif";
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText("👋", 0, 0);
    ctx.restore();
    return canvas.toDataURL("image/png");
  }

  function start() {
    var frames;
    try {
      frames = ANGLES.map(frame);
    } catch (e) {
      return; // canvas blocked: keep the still favicon
    }
    function wave() {
      frames.forEach(function (src, i) {
        setTimeout(function () { show(i === frames.length - 1 ? still : src); }, i * FRAME_MS);
      });
    }
    setTimeout(wave, 1500);
    setInterval(wave, EVERY_MS);
  }
})();
