import { loadFont as loadSerif } from "@remotion/google-fonts/Fraunces";
import { loadFont as loadSans } from "@remotion/google-fonts/Inter";

export const serif = loadSerif("normal", { weights: ["600"], subsets: ["latin"] }).fontFamily;
export const sans = loadSans("normal", { weights: ["400", "500", "600"], subsets: ["latin"] }).fontFamily;

export const CREAM = "#FAF7F0";
export const NAVY = "#1F2A44";
export const ACCENT = "#3B6FD4";
