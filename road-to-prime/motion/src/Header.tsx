import React from 'react';
import {interpolate, useCurrentFrame, Easing} from 'remotion';
import {InOut, Sfx, T, useEnterExit} from './theme';

export type HeaderProps = {day: number; total?: number};

/** "ROAD TO PRIME" + Ladebalken: lädt von gestern auf heute. */
export const Header: React.FC<HeaderProps> = ({day, total = 100}) => {
  const frame = useCurrentFrame();
  const {style} = useEnterExit(0, 16);
  const from = Math.max(0, day - 1) / total;
  const to = day / total;
  const fill = interpolate(frame, [18, 48], [from, to], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp', easing: Easing.inOut(Easing.cubic)});
  const done = day >= total;
  const shine = interpolate(frame, [48, 70], [-0.3, 1.3], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  const num = `${String(day).padStart(2, '0')}/${total}`;
  return (
    <div style={{position: 'absolute', inset: 0, fontFamily: T.font}}>
      <InOut />
      <Sfx name="load" at={18} volume={0.5} />
      <Sfx name="shimmer" at={46} volume={0.45} />
      {done && <Sfx name="success" at={48} volume={0.7} />}
      <div style={{position: 'absolute', top: 260, left: 280, right: 280, textAlign: 'center', ...style}}>
        <div style={{fontSize: 128, fontWeight: 900, color: T.white, letterSpacing: 4, textShadow: '0 8px 40px rgba(0,0,0,0.6)'}}>ROAD TO PRIME</div>
        <div style={{position: 'relative', marginTop: 56, height: 84, borderRadius: 42, border: `6px solid ${T.white}`, background: 'rgba(255,255,255,0.14)', overflow: 'hidden', boxShadow: '0 10px 50px rgba(0,0,0,0.5)'}}>
          <div style={{position: 'absolute', left: 10, top: 10, bottom: 10, width: `max(56px, calc(${fill * 100}% - 20px))`, borderRadius: 30, background: T.yellow, boxShadow: `0 0 50px ${T.yellow}`}} />
          <div style={{position: 'absolute', top: 0, bottom: 0, width: '18%', left: `${shine * 100}%`, background: 'linear-gradient(90deg, transparent, rgba(255,255,255,0.55), transparent)'}} />
        </div>
        <div style={{marginTop: 40, fontSize: 116, fontWeight: 900, color: T.yellow, fontVariantNumeric: 'tabular-nums', textShadow: '0 8px 40px rgba(0,0,0,0.6)'}}>{num}</div>
        {done && (
          <div style={{marginTop: 4, fontSize: 56, fontWeight: 700, letterSpacing: 8, color: 'rgba(255,255,255,0.85)', textShadow: '0 6px 30px rgba(0,0,0,0.7)'}}>PRIME UNLOCKED</div>
        )}
      </div>
    </div>
  );
};
