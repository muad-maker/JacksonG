import React from 'react';
import {interpolate, spring, useCurrentFrame, useVideoConfig, Easing, staticFile, continueRender, delayRender, Sequence, Html5Audio} from 'remotion';

// Schrift lokal (public/fonts), damit Rendern ohne Internet klappt.
const fontFamily = 'RTP Inter';
const weights: [string, string][] = [['500', 'Medium'], ['600', 'SemiBold'], ['700', 'Bold'], ['800', 'ExtraBold'], ['900', 'Black']];
if (typeof document !== 'undefined') {
  const handle = delayRender('fonts');
  Promise.all(
    weights.map(([w, name]) => {
      const f = new FontFace(fontFamily, `url(${staticFile(`fonts/Inter-${name}.otf`)})`, {weight: w});
      document.fonts.add(f);
      return f.load();
    })
  ).then(() => continueRender(handle));
}

// Design-System "Road to Prime" (alle Maße für 2160x3840 / 4K hochkant)
export const T = {
  font: fontFamily,
  yellow: '#FFD60A',
  green: '#7CFF4F',
  red: '#FF3B30',
  white: '#FFFFFF',
  muted: 'rgba(255,255,255,0.55)',
  glass: 'rgba(16,16,20,0.78)',
  border: 'rgba(255,255,255,0.14)',
  radius: 72,
};

/** Soundeffekt ab Frame `at` (Dateien in public/sfx, erzeugt von grade/make_sfx.py). */
export const Sfx: React.FC<{name: string; at: number; volume?: number}> = ({name, at, volume = 0.6}) => (
  <Sequence from={Math.max(0, Math.round(at))} layout="none">
    <Html5Audio src={staticFile(`sfx/${name}.wav`)} volume={volume} />
  </Sequence>
);

/** Standard: Whoosh rein am Anfang, Whoosh raus am Ende. */
export const InOut: React.FC = () => {
  const {durationInFrames} = useVideoConfig();
  return (
    <>
      <Sfx name="whoosh_in" at={0} volume={0.45} />
      <Sfx name="whoosh_out" at={durationInFrames - 14} volume={0.35} />
    </>
  );
};

/** Frame, an dem ein easeOutCubic-Zähler (start..end) den Anteil p erreicht. */
export const frameAt = (p: number, start: number, end: number) => start + (end - start) * (1 - Math.cbrt(1 - Math.min(p, 1)));

export const fmt = (n: number) => Math.round(n).toLocaleString('de-DE');

/** Ein-/Ausblenden: Spring rein, weich raus. Liefert style + Fortschritt. */
export const useEnterExit = (delay = 0, exitFrames = 14) => {
  const frame = useCurrentFrame();
  const {fps, durationInFrames} = useVideoConfig();
  const enter = spring({frame: frame - delay, fps, config: {damping: 16, stiffness: 120, mass: 0.9}});
  const exit = interpolate(frame, [durationInFrames - exitFrames, durationInFrames], [0, 1], {
    extrapolateLeft: 'clamp', extrapolateRight: 'clamp', easing: Easing.in(Easing.cubic),
  });
  const p = enter * (1 - exit);
  return {
    p,
    style: {
      opacity: p,
      transform: `translateY(${(1 - enter) * 90 + exit * -40}px) scale(${0.88 + 0.12 * p})`,
      filter: `blur(${(1 - p) * 18}px)`,
    } as React.CSSProperties,
  };
};

/** Zählt von 0 auf value hoch zwischen den Frames start..end. */
export const useCount = (value: number, start: number, end: number) => {
  const frame = useCurrentFrame();
  return interpolate(frame, [start, end], [0, value], {
    extrapolateLeft: 'clamp', extrapolateRight: 'clamp', easing: Easing.out(Easing.cubic),
  });
};

export const Card: React.FC<{children: React.ReactNode; style?: React.CSSProperties; glow?: string}> = ({children, style, glow}) => (
  <div
    style={{
      background: T.glass,
      border: `3px solid ${T.border}`,
      borderRadius: T.radius,
      padding: 72,
      boxShadow: `0 40px 120px rgba(0,0,0,0.55)${glow ? `, 0 0 160px ${glow}` : ''}`,
      backdropFilter: 'blur(40px)',
      fontFamily: T.font,
      color: T.white,
      ...style,
    }}
  >
    {children}
  </div>
);

export const Label: React.FC<{children: React.ReactNode; color?: string}> = ({children, color}) => (
  <div style={{fontSize: 52, fontWeight: 800, letterSpacing: 6, color: color ?? T.muted, textTransform: 'uppercase'}}>{children}</div>
);

export const Check: React.FC<{size: number; color: string}> = ({size, color}) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke={color} strokeWidth={3} strokeLinecap="round" strokeLinejoin="round">
    <path d="M5 12.5l4.5 4.5L19 7.5" />
  </svg>
);

export const Cross: React.FC<{size: number; color: string}> = ({size, color}) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke={color} strokeWidth={3} strokeLinecap="round">
    <path d="M6 6l12 12M18 6L6 18" />
  </svg>
);

export const ShoeIcon: React.FC<{size: number; color: string}> = ({size, color}) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill={color}>
    <ellipse cx="8" cy="7.5" rx="3" ry="4.5" />
    <rect x="5.6" y="12.6" width="4.8" height="2.6" rx="1.3" />
    <ellipse cx="16" cy="11.5" rx="3" ry="4.5" />
    <rect x="13.6" y="16.6" width="4.8" height="2.6" rx="1.3" />
  </svg>
);

export const FlameIcon: React.FC<{size: number; color: string}> = ({size, color}) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill={color}>
    <path d="M12 2c.5 3-1.5 4.8-3 6.6C7.5 10.4 6 12.3 6 15a6 6 0 0012 0c0-2.2-1-4-2.2-5.4-.3 1.3-1 2.3-2 2.8.4-3.6-.4-7.6-1.8-10.4z" />
  </svg>
);

/** Vollbild-Ebene, positioniert ein Widget (dezent, nicht über TikTok-UI unten/rechts). */
export const Stage: React.FC<{children: React.ReactNode; top?: number; left?: number; width?: number}> = ({children, top = 900, left = 160, width = 1440}) => (
  <div style={{position: 'absolute', inset: 0}}>
    <div style={{position: 'absolute', top, left, width}}>{children}</div>
  </div>
);
