import React from 'react';
import {interpolate, spring, useCurrentFrame, useVideoConfig, Easing} from 'remotion';
import {Card, InOut, Label, Sfx, Stage, T, useEnterExit} from './theme';

export type WeightProps = {weights: number[]};

/** Wöchentliches Wiegen: Balken (Opal-Stil), aktuelle Woche leuchtet, Differenz zur Vorwoche. */
export const Weight: React.FC<WeightProps> = ({weights}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const {style} = useEnterExit(0);
  const max = Math.max(...weights), min = Math.min(...weights);
  const last = weights[weights.length - 1];
  const diff = weights.length > 1 ? last - weights[weights.length - 2] : 0;
  const total = last - weights[0];
  const shown = interpolate(frame, [10, 50], [weights[0], last], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp', easing: Easing.out(Easing.cubic)});
  const f1 = (n: number) => n.toLocaleString('de-DE', {minimumFractionDigits: 1, maximumFractionDigits: 1});
  return (
    <Stage top={900}>
      <InOut />
      {weights.map((_, i) => <Sfx key={i} name="tick" at={12 + i * 4} volume={0.35} />)}
      <Sfx name={total <= 0 ? 'success' : 'fail'} at={50} volume={0.65} />
      <Card style={style}>
        <Label>Gewicht</Label>
        <div style={{display: 'flex', alignItems: 'baseline', gap: 30, marginTop: 24}}>
          <div style={{fontSize: 220, fontWeight: 900, letterSpacing: -6, fontVariantNumeric: 'tabular-nums', lineHeight: 1}}>{f1(shown)}</div>
          <div style={{fontSize: 70, fontWeight: 700, color: T.muted}}>kg</div>
          <div style={{marginLeft: 'auto', fontSize: 72, fontWeight: 900, color: diff <= 0 ? T.green : T.red}}>{diff <= 0 ? '▼' : '▲'} {f1(Math.abs(diff))}</div>
        </div>
        <div style={{marginTop: 60, height: 620, display: 'flex', alignItems: 'flex-end', gap: 30}}>
          {weights.map((w, i) => {
            const s = spring({frame: frame - 12 - i * 4, fps, config: {damping: 15}});
            const h = 160 + ((w - min) / Math.max(max - min, 0.1)) * 420;
            const cur = i === weights.length - 1;
            return (
              <div key={i} style={{flex: 1, display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 20}}>
                <div style={{width: '100%', height: h * s, borderRadius: 26,
                  background: cur ? `linear-gradient(180deg, ${T.yellow}, #FF9F0A)` : 'rgba(255,255,255,0.16)',
                  boxShadow: cur ? `0 0 70px ${T.yellow}aa` : 'none'}} />
                <div style={{fontSize: 44, fontWeight: 700, color: cur ? T.yellow : T.muted}}>W{i + 1}</div>
              </div>
            );
          })}
        </div>
        <div style={{marginTop: 40, fontSize: 56, fontWeight: 700, color: total <= 0 ? T.green : T.red}}>
          Insgesamt {total <= 0 ? '−' : '+'}{f1(Math.abs(total))} kg seit Tag 1
        </div>
      </Card>
    </Stage>
  );
};
