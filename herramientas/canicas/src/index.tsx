import React from 'react';
import {Composition, registerRoot} from 'remotion';
import {Escena, Props} from './Escena';
registerRoot(() => <Composition id="Canicas" component={Escena} width={1080} height={1920} fps={60} durationInFrames={600} calculateMetadata={({props}) => ({durationInFrames: props.cuadros ?? 600, width: props.ancho ?? 1080, height: (props.ancho ?? 1080) * 16 / 9})} defaultProps={{muestras: 16, detalle: 1, desde: 1152} as Props} />);
