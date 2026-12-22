import React from 'react';
import {Composition} from 'remotion';
import {Header} from './Header';
import {Steps} from './Steps';
import {Calories} from './Calories';
import {Challenge} from './Challenge';
import {Calendar} from './Calendar';
import {Weight} from './Weight';

// 4K hochkant, 30 fps. Props werden beim Rendern per --props überschrieben.
const V = {width: 2160, height: 3840, fps: 30};

export const Root: React.FC = () => (
  <>
    <Composition id="Header" component={Header} durationInFrames={105} {...V} defaultProps={{day: 1, total: 100}} />
    <Composition id="Steps" component={Steps} durationInFrames={135} {...V} defaultProps={{steps: 10432, goal: 10000}} />
    <Composition id="Calories" component={Calories} durationInFrames={150} {...V}
      defaultProps={{eaten: 1850, goal: 2200, protein: 145, meals: [{name: 'Frühstück', kcal: 420}, {name: 'Mittag', kcal: 680}, {name: 'Abend', kcal: 610}, {name: 'Snack', kcal: 140}]}} />
    <Composition id="Challenge" component={Challenge} durationInFrames={135} {...V} defaultProps={{title: 'Kein Zucker heute', success: true, revealAt: 45}} />
    <Composition id="Calendar" component={Calendar} durationInFrames={150} {...V} defaultProps={{day: 12, results: 'gggggrgggg g'.replace(/ /g, '')}} />
    <Composition id="Weight" component={Weight} durationInFrames={135} {...V} defaultProps={{weights: [104.2, 103.1, 102.6, 101.4]}} />
  </>
);
