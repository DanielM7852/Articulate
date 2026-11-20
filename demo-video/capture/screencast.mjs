// CDP screencast -> constant 30 fps mp4 helper.
import { mkdtempSync, writeFileSync, rmSync, mkdirSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { spawnSync } from 'node:child_process';

export async function startRecording(context, page) {
  const dir = mkdtempSync(join(tmpdir(), 'xa-frames-'));
  const cdp = await context.newCDPSession(page);
  const frames = []; // {file, ts}
  let n = 0;
  cdp.on('Page.screencastFrame', (f) => {
    const file = join(dir, `f${String(n++).padStart(6, '0')}.jpg`);
    writeFileSync(file, Buffer.from(f.data, 'base64'));
    frames.push({ file, ts: f.metadata.timestamp });
    cdp.send('Page.screencastFrameAck', { sessionId: f.sessionId }).catch(() => {});
  });
  await cdp.send('Page.startScreencast', { format: 'jpeg', quality: 92, maxWidth: 1920, maxHeight: 1080, everyNthFrame: 1 });
  const marks = []; // {epoch, kind, text}
  return {
    frames,
    mark(kind, text) {
      marks.push({ epoch: Date.now() / 1000, kind, text });
    },
    async stop(outMp4, outJson, ffmpeg) {
      const endEpoch = Date.now() / 1000;
      await cdp.send('Page.stopScreencast').catch(() => {});
      await new Promise((r) => setTimeout(r, 300));
      if (!frames.length) throw new Error('no frames captured');
      const t0 = frames[0].ts;
      const end = Math.max(endEpoch, frames[frames.length - 1].ts + 0.1);
      let list = '';
      frames.forEach((f, i) => {
        const next = i + 1 < frames.length ? frames[i + 1].ts : end;
        list += `file '${f.file.replace(/\\/g, '/')}'\nduration ${Math.max(next - f.ts, 0.001).toFixed(4)}\n`;
      });
      list += `file '${frames[frames.length - 1].file.replace(/\\/g, '/')}'\n`;
      const lf = join(dir, 'list.txt');
      writeFileSync(lf, list);
      const r = spawnSync(ffmpeg[0], [...ffmpeg.slice(1), '-y', '-f', 'concat', '-safe', '0', '-i', lf, '-s', '1920x1080', '-pix_fmt', 'yuv420p', '-c:v', 'libx264', '-crf', '18', '-preset', 'medium', '-r', '30', '-an', '-movflags', '+faststart', outMp4], { encoding: 'utf8', shell: process.platform === 'win32' });
      if (r.status !== 0) throw new Error('ffmpeg failed: ' + (r.stderr || '').slice(-800));
      const durationS = Number((end - t0).toFixed(3));
      const events = marks.map((m) => {
        const e = { t: Number(Math.max(0, m.epoch - t0).toFixed(3)), kind: m.kind };
        if (m.text) e.text = m.text;
        return e;
      });
      writeFileSync(outJson, JSON.stringify({ durationS, width: 1920, height: 1080, fps: 30, events }, null, 2));
      const count = frames.length;
      rmSync(dir, { recursive: true, force: true });
      return { durationS, count, events };
    },
  };
}
