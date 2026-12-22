import React from 'react';
import {interpolate, spring, useCurrentFrame, useVideoConfig, Easing} from 'remotion';
import {Card, InOut, Label, Sfx, Stage, T, useEnterExit} from './theme';

export type ClockProps = {from?: string; to?: string; flipAt?: number; label?: string; caption?: string};

/** Uhr-Pille: zeigt `from` (z. B. 23:59), springt bei `flipAt` auf `to` und zeigt das Label. */
export const Clock: React.FC<ClockProps> = ({from = '23:59', to = '00:00', flipAt = 40, label = 'Tag 1 startet', caption = 'Mekka · Ortszeit'}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const {style} = useEnterExit(0);
  const flip = spring({frame: frame - flipAt, fps, config: {damping: 15, stiffness: 160}});
  const after = frame >= flipAt;
  const colon = after ? 1 : 0.35 + 0.65 * (Math.floor(frame / (fps / 2)) % 2);
  const ticks = Array.from({length: Math.floor(flipAt / fps) + 1}, (_, i) => flipAt - (i + 1) * fps).filter((f) => f > 6);
  const glow = interpolate(frame, [flipAt, flipAt + 10, flipAt + 40], [0, 1, 0.45], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  const digit = (s: string, color: string, y: number, o: number) => (
    <div style={{position: 'absolute', inset: 0, display: 'flex', justifyContent: 'center', alignItems: 'center', transform: `translateY(${y}px)`, opacity: o, color}}>
      {s.split(':')[0]}<span style={{opacity: colon, margin: '0 10px'}}>:</span>{s.split(':')[1]}
    </div>
  );
  const labelIn = spring({frame: frame - flipAt - 6, fps, config: {damping: 14, stiffness: 140}});
  return (
    <Stage top={1000} left={380} width={1400}>
      <InOut />
      {ticks.map((f) => <Sfx key={f} name="tick" at={f} volume={0.5} />)}
      <Sfx name="impact" at={flipAt} volume={0.55} />
      <Sfx name="shimmer" at={flipAt + 2} volume={0.5} />
      <Card style={{...style, textAlign: 'center'}} glow={after ? `rgba(255,214,10,${0.35 * glow})` : undefined}>
        <Label>{caption}</Label>
        <div style={{position: 'relative', height: 300, marginTop: 20, overflow: 'hidden', fontSize: 280, fontWeight: 900, fontVariantNumeric: 'tabular-nums', letterSpacing: 4}}>
          {digit(from, T.white, -flip * 300, 1 - flip)}
          {digit(to, T.yellow, (1 - flip) * 300, flip)}
        </div>
        <div style={{height: 110, marginTop: 10, overflow: 'hidden'}}>
          <div style={{fontSize: 84, fontWeight: 900, letterSpacing: 6, textTransform: 'uppercase', color: T.yellow,
            opacity: labelIn, transform: `translateY(${(1 - labelIn) * 80}px)`, textShadow: `0 0 ${40 * glow}px ${T.yellow}`}}>{label}</div>
        </div>
      </Card>
    </Stage>
  );
};
