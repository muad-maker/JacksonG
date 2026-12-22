import React from 'react';
import {spring, useCurrentFrame, useVideoConfig} from 'remotion';
import {Card, InOut, Label, Sfx, Stage, T, useEnterExit} from './theme';

export type CalendarProps = {day: number; results: string; total?: number; footer?: string};

/** 100-Tage-Raster ("Daily Activity"): g = geschafft (grün), r = verpasst (rot), heute = gelber Ring. */
export const Calendar: React.FC<CalendarProps> = ({day, results, total = 100, footer}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const {style} = useEnterExit(0);
  const green = [...results].filter((c) => c === 'g').length;
  const streak = (() => { let s = 0; for (let i = results.length - 1; i >= 0 && results[i] === 'g'; i--) s++; return s; })();
  return (
    <Stage top={820}>
      <InOut />
      <Sfx name="riser" at={6} volume={0.4} />
      <Sfx name="shimmer" at={52} volume={0.45} />
      <Card style={style}>
        <div style={{display: 'flex', justifyContent: 'space-between', alignItems: 'baseline'}}>
          <Label>Road to Prime</Label>
          <div style={{fontSize: 56, fontWeight: 800, color: T.yellow}}>Tag {day}</div>
        </div>
        <div style={{marginTop: 48, display: 'grid', gridTemplateColumns: 'repeat(10, 1fr)', gap: 22}}>
          {Array.from({length: total}).map((_, i) => {
            const s = spring({frame: frame - 8 - i * 0.45, fps, config: {damping: 14, stiffness: 200}});
            const r = results[i];
            const today = i === day - 1;
            const bg = r === 'g' ? T.green : r === 'r' ? T.red : 'rgba(255,255,255,0.10)';
            const pulse = today ? 0.6 + 0.4 * Math.sin(frame / 5) : 0;
            return (
              <div key={i} style={{aspectRatio: '1', borderRadius: '50%', background: today && !r ? 'transparent' : bg, transform: `scale(${s})`,
                border: today ? `7px solid ${T.yellow}` : 'none', boxShadow: today ? `0 0 ${30 + 30 * pulse}px ${T.yellow}` : r === 'g' ? `0 0 18px ${T.green}66` : 'none'}} />
            );
          })}
        </div>
        {footer ? (
          <div style={{marginTop: 48, fontSize: 64, fontWeight: 800, textAlign: 'center', letterSpacing: 2}}>{footer}</div>
        ) : (
          <div style={{marginTop: 48, display: 'flex', gap: 60, fontSize: 56, fontWeight: 700}}>
            <span><span style={{color: T.green}}>●</span> {green} geschafft</span>
            <span style={{color: T.muted}}>🔥 Streak {streak}</span>
          </div>
        )}
      </Card>
    </Stage>
  );
};
