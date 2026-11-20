import React from "react";
import { AbsoluteFill, Easing, interpolate, OffthreadVideo, Sequence, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { Chip, RECORDING_ASPECT, STAGE_RECT, Timeline, ZOOM_RAMP_S, ZOOM_SCALE, ZoomWindow } from "./plan";
import { ACCENT, CREAM, NAVY, sans } from "./theme";

const FRAME_W = 1920;
const FRAME_H = 1080;
/** Top band (cream) holds chips and the progress pill; the recording sits below it. */
export const TOP_BAND = 104;
const BOTTOM_MARGIN = 22;
const BOX_H = FRAME_H - TOP_BAND - BOTTOM_MARGIN;
const BOX_W = Math.round(BOX_H * RECORDING_ASPECT);
export const BOX_LEFT = (FRAME_W - BOX_W) / 2;

const ease = Easing.inOut(Easing.cubic);

const envelope = (t: number, z: ZoomWindow) => {
  const span = z.endS - z.startS;
  const ramp = Math.min(ZOOM_RAMP_S, span / 2);
  return interpolate(t, [z.startS, z.startS + ramp, z.endS - ramp, z.endS], [0, 1, 1, 0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: ease,
  });
};

export const zoomAt = (t: number, zooms: ZoomWindow[]) =>
  zooms.reduce((m, z) => Math.max(m, envelope(t, z)), 0);

/** Recording in a rounded, shadowed 16:10 box, optionally zoomed. */
export const VideoBox: React.FC<{
  zoom: number; // 0..1
  children: React.ReactNode;
}> = ({ zoom, children }) => {
  const s = interpolate(zoom, [0, 1], [1, ZOOM_SCALE]);
  const cx = ((STAGE_RECT.x0 + STAGE_RECT.x1) / 2) * BOX_W;
  const cy = STAGE_RECT.y0 * BOX_H + BOX_H / (2 * s); // align stage top with view top
  const tx = Math.min(0, Math.max(BOX_W * (1 - s), BOX_W / 2 - s * cx));
  const ty = Math.min(0, Math.max(BOX_H * (1 - s), BOX_H / 2 - s * cy));
  return (
    <AbsoluteFill style={{ backgroundColor: CREAM, alignItems: "center", justifyContent: "flex-start", paddingTop: TOP_BAND }}>
      <div
        style={{
          width: BOX_W,
          height: BOX_H,
          overflow: "hidden",
          borderRadius: 24,
          boxShadow: "0 24px 70px rgba(31,42,68,0.28), 0 4px 14px rgba(31,42,68,0.15)",
          position: "relative",
        }}
      >
        <div
          style={{
            width: BOX_W,
            height: BOX_H,
            transformOrigin: "0 0",
            transform: `translate(${tx}px, ${ty}px) scale(${s})`,
          }}
        >
          {children}
        </div>
      </div>
    </AbsoluteFill>
  );
};

export const Clip: React.FC<{
  src: string;
  fromS: number;
  rate?: number;
  muted?: boolean;
  opacity?: number;
  volume?: number;
}> = ({ src, fromS, rate = 1, muted = false, opacity = 1, volume = 1 }) => {
  const { fps } = useVideoConfig();
  return (
    <AbsoluteFill style={{ opacity }}>
      <OffthreadVideo
        src={staticFile(src)}
        trimBefore={Math.max(0, Math.round(fromS * fps))}
        playbackRate={rate}
        muted={muted}
        volume={volume}
        style={{ width: BOX_W, height: BOX_H, objectFit: "cover" }}
      />
    </AbsoluteFill>
  );
};

/** Lesson video as consecutive source segments with short audio/video crossfades at the joints. */
export const SegmentedClip: React.FC<{
  src: string;
  segments: { vFromS: number; vToS: number; srcOffsetS: number }[];
  baseS: number;
  fade: number;
}> = ({ src, segments, baseS, fade }) => {
  const { fps } = useVideoConfig();
  const half = Math.round(fade / 2);
  return (
    <>
      {segments.map((sg, i) => {
        const first = i === 0;
        const last = i === segments.length - 1;
        const startF = Math.round((sg.vFromS - baseS) * fps) - (first ? 0 : half);
        const endF = Math.round((sg.vToS - baseS) * fps) + (last ? 0 : half);
        return (
          <Sequence key={i} from={startF} durationInFrames={Math.max(1, endF - startF)} layout="none">
            <SegmentInner
              src={src}
              fromS={sg.vFromS + sg.srcOffsetS - (first ? 0 : half / fps)}
              fadeIn={!first}
              fadeOut={!last}
              fade={fade}
              dur={endF - startF}
            />
          </Sequence>
        );
      })}
    </>
  );
};

const SegmentInner: React.FC<{
  src: string;
  fromS: number;
  fadeIn: boolean;
  fadeOut: boolean;
  fade: number;
  dur: number;
}> = ({ src, fromS, fadeIn, fadeOut, fade, dur }) => {
  const f = useCurrentFrame();
  const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;
  const inV = fadeIn ? interpolate(f, [0, fade], [0, 1], clamp) : 1;
  const outV = fadeOut ? interpolate(f, [dur - fade, dur], [1, 0], clamp) : 1;
  return <Clip src={src} fromS={fromS} opacity={inV} volume={inV * outV} />;
};

const pill: React.CSSProperties = {
  position: "absolute",
  background: "rgba(31,42,68,0.94)",
  color: "#fff",
  fontFamily: sans,
  borderRadius: 18,
  boxShadow: "0 10px 30px rgba(31,42,68,0.3)",
};

export const LowerThird: React.FC<{ text: string; startFrame?: number; endFrame?: number; bottom?: boolean }> = ({
  text,
  startFrame = 0,
  endFrame = 1e9,
  bottom,
}) => {
  const frame = useCurrentFrame();
  const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;
  const inP = interpolate(frame, [startFrame, startFrame + 9], [0, 1], { ...clamp, easing: Easing.out(Easing.cubic) });
  const outP = interpolate(frame, [endFrame - 9, endFrame], [1, 0], clamp);
  const o = Math.min(inP, outP);
  if (o <= 0) return null;
  return (
    <div
      style={{
        ...pill,
        left: BOX_LEFT,
        ...(bottom ? { bottom: 48 } : { top: 14 }),
        padding: "14px 28px",
        fontSize: 32,
        fontWeight: 500,
        borderLeft: `8px solid ${ACCENT}`,
        opacity: o,
        transform: `translateX(${(1 - inP) * -40}px)`,
        maxWidth: 1150,
      }}
    >
      {text}
    </div>
  );
};

export const SurveyLabel: React.FC = () => (
  <AbsoluteFill>
    <LowerThird text="Ava tailors the lesson to the learner" startFrame={12} />
  </AbsoluteFill>
);

const Progress: React.FC<{ parts: string[]; tl: Timeline; t: number; complete: boolean }> = ({ parts, tl, t, complete }) => {
  const intros = tl.events.filter((e) => e.kind === "part-intro" && e.t <= t);
  const current = intros.length ? intros[intros.length - 1].part : undefined;
  const passed = new Set(tl.events.filter((e) => e.kind === "pass" && e.t <= t && e.part).map((e) => e.part));
  const curIdx = current ? parts.indexOf(current) : -1;
  return (
    <div style={{ ...pill, right: BOX_LEFT, top: 14, padding: "10px 22px", display: "flex", gap: 14, alignItems: "center", fontSize: 30 }}>
      {parts.map((p, i) => {
        const done = complete || passed.has(p) || i < curIdx;
        const active = !complete && i === curIdx;
        return (
          <React.Fragment key={p}>
            {i > 0 && <span style={{ opacity: 0.4 }}>·</span>}
            <span
              style={{
                fontWeight: 600,
                padding: "2px 14px",
                borderRadius: 12,
                background: active ? ACCENT : "transparent",
                color: active ? "#fff" : done ? "#9fd3a8" : "rgba(255,255,255,0.55)",
              }}
            >
              {p}
              {done && !active ? " ✓" : ""}
            </span>
          </React.Fragment>
        );
      })}
    </div>
  );
};

export const LessonOverlays: React.FC<{ tl: Timeline; chips: Chip[]; parts: string[]; fromS: number }> = ({ tl, chips, parts, fromS }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = fromS + frame / fps;
  const complete = tl.events.some((e) => e.kind === "word-complete" && e.t <= t);
  return (
    <AbsoluteFill style={{ color: NAVY }}>
      {chips.map((c) => (
        <LowerThird
          key={c.startS}
          text={c.text}
          startFrame={Math.round((c.startS - fromS) * fps)}
          endFrame={Math.round((c.endS - fromS) * fps)}
        />
      ))}
      <Progress parts={parts} tl={tl} t={t} complete={complete} />
    </AbsoluteFill>
  );
};
