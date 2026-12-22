import React from 'react';
import {interpolate, spring, useCurrentFrame, useVideoConfig} from 'remotion';
import {Card, FlameIcon, InOut, Label, Sfx, Stage, T, fmt, useCount, useEnterExit} from './theme';

export type Meal = {name: string; kcal: number};
export type CaloriesProps = {eaten: number; goal?: number; meals?: Meal[]; protein?: number};

/** Kalorien-Widget: leuchtender Ring (Opal-Stil) + Mahlzeiten, die nacheinander reinkommen. */
export const Calories: React.FC<CaloriesProps> = ({eaten, goal = 2300, meals = [], protein}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const {style} = useEnterExit(0);
  const count = useCount(eaten, 12, 70);
  const over = eaten > goal;
  const accent = over ? T.red : T.yellow;
  const r = 270, c = 2 * Math.PI * r;
  const ratio = Math.min(count / goal, 1);
  return (
    <Stage>
      <InOut />
      {meals.map((_, i) => <Sfx key={i} name="pop" at={20 + i * 9} volume={0.45} />)}
      {protein !== undefined && <Sfx name="tick" at={60} volume={0.4} />}
      <Sfx name={over ? 'fail' : 'shimmer'} at={70} volume={over ? 0.6 : 0.4} />
      <Card style={style}>
        <div style={{display: 'flex', alignItems: 'center', gap: 28}}>
          <FlameIcon size={80} color={accent} />
          <Label>Kalorien heute</Label>
        </div>
        <div style={{display: 'flex', alignItems: 'center', gap: 72, marginTop: 48}}>
          <div style={{position: 'relative', width: 640, height: 640, flexShrink: 0}}>
            <svg width={640} height={640} style={{transform: 'rotate(-90deg)', filter: `drop-shadow(0 0 30px ${accent}99)`}}>
              <circle cx={320} cy={320} r={r} stroke="rgba(255,255,255,0.10)" strokeWidth={44} fill="none" />
              <circle cx={320} cy={320} r={r} stroke={accent} strokeWidth={44} fill="none" strokeLinecap="round" strokeDasharray={c} strokeDashoffset={c * (1 - ratio)} />
            </svg>
            <div style={{position: 'absolute', inset: 0, display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center'}}>
              <div style={{fontSize: 118, fontWeight: 900, fontVariantNumeric: 'tabular-nums', lineHeight: 1}}>{fmt(count)}</div>
              <div style={{fontSize: 48, fontWeight: 700, color: T.muted, marginTop: 10}}>von {fmt(goal)} kcal</div>
            </div>
          </div>
          <div style={{flex: 1, display: 'flex', flexDirection: 'column', gap: 26}}>
            {meals.map((m, i) => {
              const s = spring({frame: frame - 20 - i * 9, fps, config: {damping: 14}});
              return (
                <div key={i} style={{opacity: s, transform: `translateX(${(1 - s) * 60}px)`, display: 'flex', justifyContent: 'space-between', alignItems: 'center', background: 'rgba(255,255,255,0.07)', borderRadius: 36, padding: '28px 36px', fontSize: 52, fontWeight: 700}}>
                  <span>{m.name}</span>
                  <span style={{color: T.muted, fontVariantNumeric: 'tabular-nums'}}>{fmt(m.kcal)}</span>
                </div>
              );
            })}
            {protein !== undefined && (
              <div style={{fontSize: 52, fontWeight: 800, color: T.green, opacity: interpolate(frame, [60, 72], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'})}}>
                {protein} g Eiweiß
              </div>
            )}
          </div>
        </div>
      </Card>
    </Stage>
  );
};
