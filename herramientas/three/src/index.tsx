import React from 'react';
import {Composition, registerRoot} from 'remotion';
import {Escena, Props} from './Escena';
registerRoot(() => <>
  <Composition id="Video" component={Escena} width={1080} height={1920} fps={30} durationInFrames={300} defaultProps={{muestras: 32, tomas: {T01: [0, 1]}} as unknown as Props}
    calculateMetadata={({props}) => ({durationInFrames: Math.round(Math.max(...Object.values(props.tomas).map((x) => x[1])) * 30)})} />
  <Composition id="Vista" component={Escena} width={1080} height={1920} fps={30} durationInFrames={1} defaultProps={{muestras: 8, tomas: {T01: [0, 1]}, momentos: [1]} as unknown as Props}
    calculateMetadata={({props}) => ({durationInFrames: Math.max(1, (props.momentos ?? []).length)})} />
</>);
