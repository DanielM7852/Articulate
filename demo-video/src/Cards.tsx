import React from "react";
import { AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { CREAM, NAVY, ACCENT, serif, sans } from "./theme";

const useIn = (delay: number) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const p = spring({ frame: frame - delay, fps, config: { damping: 200 } });
  return { opacity: p, transform: `translateY(${interpolate(p, [0, 1], [24, 0])}px)` };
};

const TAGLINE = "A visual speech coach for deaf and hard-of-hearing learners";

const Base: React.FC<{ children: React.ReactNode }> = ({ children }) => (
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
    {children}
  </AbsoluteFill>
);

export const TitleCard: React.FC = () => {
  const a = useIn(0);
  const b = useIn(8);
  const c = useIn(14);
  return (
    <Base>
      <div style={{ fontFamily: serif, fontSize: 168, fontWeight: 600, letterSpacing: -3, ...a }}>
        Articulate
      </div>
      <div style={{ width: 120, height: 4, background: ACCENT, borderRadius: 2, margin: "28px 0", ...b }} />
      <div style={{ fontSize: 44, maxWidth: 1300, lineHeight: 1.35, ...c }}>{TAGLINE}</div>
    </Base>
  );
};

export const EndCard: React.FC = () => {
  const a = useIn(0);
  const b = useIn(8);
  const c = useIn(18);
  const d = useIn(26);
  return (
    <Base>
      <div style={{ fontFamily: serif, fontSize: 128, fontWeight: 600, letterSpacing: -2, ...a }}>
        Articulate
      </div>
      <div style={{ fontSize: 40, maxWidth: 1300, marginTop: 16, ...b }}>{TAGLINE}</div>
      <div style={{ fontSize: 32, marginTop: 80, fontWeight: 500, ...c }}>
        Built with Claude · Cartesia · SpacetimeDB · SPARC · MediaPipe
      </div>
      <div style={{ fontSize: 34, marginTop: 36, color: ACCENT, fontWeight: 600, ...d }}>
        github.com/DanielM7852/Articulate
      </div>
    </Base>
  );
};
