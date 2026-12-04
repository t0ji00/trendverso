import React from "react";
import { Composition, staticFile } from "remotion";
import { Video, Plan } from "./Video";
import { Miniatura } from "./Miniatura";
import { Libre } from "./libre/Actual";
export const Root: React.FC = () => (
  <>
  <Composition
    id="Video"
    component={Video as any}
    width={1080}
    height={1920}
    fps={30}
    durationInFrames={300}
    defaultProps={{ planFile: "plan.json" } as any}
    calculateMetadata={async ({ props }: any) => {
      const plan: Plan = await fetch(staticFile(props.planFile || "plan.json")).then((r) => r.json());
      return { durationInFrames: Math.ceil(plan.duracion * 30), props: { ...props, plan } };
    }}
  />
  <Composition id="Miniatura" component={Miniatura as any} width={1080} height={1920} fps={30} durationInFrames={1}
    defaultProps={{ ancho: 1080, alto: 1920, texto: "TRENDVERSO", resaltar: [], insignia: "", personajes: [] } as any}
    calculateMetadata={async ({ props }: any) => ({ width: props.ancho, height: props.alto })} />
  <Composition id="Libre" component={Libre as any} width={1080} height={1920} fps={30} durationInFrames={300}
    defaultProps={{ planFile: "plan.json" } as any}
    calculateMetadata={async ({ props }: any) => {
      const plan = await fetch(staticFile(props.planFile)).then((r) => r.json());
      return { durationInFrames: Math.ceil(plan.duracion * 30), props: { ...props, plan } };
    }} />
  </>
);
