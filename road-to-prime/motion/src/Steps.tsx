import React from 'react';
import {interpolate, spring, useCurrentFrame, useVideoConfig} from 'remotion';
import {Card, Check, Cross, InOut, Label, ShoeIcon, Sfx, Stage, T, fmt, frameAt, useCount, useEnterExit} from './theme';

export type StepsProps = {steps: number; goal?: number};

/** Schritte-Widget: zählt hoch, 10 Segmente füllen sich, am Ende grün (Ziel) oder rot. */
export const Steps: React.FC<StepsProps> = ({steps, goal = 10000}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const {style} = useEnterExit(0);
  const count = useCount(steps, 10, 70);
  const reached = steps >= goal;
  const finished = frame >= 72;
  const accent = finished ? (reached ? T.green : T.red) : T.yellow;
  const pop = spring({frame: frame - 72, fps, config: {damping: 10, stiffness: 160}});
  const segs = 10;
  const ratio = Math.min(count / goal, 1);
  return (
    <Stage>
      <InOut />
      {Array.from({length: segs}).map((_, i) => {
        const p = ((i + 1) / segs) * (goal / steps);
        return p <= 1 ? <Sfx key={i} name="tick" at={frameAt(p, 10, 70)} volume={0.28 + i * 0.03} /> : null;
      })}
      <Sfx name={reached ? 'success' : 'fail'} at={72} volume={0.7} />
      <Card style={style} glow={finished ? `${accent}33` : undefined}>
        <div style={{display: 'flex', alignItems: 'center', justifyContent: 'space-between'}}>
          <div style={{display: 'flex', alignItems: 'center', gap: 28}}>
            <ShoeIcon size={84} color={accent} />
            <Label>Schritte</Label>
          </div>
          <div style={{width: 120, height: 120, borderRadius: 60, display: 'flex', alignItems: 'center', justifyContent: 'center', background: `${accent}22`, transform: `scale(${finished ? pop : 0})`}}>
            {reached ? <Check size={84} color={T.green} /> : <Cross size={76} color={T.red} />}
          </div>
        </div>
        <div style={{marginTop: 36, display: 'flex', alignItems: 'baseline', gap: 28}}>
          <div style={{fontSize: 250, fontWeight: 900, letterSpacing: -6, fontVariantNumeric: 'tabular-nums', lineHeight: 1}}>{fmt(count)}</div>
          <div style={{fontSize: 64, fontWeight: 700, color: T.muted}}>/ {fmt(goal)}</div>
        </div>
        <div style={{marginTop: 56, display: 'flex', gap: 18}}>
          {Array.from({length: segs}).map((_, i) => {
            const segFill = Math.max(0, Math.min(1, ratio * segs - i));
            return (
              <div key={i} style={{flex: 1, height: 110, borderRadius: 26, background: 'rgba(255,255,255,0.10)', overflow: 'hidden', display: 'flex', alignItems: 'flex-end'}}>
                <div style={{width: '100%', height: `${segFill * 100}%`, background: accent, borderRadius: 26, boxShadow: segFill > 0 ? `0 0 30px ${accent}88` : 'none'}} />
              </div>
            );
          })}
        </div>
        <div style={{marginTop: 40, fontSize: 56, fontWeight: 700, color: finished ? accent : T.muted, opacity: interpolate(frame, [72, 82], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'})}}>
          {reached ? 'Ziel geschafft' : `Noch ${fmt(goal - steps)} Schritte gefehlt`}
        </div>
      </Card>
    </Stage>
  );
};
