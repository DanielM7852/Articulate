import React from "react";
import {
  AbsoluteFill,
  interpolate,
  OffthreadVideo,
  Sequence,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import { linearTiming, TransitionSeries } from "@remotion/transitions";
import { fade } from "@remotion/transitions/fade";
import { TRANSITION_FRAMES } from "../plan";
import { EndCard } from "../Cards";
import { LowerThird, TOP_BAND } from "../Lesson";
import { ACCENT, CREAM, NAVY, sans, serif } from "../theme";
import { CUT_FADE_FRAMES, ExtrasChip, ExtrasPlan, ExtrasZoom, SRC_H, SRC_W, Timelines, zoomTransform } from "./extrasPlan";

export type ExtrasProps = {
  timelines: Timelines | null;
  plan: ExtrasPlan | null;
};

const BOX_H = 1080 - TOP_BAND - 22;
const BOX_W = Math.round((BOX_H * SRC_W) / SRC_H);

const useIn = (delay: number) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const p = spring({ frame: frame - delay, fps, config: { damping: 200 } });
  return { opacity: p, transform: `translateY(${interpolate(p, [0, 1], [24, 0])}px)` };
};

const ExtrasTitle: React.FC<{ withRecap: boolean }> = ({ withRecap }) => {
  const a = useIn(0);
  const b = useIn(8);
  const c = useIn(16);
  const d = useIn(24);
  return (
    <AbsoluteFill
      style={{
        backgroundColor: CREAM,
        color: NAVY,
        alignItems: "center",
        justifyContent: "center",
        textAlign: "center",
        fontFamily: sans,
      }}
    >
      <div style={{ fontFamily: serif, fontSize: 56, fontWeight: 600, letterSpacing: -1, color: ACCENT, ...a }}>
        Articulate
      </div>
      <div style={{ fontFamily: serif, fontSize: 132, fontWeight: 600, letterSpacing: -2, marginTop: 8, ...b }}>
        Behind the lesson
      </div>
      <div style={{ width: 120, height: 4, background: ACCENT, borderRadius: 2, margin: "28px 0", ...c }} />
      <div style={{ fontSize: 42, maxWidth: 1300, lineHeight: 1.35, ...d }}>
        {withRecap
          ? "The teaching console and the recap Claude writes after every session"
          : "The teaching console: the live system and the school"}
      </div>
    </AbsoluteFill>
  );
};

const Frame: React.FC<{ children: React.ReactNode }> = ({ children }) => (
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
      {children}
    </div>
  </AbsoluteFill>
);

const Vid: React.FC<{ src: string; fromS: number }> = ({ src, fromS }) => {
  const { fps } = useVideoConfig();
  return (
    <OffthreadVideo
      src={staticFile(src)}
      trimBefore={Math.max(0, Math.round(fromS * fps))}
      muted
      style={{ width: BOX_W, height: BOX_H, objectFit: "cover", display: "block" }}
    />
  );
};

const Chips: React.FC<{ chips: ExtrasChip[] }> = ({ chips }) => {
  const { fps } = useVideoConfig();
  return (
    <AbsoluteFill>
      {chips.map((c) => (
        <LowerThird
          key={c.startS}
          text={c.text}
          startFrame={Math.round(c.startS * fps)}
          endFrame={Math.round(c.endS * fps)}
        />
      ))}
    </AbsoluteFill>
  );
};

const ZoomClip: React.FC<{ src: string; fromS: number; zooms: ExtrasZoom[]; chips: ExtrasChip[] }> = ({
  src,
  fromS,
  zooms,
  chips,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const { s, tx, ty } = zoomTransform(frame / fps, zooms, BOX_W, BOX_H);
  return (
    <AbsoluteFill>
      <Frame>
        <div
          style={{ width: BOX_W, height: BOX_H, transformOrigin: "0 0", transform: `translate(${tx}px, ${ty}px) scale(${s})` }}
        >
          <Vid src={src} fromS={fromS} />
        </div>
      </Frame>
      <Chips chips={chips} />
    </AbsoluteFill>
  );
};

const RecapScene: React.FC<{ plan: NonNullable<ExtrasPlan["recap"]> }> = ({ plan }) => {
  const frame = useCurrentFrame();
  const aOpacity = plan.b
    ? interpolate(frame, [plan.a.frames - CUT_FADE_FRAMES / 2, plan.a.frames], [1, 0], {
        extrapolateLeft: "clamp",
        extrapolateRight: "clamp",
      })
    : 1;
  return (
    <AbsoluteFill>
      <Frame>
        {plan.b && (
          <Sequence from={plan.b.startFrame} durationInFrames={plan.b.frames} layout="none">
            <Vid src="extras/recap.mp4" fromS={plan.b.fromS} />
          </Sequence>
        )}
        <Sequence durationInFrames={plan.a.frames} layout="none">
          <AbsoluteFill style={{ opacity: aOpacity }}>
            <Vid src="extras/recap.mp4" fromS={plan.a.fromS} />
          </AbsoluteFill>
        </Sequence>
      </Frame>
      <Chips chips={plan.chips} />
    </AbsoluteFill>
  );
};

export const Extras: React.FC<ExtrasProps> = ({ plan }) => {
  if (!plan) return <AbsoluteFill style={{ background: CREAM }} />;
  const timing = linearTiming({ durationInFrames: TRANSITION_FRAMES });
  const items: React.ReactNode[] = [];
  const add = (key: string, node: React.ReactNode, frames: number) => {
    if (items.length) items.push(<TransitionSeries.Transition key={`${key}-t`} presentation={fade()} timing={timing} />);
    items.push(
      <TransitionSeries.Sequence key={key} name={key} durationInFrames={frames}>
        {node}
      </TransitionSeries.Sequence>,
    );
  };
  add("title", <ExtrasTitle withRecap={!!plan.recap} />, plan.titleFrames);
  add(
    "live",
    <ZoomClip src="extras/live.mp4" fromS={plan.live.fromS} zooms={plan.live.zooms} chips={plan.live.chips} />,
    plan.live.frames,
  );
  add(
    "school",
    <ZoomClip src="extras/school.mp4" fromS={plan.school.fromS} zooms={plan.school.zooms} chips={plan.school.chips} />,
    plan.school.frames,
  );
  if (plan.recap) add("recap", <RecapScene plan={plan.recap} />, plan.recap.frames);
  add("end", <EndCard />, plan.endFrames);
  return <TransitionSeries>{items}</TransitionSeries>;
};
