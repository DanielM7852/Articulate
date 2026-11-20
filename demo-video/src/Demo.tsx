import React from "react";
import { AbsoluteFill, useCurrentFrame, useVideoConfig } from "remotion";
import { linearTiming, TransitionSeries } from "@remotion/transitions";
import { fade } from "@remotion/transitions/fade";
import { CLIPS, ClipChoice, Timeline, buildPlan, TRANSITION_FRAMES, CUT_FADE_FRAMES } from "./plan";
import { EndCard, TitleCard } from "./Cards";
import { Clip, LessonOverlays, SegmentedClip, SurveyLabel, VideoBox, zoomAt } from "./Lesson";

export type DemoProps = {
  clip: ClipChoice;
  timeline: Timeline | null;
};

const SurveyScene: React.FC<{ src: string; fromS: number; rate: number; muted: boolean }> = (p) => (
  <AbsoluteFill>
    <VideoBox zoom={0}>
      <Clip src={p.src} fromS={p.fromS} rate={p.rate} muted={p.muted} />
    </VideoBox>
    <SurveyLabel />
  </AbsoluteFill>
);

const LessonScene: React.FC<{ src: string; tl: Timeline }> = ({ src, tl }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const plan = buildPlan(tl, fps);
  const fromS = plan.lesson.fromS;
  const zoom = zoomAt(fromS + frame / fps, plan.zooms);
  return (
    <AbsoluteFill>
      <VideoBox zoom={zoom}>
        <SegmentedClip src={src} segments={plan.lesson.segments} baseS={fromS} fade={CUT_FADE_FRAMES} />
      </VideoBox>
      <LessonOverlays tl={{ ...tl, events: plan.lesson.events }} chips={plan.chips} parts={plan.parts} fromS={fromS} />
    </AbsoluteFill>
  );
};

export const Demo: React.FC<DemoProps> = ({ clip, timeline }) => {
  const { fps } = useVideoConfig();
  if (!timeline) return <AbsoluteFill style={{ background: "#FAF7F0" }} />;
  const plan = buildPlan(timeline, fps);
  const src = CLIPS[clip].video;
  const timing = linearTiming({ durationInFrames: TRANSITION_FRAMES });
  const items: React.ReactNode[] = [];
  const add = (key: string, node: React.ReactNode, frames: number) => {
    if (items.length) {
      items.push(<TransitionSeries.Transition key={`${key}-t`} presentation={fade()} timing={timing} />);
    }
    items.push(
      <TransitionSeries.Sequence key={key} name={key} durationInFrames={frames}>
        {node}
      </TransitionSeries.Sequence>,
    );
  };
  add("title", <TitleCard />, plan.titleFrames);
  if (plan.survey) {
    add(
      "survey",
      <SurveyScene src={src} fromS={plan.survey.fromS} rate={plan.survey.rate} muted={plan.survey.muted} />,
      plan.survey.frames,
    );
  }
  add("lesson", <LessonScene src={src} tl={timeline} />, plan.lesson.frames);
  add("end", <EndCard />, plan.endFrames);
  return <TransitionSeries>{items}</TransitionSeries>;
};
