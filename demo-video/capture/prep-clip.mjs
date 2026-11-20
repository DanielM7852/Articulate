// Turns a screen recording + driver timeline into public/demo.mp4 + public/demo-timeline.json.
// Usage: node capture/prep-clip.mjs <recording.mp4> [--timeline capture/timeline-latest.json] [--sync-s <seconds>]
//        [--out-video public/demo.mp4] [--out-timeline public/demo-timeline.json]
import { spawnSync } from 'node:child_process';
import { readFileSync, writeFileSync, mkdirSync, existsSync } from 'node:fs';
import { dirname, resolve, basename } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const argv = process.argv.slice(2);
const val = (n) => {
  const i = argv.indexOf(`--${n}`);
  return i >= 0 ? argv[i + 1] : undefined;
};
const valueFlags = new Set(['--timeline', '--sync-s', '--out-video', '--out-timeline']);
const positional = argv.filter((a, i) => !a.startsWith('--') && !valueFlags.has(argv[i - 1]));
const input = positional[0];
const fail = (m) => {
  console.error(`ERROR: ${m}`);
  process.exit(1);
};
if (!input) fail('usage: node capture/prep-clip.mjs <recording.mp4> [--timeline file.json] [--sync-s seconds]');
if (!existsSync(input)) fail(`input not found: ${input}`);
const timelinePath = resolve(val('timeline') ?? resolve(root, 'capture/timeline-latest.json'));
if (!existsSync(timelinePath)) fail(`timeline not found: ${timelinePath}`);
const outVideo = resolve(val('out-video') ?? resolve(root, 'public/demo.mp4'));
const outTimeline = resolve(val('out-timeline') ?? resolve(root, 'public/demo-timeline.json'));
const WIDTH = 1920;
const HEIGHT = 1200;
const FPS = 30;

const run = (cmd, args, opts = {}) => {
  const r = spawnSync(cmd, args, { encoding: 'utf8', maxBuffer: 1 << 28, ...opts });
  if (r.error) fail(`${cmd} failed to start: ${r.error.message}`);
  return r;
};

// 1. probe
const pr = run('ffprobe', ['-v', 'error', '-print_format', 'json', '-show_format', '-show_streams', input]);
if (pr.status !== 0) fail(`ffprobe failed: ${pr.stderr}`);
const info = JSON.parse(pr.stdout);
const v = info.streams.find((s) => s.codec_type === 'video');
const audio = info.streams.filter((s) => s.codec_type === 'audio');
if (!v) fail('no video stream');
const [fn, fd] = (v.avg_frame_rate || '0/1').split('/').map(Number);
const srcDur = Number(info.format.duration);
console.log(
  `Input: ${basename(input)}\n  ${v.width}x${v.height} @ ${(fn / (fd || 1)).toFixed(2)} fps, video=${v.codec_name}, audio tracks=${audio.length} (${audio.map((a) => a.codec_name).join(', ') || 'none'}), duration=${srcDur.toFixed(2)} s`,
);

// 2. sync flash detection
const timeline = JSON.parse(readFileSync(timelinePath, 'utf8'));
let videoSyncS;
const override = val('sync-s');
if (override !== undefined) {
  videoSyncS = Number(override);
  if (!Number.isFinite(videoSyncS)) fail(`bad --sync-s: ${override}`);
  console.log(`Sync override: videoSyncS=${videoSyncS}s`);
} else {
  const scanS = 90;
  // downscale to 160 px wide and 30 fps: luma stats are enough and decode is the only real cost
  const sc = run('ffmpeg', [
    '-hide_banner', '-nostats', '-t', String(scanS), '-i', input, '-an',
    '-vf', 'fps=30,scale=160:-2,signalstats,metadata=mode=print:file=-:key=lavfi.signalstats.YAVG',
    '-f', 'null', '-',
  ]);
  const out = sc.stdout + '\n' + sc.stderr;
  const frames = [];
  let tcur = null;
  for (const line of out.split(/\r?\n/)) {
    const mt = line.match(/pts_time:([\d.]+)/);
    if (mt) tcur = Number(mt[1]);
    const my = line.match(/YAVG=([\d.]+)/);
    if (my && tcur !== null) frames.push({ t: tcur, y: Number(my[1]) });
  }
  if (!frames.length) fail(`could not read luma stats from ffmpeg:\n${sc.stderr.slice(-500)}`);
  for (let i = 0; i < frames.length; i++) {
    if (frames[i].y > 235) {
      const dark = frames.find((f) => f.t > frames[i].t && f.t - frames[i].t <= 0.7 && f.y < 20);
      if (dark) {
        videoSyncS = frames[i].t;
        break;
      }
    }
  }
  if (videoSyncS === undefined) {
    fail(`sync flash (white then black within 0.7 s) not found in the first ${scanS} s of ${input}. Scanned ${frames.length} frames; max luma ${Math.max(...frames.map((f) => f.y)).toFixed(0)}. Pass --sync-s <seconds> to override.`);
  }
  console.log(`Sync flash found: videoSyncS=${videoSyncS.toFixed(3)} s`);
}
if (typeof timeline.syncT !== 'number') fail(`timeline has no numeric syncT: ${timelinePath}`);

// 3. transcode
const trimStartS = Number((videoSyncS + 0.8).toFixed(3));
const vf = `fps=${FPS},scale=${WIDTH}:${HEIGHT}:flags=lanczos,format=yuv420p`;
const ff = ['-hide_banner', '-loglevel', 'warning', '-stats', '-y', '-ss', String(trimStartS), '-i', input];
if (audio.length > 1) {
  const ins = audio.map((_, i) => `[0:a:${i}]`).join('');
  ff.push('-filter_complex', `[0:v:0]${vf}[v];${ins}amix=inputs=${audio.length}:normalize=0[a]`, '-map', '[v]', '-map', '[a]');
} else if (audio.length === 1) {
  ff.push('-vf', vf, '-map', '0:v:0', '-map', '0:a:0');
} else {
  ff.push('-vf', vf, '-map', '0:v:0');
}
ff.push('-c:v', 'libx264', '-crf', '18', '-preset', 'medium', '-pix_fmt', 'yuv420p', '-r', String(FPS));
if (audio.length) ff.push('-c:a', 'aac', '-b:a', '192k');
ff.push('-movflags', '+faststart', outVideo);
mkdirSync(dirname(outVideo), { recursive: true });
console.log(`Transcoding from ${trimStartS}s -> ${outVideo}`);
const tr = spawnSync('ffmpeg', ff, { stdio: ['ignore', 'ignore', 'inherit'] });
if (tr.status !== 0) fail('ffmpeg transcode failed');

const dp = run('ffprobe', ['-v', 'error', '-print_format', 'json', '-show_format', '-show_streams', outVideo]);
const outInfo = JSON.parse(dp.stdout);
const ov = outInfo.streams.find((s) => s.codec_type === 'video');
const durationS = Number(Number(outInfo.format.duration).toFixed(3));

// 4. timeline
const offset = -timeline.syncT + videoSyncS - trimStartS;
const events = timeline.events
  .map((e) => ({ ...e, t: Number((e.t + offset).toFixed(3)) }))
  .filter((e) => e.t >= 0)
  .sort((a, b) => a.t - b.t)
  .map(({ t, kind, text, part, status }) => {
    const o = { t, kind };
    if (text !== undefined) o.text = text;
    if (part !== undefined) o.part = part;
    if (status !== undefined) o.status = status;
    return o;
  });
const result = { source: basename(input), videoSyncS: Number(videoSyncS.toFixed(3)), trimStartS, durationS, width: WIDTH, height: HEIGHT, fps: FPS, events };
mkdirSync(dirname(outTimeline), { recursive: true });
writeFileSync(outTimeline, JSON.stringify(result, null, 2));
console.log(`Output: ${ov.width}x${ov.height} ${ov.codec_name} ${ov.pix_fmt} ${ov.avg_frame_rate} fps, duration=${durationS}s`);
console.log(`Timeline: ${events.length}/${timeline.events.length} events kept -> ${outTimeline}`);
