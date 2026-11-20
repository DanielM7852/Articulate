export type TimelineEvent = {
  t: number;
  kind: string;
  text?: string;
  part?: string;
  status?: string;
};

export type Timeline = {
  source?: string;
  videoSyncS?: number;
  trimStartS?: number;
  durationS: number;
  width?: number;
  height?: number;
  fps?: number;
  events: TimelineEvent[];
};

export type ClipChoice = "demo" | "sample" | "dev";

export const CLIPS: Record<ClipChoice, { video: string; timeline: string }> = {
  demo: { video: "demo.mp4", timeline: "demo-timeline.json" },
  sample: { video: "demo-sample.mp4", timeline: "demo-timeline.sample.json" },
  dev: { video: "dev-clip.mp4", timeline: "dev-timeline.json" },
};

// ---- Tweakable constants ----
export const FPS = 30;
export const TITLE_S = 4;
export const END_S = 6;
export const TRANSITION_FRAMES = 10;
export const SURVEY_MIN_FAST_S = 6; // below this, survey plays 1x with audio
export const SURVEY_SPEED = 2;
export const LESSON_TAIL_S = 2.5; // after word-complete
export const RECORDING_ASPECT = 1920 / 1200;
/** Normalized rect of the recording that holds both stage panes. */
export const STAGE_RECT = { x0: 0, x1: 1, y0: 0.065, y1: 0.83 };
export const ZOOM_SCALE = 1.2;
export const ZOOM_RAMP_S = 0.5;
export const CHIP_S = 3;
export const CHIP_GAP_S = 0.15;
export const CHIP_MAX_DELAY_S = 4;
/** Spans of demo.mp4 (seconds) removed from the lesson section. Boundaries sit in silence gaps. */
export const CUTS: { from: number; to: number }[] = [
  { from: 64.0, to: 72.65 }, // Ava meta-talk "Let me look... / closer look at the notes"
  { from: 87.6, to: 102.42 }, // second meta-talk + second feedback round
];
export const CUT_FADE_FRAMES = 6;
/** Full take: the whole recording at 1x, unzoomed and uncut (no survey speed-up); overlays stay. */
export const FULL_TAKE = true;
export const DEFAULT_PARTS = ["tr", "a", "ck"];

export type Chip = { text: string; startS: number; endS: number };
export type ZoomWindow = { startS: number; endS: number };

export type Plan = {
  titleFrames: number;
  survey: null | {
    fromS: number;
    toS: number;
    rate: number;
    frames: number;
    muted: boolean;
  };
  lesson: {
    fromS: number;
    toS: number;
    frames: number;
    /** Remapped events (cut spans removed, later times shifted); virtual time = fromS + lesson seconds. */
    events: TimelineEvent[];
    /** Video segments in virtual time with their source offset (seconds). */
    segments: { vFromS: number; vToS: number; srcOffsetS: number }[];
  };
  endFrames: number;
  totalFrames: number;
  zooms: ZoomWindow[];
  chips: Chip[];
  parts: string[];
};

const first = (ev: TimelineEvent[], kind: string) =>
  ev.find((e) => e.kind === kind);

const isOn = (e: TimelineEvent) => {
  const s = (e.text ?? e.status ?? "on").toString().toLowerCase();
  return s === "on" || s === "true" || s === "1" || s === "enabled";
};

export const buildPlan = (tl: Timeline, fps = FPS): Plan => {
  let ev = [...tl.events].sort((a, b) => a.t - b.t);
  const dur = tl.durationS;
  const loaded = first(ev, "app-loaded")?.t;
  const lessonStartEv = first(ev, "lesson-start")?.t;
  const complete = [...ev].reverse().find((e) => e.kind === "word-complete");

  const lessonFrom = FULL_TAKE ? 0 : (lessonStartEv ?? loaded ?? 0);
  const lastT = ev.length ? ev[ev.length - 1].t : dur;
  const lessonTo = FULL_TAKE
    ? dur
    : Math.min(dur, (complete?.t ?? lastT) + LESSON_TAIL_S);

  let survey: Plan["survey"] = null;
  if (!FULL_TAKE && loaded !== undefined && lessonStartEv !== undefined && lessonStartEv > loaded) {
    const span = lessonStartEv - loaded;
    const fast = span >= SURVEY_MIN_FAST_S;
    const rate = fast ? SURVEY_SPEED : 1;
    survey = {
      fromS: loaded,
      toS: lessonStartEv,
      rate,
      muted: fast,
      frames: Math.max(1, Math.round((span / rate) * fps)),
    };
  }

  // Apply cuts: drop events inside them, shift later events.
  const cuts = (FULL_TAKE ? [] : CUTS).map((c) => ({ from: Math.max(c.from, lessonFrom), to: Math.min(c.to, lessonTo) }))
    .filter((c) => c.to > c.from)
    .sort((a, b) => a.from - b.from);
  const removedBefore = (t: number) =>
    cuts.reduce((acc, c) => acc + Math.max(0, Math.min(t, c.to) - c.from), 0);
  const inCut = (t: number) => cuts.some((c) => t >= c.from && t < c.to);
  const lessonToV = lessonTo - removedBefore(lessonTo);
  ev = ev.filter((e) => !inCut(e.t)).map((e) => ({ ...e, t: e.t - removedBefore(e.t) }));
  const bounds: number[] = [lessonFrom];
  cuts.forEach((c) => bounds.push(c.from, c.to));
  bounds.push(lessonTo);
  const segments: Plan["lesson"]["segments"] = [];
  for (let i = 0; i < bounds.length; i += 2) {
    const a = bounds[i];
    const b = bounds[i + 1];
    if (b > a) segments.push({ vFromS: a - removedBefore(a), vToS: b - removedBefore(b), srcOffsetS: removedBefore(a) });
  }

  // Zoom windows: part-intro -> your-turn
  const zooms: ZoomWindow[] = [];
  ev.forEach((e, i) => {
    if (FULL_TAKE || e.kind !== "part-intro" || e.t < lessonFrom) return;
    const next =
      ev.slice(i + 1).find((x) => x.kind === "your-turn") ??
      ev.slice(i + 1).find((x) => x.kind === "attempt-live");
    const nextIntro = ev.slice(i + 1).find((x) => x.kind === "part-intro");
    let end = next?.t ?? e.t + 6;
    if (nextIntro && end > nextIntro.t) end = nextIntro.t;
    if (end - e.t > 0.2) zooms.push({ startS: e.t, endS: end });
  });

  // Chips
  const cands: { t: number; text: string }[] = [];
  const seen = new Set<string>();
  const once = (k: string, e: TimelineEvent, text: string) => {
    if (seen.has(k)) return;
    seen.add(k);
    cands.push({ t: e.t, text });
  };
  for (const e of ev) {
    if (e.t < lessonFrom || e.t > lessonToV) continue;
    switch (e.kind) {
      case "greeting":
        if (FULL_TAKE) once("greeting", e, "Ava greets the learner and tailors the lesson");
        break;
      case "part-intro":
        once("part-intro", e, "Ava says each part and shows the tongue’s target position");
        break;
      case "pronounce":
        once("pronounce", e, "The path draws as she says it");
        break;
      case "your-turn":
        once("your-turn", e, "Your turn — the local model listens");
        break;
      case "praise":
      case "pass":
        once("pass", e, "Correct → ✓ and straight on");
        break;
      case "ready":
        once("ready", e, "Not quite? Ava gives feedback, then you try again when ready");
        break;
      case "feedback-toggle":
        if (isOn(e)) once("fb", e, "Give feedback: talk to Ava");
        break;
      case "word-complete":
        once("complete", e, "Track complete");
        break;
    }
  }
  const chips: Chip[] = [];
  let prevEnd = -Infinity;
  for (const c of cands) {
    const start = Math.max(c.t, prevEnd + CHIP_GAP_S);
    if (start - c.t > CHIP_MAX_DELAY_S) continue;
    chips.push({ text: c.text, startS: start, endS: start + CHIP_S });
    prevEnd = start + CHIP_S;
  }

  const parts: string[] = [];
  for (const e of ev) {
    if (e.kind === "part-intro" && e.part && !parts.includes(e.part)) parts.push(e.part);
  }

  const titleFrames = Math.round(TITLE_S * fps);
  const endFrames = Math.round(END_S * fps);
  const lessonFrames = Math.max(1, Math.round((lessonToV - lessonFrom) * fps));
  const scenes = survey ? 4 : 3;
  const totalFrames =
    titleFrames +
    (survey?.frames ?? 0) +
    lessonFrames +
    endFrames -
    (scenes - 1) * TRANSITION_FRAMES;

  return {
    titleFrames,
    survey,
    lesson: { fromS: lessonFrom, toS: lessonTo, frames: lessonFrames, events: ev, segments },
    endFrames,
    totalFrames,
    zooms,
    chips,
    parts: parts.length ? parts : DEFAULT_PARTS,
  };
};
