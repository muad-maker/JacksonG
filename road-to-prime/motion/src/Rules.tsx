import React from 'react';
import {spring, useCurrentFrame, useVideoConfig} from 'remotion';
import {Card, FlameIcon, InOut, Label, Sfx, ShoeIcon, Stage, T, useEnterExit} from './theme';

type Item = {icon: 'steps' | 'kcal' | 'sport'; text: string; sub?: string; at: number};
export type RulesProps = {title?: string; items: Item[]};

const Dumbbell: React.FC<{size: number; color: string}> = ({size, color}) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill={color}>
    <rect x="1.5" y="9" width="3" height="6" rx="1" /><rect x="4.5" y="6.5" width="3" height="11" rx="1" />
    <rect x="7.5" y="10.8" width="9" height="2.4" rx="1" />
    <rect x="16.5" y="6.5" width="3" height="11" rx="1" /><rect x="19.5" y="9" width="3" height="6" rx="1" />
  </svg>
);

/** Nummerierte Regel-Liste: jede Zeile ploppt bei `at` (Frame) rein, synchron zum Gesagten. */
export const Rules: React.FC<RulesProps> = ({title = 'Die Regeln · jeden Tag', items}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const {style} = useEnterExit(0);
  return (
    <Stage top={1180} left={260} width={1640}>
      <InOut />
      {items.map((it, i) => <Sfx key={i} name="pop" at={it.at} volume={0.55} />)}
      <Card style={{...style, padding: 64}}>
        <Label>{title}</Label>
        <div style={{marginTop: 40, display: 'flex', flexDirection: 'column', gap: 30}}>
          {items.map((it, i) => {
            const s = spring({frame: frame - it.at, fps, config: {damping: 13, stiffness: 170}});
            const Icon = it.icon === 'steps' ? ShoeIcon : it.icon === 'kcal' ? FlameIcon : Dumbbell;
            return (
              <div key={i} style={{display: 'flex', alignItems: 'center', gap: 40, padding: '30px 40px', borderRadius: 48,
                background: 'rgba(255,255,255,0.07)', border: `3px solid ${s > 0.5 ? 'rgba(255,214,10,0.45)' : 'transparent'}`,
                opacity: Math.min(1, s * 1.4), transform: `translateX(${(1 - s) * -120}px) scale(${0.9 + 0.1 * s})`}}>
                <div style={{fontSize: 64, fontWeight: 900, color: T.muted, width: 110, fontVariantNumeric: 'tabular-nums'}}>{String(i + 1).padStart(2, '0')}</div>
                <div style={{width: 130, height: 130, borderRadius: 40, background: 'rgba(255,214,10,0.14)', display: 'flex', alignItems: 'center', justifyContent: 'center'}}>
                  <Icon size={84} color={T.yellow} />
                </div>
                <div>
                  <div style={{fontSize: 92, fontWeight: 900, lineHeight: 1.05}}>{it.text}</div>
                  {it.sub && <div style={{fontSize: 52, fontWeight: 600, color: T.muted, marginTop: 6}}>{it.sub}</div>}
                </div>
              </div>
            );
          })}
        </div>
      </Card>
    </Stage>
  );
};
