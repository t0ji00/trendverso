// Plantilla vacía del animador libre. El agente la reemplaza en cada video y el pipeline la restaura al terminar.
import React from "react";
import { AbsoluteFill } from "remotion";
export const Libre: React.FC<{ plan: any }> = () => <AbsoluteFill style={{ background: "#000" }} />;
