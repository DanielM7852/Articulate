import { CalculateMetadataFunction, Composition, staticFile } from "remotion";
import { Demo, DemoProps } from "./Demo";
import { Extras, ExtrasProps } from "./extras/Extras";
import { ExtrasTimeline, Timelines, buildExtrasPlan } from "./extras/extrasPlan";
import { CLIPS, FPS, Timeline, buildPlan } from "./plan";

const calculateMetadata: CalculateMetadataFunction<DemoProps> = async ({ props, abortSignal }) => {
  const file = CLIPS[props.clip].timeline;
  const res = await fetch(staticFile(file), { signal: abortSignal });
  if (!res.ok) throw new Error(`Timeline public/${file} not found (clip="${props.clip}")`);
  const timeline = (await res.json()) as Timeline;
  const plan = buildPlan(timeline, FPS);
  return {
    durationInFrames: plan.totalFrames,
    props: { ...props, timeline },
    defaultOutName: "demo",
  };
};

const loadExtrasTimeline = async (name: string, signal: AbortSignal): Promise<ExtrasTimeline> => {
  const file = `extras/${name}-timeline.json`;
  const res = await fetch(staticFile(file), { signal });
  if (!res.ok) throw new Error(`Timeline public/${file} not found`);
  return (await res.json()) as ExtrasTimeline;
};

const calculateExtras: CalculateMetadataFunction<ExtrasProps> = async ({ props, abortSignal }) => {
  const timelines: Timelines = {
    live: await loadExtrasTimeline("live", abortSignal),
    school: await loadExtrasTimeline("school", abortSignal),
    recap: await loadExtrasTimeline("recap", abortSignal),
  };
  const plan = buildExtrasPlan(timelines, FPS);
  return {
    durationInFrames: plan.totalFrames,
    props: { ...props, timelines, plan },
    defaultOutName: "extras",
  };
};

export const RemotionRoot: React.FC = () => {
  return (
    <>
      <Composition
        id="Demo"
        component={Demo}
        durationInFrames={300}
        fps={FPS}
        width={1920}
        height={1080}
        defaultProps={{ clip: "demo", timeline: null } satisfies DemoProps}
        calculateMetadata={calculateMetadata}
      />
      <Composition
        id="Extras"
        component={Extras}
        durationInFrames={300}
        fps={FPS}
        width={1920}
        height={1080}
        defaultProps={{ timelines: null, plan: null } satisfies ExtrasProps}
        calculateMetadata={calculateExtras}
      />
    </>
  );
};
