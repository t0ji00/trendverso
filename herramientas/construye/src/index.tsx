import React from 'react';
import {Composition, registerRoot} from 'remotion';
import {Escena, Props} from './Escena';
registerRoot(() => <Composition id="Construye" component={Escena} width={1080} height={1920} fps={60} durationInFrames={600} calculateMetadata={({props}) => ({durationInFrames: props.lista?.length ?? props.cuadros ?? 600, width: props.ancho ?? 1080, height: props.alto ?? Math.round((props.ancho ?? 1080) * 16 / 9)})} defaultProps={{muestras: 20, desde: 0} as Props} />);
