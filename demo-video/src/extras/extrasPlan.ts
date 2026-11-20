/** Pure timing math for the Extras composition. Times are seconds; scene-relative unless noted. */
import { TRANSITION_FRAMES } from "../plan";

export type ExtrasEvent = { t: number; kind: string; text?: string };
export type ExtrasTimeline = {
  durationS: number;
  width: number;
  height: number;
  fps: number;
  events: ExtrasEvent[];
};
export type Timelines = {
  live: ExtrasTimeline;
  school: ExtrasTimeline;
  recap: ExtrasTimeline;
};

export type ExtrasChip = { startS: number; endS: number; text: string };
export type ExtrasZoom = {
  startS: number;
  endS: number;
  /** Region of the 1920x1080 source frame to center on. */
  rect: { x0: number; y0: number; x1: number; y1: number };
  scale: number;
};

export const SRC_W = 1920;
export const SRC_H = 1080;
export const ZOOM_RAMP_S = 0.6;
export const CHIP_S = 3;
export const CUT_FADE_FRAMES = 30;

export type ExtrasPlan = {
  titleFrames: number;
  endFrames: number;
  live: {
    frames: number;
    fromS: number;
    chips: ExtrasChip[];
    zooms: ExtrasZoom[];
  };
  school: {
    frames: number;
    fromS: number;
    chips: ExtrasChip[];
    zooms: ExtrasZoom[];
  };
  /** null when the recap clip never reached a ready recap (no "recap-ready" event). */
  recap: null | {
    frames: number;
    a: { fromS: number; frames: number };
    /** null when the pending phase is too short to cut. */
    b: { fromS: number; frames: number; startFrame: number } | null;
    waitS: number;
    chips: ExtrasChip[];
  };
  totalFrames: number;
};

const need = (tl: ExtrasTimeline, kind: string, name: string): ExtrasEvent => {
  const e = tl.events.filter((x) => x.kind === kind)[0];
  if (!e) throw new Error(`${name}-timeline.json has no "${kind}" event`);
  return e;
};

/** Place chips in order, pushing any that would collide to just after the previous one. */
const placeChips = (
  wanted: { startS: number; text: string }[],
): ExtrasChip[] => {
  const out: ExtrasChip[] = [];
  for (const w of wanted) {
    const prev = out[out.length - 1];
    const startS = prev ? Math.max(w.startS, prev.endS + 0.15) : w.startS;
    out.push({ startS, endS: startS + CHIP_S, text: w.text });
  }
  return out;
};

const zoomWindow = (
  startS: number,
  rect: ExtrasZoom["rect"],
  scale: number,
  holdS = 4,
): ExtrasZoom => ({
  startS,
  endS: startS + holdS + 2 * ZOOM_RAMP_S,
  rect,
  scale,
});

const LIVE_REGIONS: { rect: ExtrasZoom["rect"]; text: string }[] = [
  {
    rect: { x0: 1210, y0: 560, x1: 1520, y1: 750 },
    text: "The coach model's decisions arrive as they're made",
  },
  {
    rect: { x0: 1570, y0: 580, x1: 1750, y1: 790 },
    text: "The phone model judges each sound on a GPU",
  },
  {
    rect: { x0: 200, y0: 240, x1: 520, y1: 1000 },
    text: "MediaPipe face landmarks and the live audio spectrum",
  },
  {
    rect: { x0: 580, y0: 760, x1: 1370, y1: 980 },
    text: "SpacetimeDB, Praat acoustics, SPARC and Azure, each a node",
  },
];

const SECTION_CHIPS: Record<string, string> = {
  "What went well": "Claude names what went well",
  "What to focus on": "What to focus on, with the trend since last time",
  "Habits for today": "Small habits for today",
  "Practice exercises": "Practice exercises with steps and reps",
};

export const buildExtrasPlan = (t: Timelines, fps: number): ExtrasPlan => {
  const f = (s: number) => Math.max(1, Math.round(s * fps));

  // --- Live
  const liveStart = Math.min(1, Math.max(0, t.live.durationS - 31));
  const zooms: ExtrasZoom[] = [];
  const wantedLive: { startS: number; text: string }[] = [
    {
      startS: 0.3,
      text: "Live system: every service a lesson touches, in one graph",
    },
    {
      startS: 3.6,
      text: "Demo replay: sample traffic, so the graph runs without a class",
    },
  ];
  let cursor = 7.0;
  LIVE_REGIONS.forEach((r) => {
    const z = zoomWindow(cursor, r.rect, 1.7);
    zooms.push(z);
    wantedLive.push({ startS: z.startS + ZOOM_RAMP_S, text: r.text });
    cursor = z.endS + 0.4;
  });
  const lastZoomEnd = zooms[zooms.length - 1].endS;
  const activity = t.live.events.filter((e) => e.kind === "activity-open")[0];
  if (activity) {
    // Keep it clear of the zoom windows: after the last zoom, at the event time if that is later.
    wantedLive.push({
      startS: Math.max(activity.t - liveStart, lastZoomEnd + 0.2),
      text: "Every event, logged as it flows",
    });
  }
  const liveChips = placeChips(wantedLive);
  const liveWanted = Math.max(30, liveChips[liveChips.length - 1].endS + 0.5);
  const liveLenS = Math.min(liveWanted, t.live.durationS - liveStart);

  // --- School
  const schoolStart = Math.min(0.5, Math.max(0, t.school.durationS - 10));
  const schoolLenS = Math.min(10, t.school.durationS - schoolStart);
  const schoolZoom = zoomWindow(
    3.6,
    { x0: 1560, y0: 330, x1: 1880, y1: 1075 },
    1.5,
    Math.max(1, schoolLenS - 3.6 - 2 * ZOOM_RAMP_S - 0.2),
  );
  const schoolChips = placeChips([
    {
      startS: 0.3,
      text: "School view: one SpacetimeDB database for every classroom",
    },
    {
      startS: schoolZoom.startS + ZOOM_RAMP_S,
      text: "Simulated fan-out latency at 2, 10 and 30 learners",
    },
  ]);

  // --- Recap (skipped when the clip has no ready recap)
  const buildRecap = (): ExtrasPlan["recap"] => {
    if (!t.recap.events.some((e) => e.kind === "recap-ready")) return null;
    const fc = need(t.recap, "finish-click", "recap").t;
    const pending = need(t.recap, "recap-pending", "recap").t;
    const ready = need(t.recap, "recap-ready", "recap").t;
    const endT = need(t.recap, "end", "recap").t;
    const aTo = Math.min(pending + 2.5, ready);
    const bFrom = ready - 1;
    const cut = bFrom - aTo >= 3;
    const waitS = Math.round(ready - fc);
    const sections = t.recap.events.filter(
      (e) => e.kind === "section" && e.text && SECTION_CHIPS[e.text],
    );
    const aFrames = f((cut ? aTo : endT) - fc);
    const bFrames = cut ? f(endT - bFrom) : 0;
    const bStartFrame = aFrames - CUT_FADE_FRAMES / 2; // B plays beneath A's fade-out
    const recapFrames = cut ? bStartFrame + bFrames : aFrames;
    const wantedRecap: { startS: number; text: string }[] = [
      { startS: 0.3, text: "Finish → Claude writes the session recap" },
    ];
    if (cut)
      wantedRecap.push({
        startS: bStartFrame / fps + 0.2,
        text: `~${waitS} s later`,
      });
    sections.forEach((s) => {
      const sceneT = cut ? bStartFrame / fps + (s.t - bFrom) : s.t - fc;
      wantedRecap.push({
        startS: sceneT,
        text: SECTION_CHIPS[s.text as string],
      });
    });
    const recapSceneS = recapFrames / fps;
    const placed = placeChips(wantedRecap);
    const recapChips = placed
      .map((c, i) => {
        const next = placed[i + 1];
        const endS = next
          ? Math.max(c.startS + 1.2, Math.min(c.endS, next.startS - 0.1))
          : c.endS;
        return { ...c, endS: Math.min(endS, recapSceneS) };
      })
      .filter((c) => c.startS < recapSceneS - 0.5);
    return {
      frames: recapFrames,
      a: { fromS: fc, frames: aFrames },
      b: cut
        ? { fromS: bFrom, frames: bFrames, startFrame: bStartFrame }
        : null,
      waitS,
      chips: recapChips,
    };
  };
  const recap = buildRecap();

  const titleFrames = 90;
  const endFrames = 150;
  const liveFrames = f(liveLenS);
  const schoolFrames = f(schoolLenS);
  const scenes = recap ? 5 : 4;
  const total =
    titleFrames +
    liveFrames +
    schoolFrames +
    (recap?.frames ?? 0) +
    endFrames -
    (scenes - 1) * TRANSITION_FRAMES;

  return {
    titleFrames,
    endFrames,
    live: { frames: liveFrames, fromS: liveStart, chips: liveChips, zooms },
    school: {
      frames: schoolFrames,
      fromS: schoolStart,
      chips: schoolChips,
      zooms: [schoolZoom],
    },
    recap,
    totalFrames: total,
  };
};

const clamp = (v: number, lo: number, hi: number) =>
  Math.min(hi, Math.max(lo, v));
const ease = (x: number) =>
  x < 0.5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2;

/** Scale and clamped translate (in a w x h box) for scene time t. Never shows empty edges. */
export const zoomTransform = (
  t: number,
  zooms: ExtrasZoom[],
  w: number,
  h: number,
) => {
  let bestE = 0;
  let bestZ: ExtrasZoom | null = null;
  zooms.forEach((z) => {
    const ramp = Math.min(ZOOM_RAMP_S, (z.endS - z.startS) / 2);
    const up = clamp((t - z.startS) / ramp, 0, 1);
    const down = clamp((z.endS - t) / ramp, 0, 1);
    const e = ease(Math.min(up, down));
    if (e > bestE) {
      bestE = e;
      bestZ = z;
    }
  });
  const z = bestZ as ExtrasZoom | null;
  if (!z) return { s: 1, tx: 0, ty: 0 };
  const s = 1 + (z.scale - 1) * bestE;
  const cx = (0.5 + ((z.rect.x0 + z.rect.x1) / 2 / SRC_W - 0.5) * bestE) * w;
  const cy = (0.5 + ((z.rect.y0 + z.rect.y1) / 2 / SRC_H - 0.5) * bestE) * h;
  return {
    s,
    tx: clamp(w / 2 - s * cx, w * (1 - s), 0),
    ty: clamp(h / 2 - s * cy, h * (1 - s), 0),
  };
};
