import React from 'react';
import {Composition} from 'remotion';
import {Header} from './Header';
import {Steps} from './Steps';
import {Calories} from './Calories';
import {Challenge} from './Challenge';
import {Calendar} from './Calendar';
import {Weight} from './Weight';
import {Clock} from './Clock';
import {Rules} from './Rules';

// 4K hochkant, 30 fps. Props werden beim Rendern per --props überschrieben.
const V = {width: 2160, height: 3840, fps: 30};
// fps und Länge lassen sich per Props überschreiben ({"fps": 25, "frames": 120}), damit Grafiken zur Kamera passen.
const meta = ({props}: {props: Record<string, unknown>}) => ({
  fps: typeof props.fps === 'number' ? props.fps : 30,
  ...(typeof props.frames === 'number' ? {durationInFrames: props.frames} : {}),
});

export const Root: React.FC = () => (
  <>
    <Composition id="Header" component={Header} durationInFrames={105} {...V} calculateMetadata={meta} defaultProps={{day: 1, total: 100}} />
    <Composition id="Steps" component={Steps} durationInFrames={135} {...V} calculateMetadata={meta} defaultProps={{steps: 10432, goal: 10000}} />
    <Composition id="Calories" component={Calories} durationInFrames={150} {...V} calculateMetadata={meta}
      defaultProps={{eaten: 2150, goal: 2300, protein: 145, meals: [{name: 'Frühstück', kcal: 420}, {name: 'Mittag', kcal: 680}, {name: 'Abend', kcal: 610}, {name: 'Snack', kcal: 140}]}} />
    <Composition id="Challenge" component={Challenge} durationInFrames={135} {...V} calculateMetadata={meta} defaultProps={{title: 'Kein Zucker heute', success: true, revealAt: 45}} />
    <Composition id="Calendar" component={Calendar} durationInFrames={150} {...V} calculateMetadata={meta} defaultProps={{day: 12, results: 'gggggrgggg g'.replace(/ /g, '')}} />
    <Composition id="Weight" component={Weight} durationInFrames={135} {...V} calculateMetadata={meta} defaultProps={{weights: [104.2, 103.1, 102.6, 101.4]}} />
    <Composition id="Clock" component={Clock} durationInFrames={110} {...V} calculateMetadata={meta} defaultProps={{from: '23:59', to: '00:00', flipAt: 40}} />
    <Composition id="Rules" component={Rules} durationInFrames={150} {...V} calculateMetadata={meta}
      defaultProps={{items: [{icon: 'steps', text: '10.000 Schritte', at: 10}, {icon: 'kcal', text: '2.300 kcal', at: 40}, {icon: 'sport', text: 'Sport', sub: 'wenn möglich', at: 70}]}} />
  </>
);
