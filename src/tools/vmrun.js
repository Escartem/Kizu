// Run an .sb3 in scratch-vm without a browser and record pen strokes and variables.
// usage: node vmrun.js project.sb3 [--ms 3000] [--out result.json] [--no-turbo] [--fps60] [--last]
//        [--io "ms:key:space:1,ms:key:space:0,ms:mouse:x:y:1"]
const fs = require('fs');
const VirtualMachine = require('scratch-vm');
const Storage = (m => m.default || m.ScratchStorage || m)(require('scratch-storage'));
const Cast = {
  toNumber: v => +v || 0,
  toRgbColorObject: v => {
    if (typeof v === 'string' && v[0] === '#') {
      const n = parseInt(v.slice(1), 16);
      return {r: (n >> 16) & 255, g: (n >> 8) & 255, b: n & 255};
    }
    const d = +v || 0;
    const a = (d >> 24) & 255;        // like scratch-vm's Color.decimalToRgb
    return {r: (d >> 16) & 255, g: (d >> 8) & 255, b: d & 255, a: a > 0 ? a : 255};
  },
};

const argv = process.argv.slice(2);
const file = argv[0];
const opt = (k, d) => { const i = argv.indexOf(k); return i < 0 ? d : argv[i + 1]; };
const maxMs = +opt('--ms', 5000);
const outFile = opt('--out', null);

(async () => {
  const vm = new VirtualMachine();
  vm.attachStorage(new Storage());
  vm.setTurboMode(!argv.includes('--no-turbo'));
  if (argv.includes('--fps60')) vm.setCompatibilityMode(false);   // 60 fps, like TurboWarp
  // mute the per-costume warnings scratch-vm logs without a renderer
  const quiet = ['log', 'warn', 'info'].map(k => [k, console[k]]);
  quiet.forEach(([k]) => { console[k] = () => {}; });
  await vm.loadProject(fs.readFileSync(file));
  quiet.forEach(([k, f]) => { console[k] = f; });

  // pen recorder, since node has no renderer
  const rec = {frames: [[]], size: 1, color: 0, down: false};
  const frame = () => rec.frames[rec.frames.length - 1];
  const P = vm.runtime._primitives;
  // pen blocks request a redraw, which makes non-turbo loops yield once per frame
  const redraw = () => vm.runtime.requestRedraw();
  P.pen_clear = () => { rec.frames.push([]); redraw(); };
  P.pen_penDown = (a, u) => { rec.down = true; frame().push([u.target.x, u.target.y, u.target.x, u.target.y, rec.color, rec.size]); redraw(); };
  P.pen_penUp = () => { rec.down = false; };
  P.pen_setPenSizeTo = a => { rec.size = Cast.toNumber(a.SIZE); };
  P.pen_setPenColorToColor = a => {
    const c = Cast.toRgbColorObject(a.COLOR);
    const alpha = c.a === undefined ? 255 : c.a;
    rec.color = alpha * 16777216 + ((c.r << 16) | (c.g << 8) | c.b);
  };
  const sprite = vm.runtime.targets.find(t => !t.isStage);
  // setSize() does nothing without a renderer: keep the raw value, render.py applies the clamp
  sprite.setSize = function (size) { this.size = size; };
  // sound starts, with the sprite's own volume and effects (node has no audio)
  rec.sounds = [];
  const sndPlay = P.sound_play;
  P.sound_play = (a, u) => {
    const fx = (u.target.getCustomState('Scratch.sound') || {effects: {}}).effects || {};
    rec.sounds.push([u.target.getName(), Cast.toNumber(a.SOUND_MENU), u.target.volume,
                     fx.pitch || 0, fx.pan || 0]);
    return sndPlay && sndPlay(a, u);
  };
  P.pen_stamp = (a, u) => {
    const t = u.target;
    frame().push(['S', t.currentCostume, t.x, t.y, t.size, t.direction, t.effects.brightness, t.effects.ghost]);
    redraw();
  };
  sprite.addListener('TARGET_MOVED', (t, ox, oy, force) => {
    if (rec.down && !force) { frame().push([ox, oy, t.x, t.y, rec.color, rec.size]); redraw(); }
  });

  let blocks = 0;
  vm.start();
  vm.greenFlag();
  // scripted input: --io "ms:key:NAME:1|0,ms:mouse:X:Y:1|0" (stage coordinates)
  const KEYS = {'space': ' ', 'left arrow': 'ArrowLeft', 'right arrow': 'ArrowRight',
                'up arrow': 'ArrowUp', 'down arrow': 'ArrowDown', 'enter': 'Enter'};
  for (const ev of (opt('--io', '') || '').split(',').filter(Boolean)) {
    const p = ev.split(':');
    setTimeout(() => {
      if (p[1] === 'key') {
        vm.postIOData('keyboard', {key: KEYS[p[2]] || p[2], isDown: p[3] === '1'});
      } else if (p[1] === 'mouse') {
        const W = vm.runtime.stageWidth || 480, H = vm.runtime.stageHeight || 360;
        vm.postIOData('mouse', {x: +p[2] + W / 2, y: H / 2 - +p[3], canvasWidth: W, canvasHeight: H,
                                isDown: p[4] === '1'});
      }
    }, +p[0]);
  }
  const t0 = Date.now();
  await new Promise(res => {
    const iv = setInterval(() => {
      if (vm.runtime.threads.length === 0 || Date.now() - t0 > maxMs) { clearInterval(iv); res(); }
    }, 5);
  });
  const finished = vm.runtime.threads.length === 0;
  vm.stopAll();

  const stage = vm.runtime.getTargetForStage();
  const vars = {}, lists = {};
  for (const v of Object.values(stage.variables)) {
    if (v.type === 'list') lists[v.name] = v.value; else vars[v.name] = v.value;
  }
  // the frame after the last pen_clear may have been cut off mid-draw; --last keeps it,
  // for renderers that refine one image without clearing
  const complete = finished || argv.includes('--last') ? rec.frames : rec.frames.slice(0, -1);
  const lines = [...complete].reverse().find(f => f.length) || rec.frames[rec.frames.length - 1] || [];
  const ms = Date.now() - t0;
  const result = {finished, ms, vars, lists, lines, sounds: rec.sounds, frames: rec.frames.length,
                  strokes: lines.length, fps: +(1000 * (rec.frames.length - 1) / ms).toFixed(2)};
  if (outFile) fs.writeFileSync(outFile, JSON.stringify(result));
  else console.log(JSON.stringify(result, null, 1).slice(0, 4000));
  console.error(`frames=${result.frames} strokes/frame=${result.strokes} fps(node${argv.includes('--no-turbo') ? '' : ', turbo'})=${result.fps} finished=${finished}`);
  process.exit(0);
})().catch(e => { console.error('VM ERROR', e); process.exit(2); });
