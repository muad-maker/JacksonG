import React from 'react';
import {interpolate, spring, useCurrentFrame, useVideoConfig} from 'remotion';
import {Card, Check, Cross, InOut, Label, Sfx, Stage, T, useEnterExit} from './theme';

export type ChallengeProps = {title: string; success: boolean; revealAt?: number};

/** Challenge-Karte: erst die Aufgabe, dann das Ergebnis mit Glow (grün) oder Shake (rot). */
export const Challenge: React.FC<ChallengeProps> = ({title, success, revealAt = 45}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const {style} = useEnterExit(0);
  const rev = spring({frame: frame - revealAt, fps, config: {damping: 9, stiffness: 170}});
  const shown = frame >= revealAt;
  const accent = success ? T.green : T.red;
  const shake = !success && shown ? Math.sin((frame - revealAt) * 2.2) * 26 * Math.max(0, 1 - (frame - revealAt) / 18) : 0;
  const pulse = shown ? 0.5 + 0.5 * Math.sin((frame - revealAt) / 6) : 0;
  return (
    <Stage top={1000}>
      <InOut />
      {[15, 30].filter((f) => f < revealAt - 6).map((f) => <Sfx key={f} name="pulse" at={f} volume={0.6} />)}
      <Sfx name={success ? 'success' : 'fail'} at={revealAt} volume={0.75} />
      {!success && <Sfx name="impact" at={revealAt} volume={0.6} />}
      <div style={{...style, transform: `${style.transform} translateX(${shake}px)`}}>
        <Card glow={shown ? `${accent}${Math.round(40 + pulse * 40).toString(16)}` : undefined} style={{borderColor: shown ? `${accent}88` : undefined}}>
          <div style={{display: 'inline-block', padding: '16px 36px', borderRadius: 999, background: `${T.yellow}22`, border: `3px solid ${T.yellow}66`}}>
            <Label color={T.yellow}>Challenge</Label>
          </div>
          <div style={{marginTop: 40, fontSize: 104, fontWeight: 900, lineHeight: 1.08, letterSpacing: -2}}>{title}</div>
          <div style={{marginTop: 56, height: 4, background: 'rgba(255,255,255,0.12)', borderRadius: 2}} />
          <div style={{marginTop: 56, display: 'flex', alignItems: 'center', gap: 40, opacity: rev, transform: `scale(${0.7 + 0.3 * rev})`, transformOrigin: 'left center'}}>
            <div style={{width: 190, height: 190, borderRadius: 95, background: `${accent}26`, border: `5px solid ${accent}`, display: 'flex', alignItems: 'center', justifyContent: 'center', boxShadow: `0 0 ${60 + pulse * 50}px ${accent}aa`}}>
              {success ? <Check size={130} color={accent} /> : <Cross size={110} color={accent} />}
            </div>
            <div style={{fontSize: success ? 112 : 92, fontWeight: 900, color: accent, letterSpacing: 2, whiteSpace: 'nowrap'}}>{success ? 'GESCHAFFT' : 'NICHT GESCHAFFT'}</div>
          </div>
          {!shown && (
            <div style={{marginTop: 56, fontSize: 60, fontWeight: 700, color: T.muted, opacity: 0.5 + 0.5 * Math.sin(frame / 5)}}>Ergebnis …</div>
          )}
        </Card>
      </div>
    </Stage>
  );
};
