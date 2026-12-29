import React from 'react';
import {AbsoluteFill, Easing, Img, interpolate, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';
import {layoutFor} from './layout.mjs';

export const Card = ({plate, headline, cta, guides}) => {
  const frame = useCurrentFrame();
  const {width, height, fps} = useVideoConfig();
  const layout = layoutFor(width, height);
  const enter = (delay) =>
    interpolate(frame, [delay, delay + fps / 2], [0, 1], {
      extrapolateLeft: 'clamp',
      extrapolateRight: 'clamp',
      easing: Easing.out(Easing.cubic),
    });
  const box = (b) => ({position: 'absolute', left: b.x, top: b.y, width: b.w, height: b.h});
  const rise = (p) => ({opacity: p, transform: `translateY(${(1 - p) * layout.bodySize}px)`});

  return (
    <AbsoluteFill style={{backgroundColor: '#1d3038', fontFamily: 'Arial, sans-serif'}}>
      {plate ? <Img src={staticFile(plate)} style={{width, height, objectFit: 'cover'}} /> : null}
      <div
        style={{
          ...box(layout.headline),
          ...rise(enter(0)),
          color: '#f6f0e4',
          fontSize: layout.headlineSize,
          fontWeight: 700,
          lineHeight: 1.12,
          textAlign: layout.wide ? 'left' : 'center',
        }}
      >
        {headline}
      </div>
      <div
        style={{
          ...box(layout.cta),
          ...rise(enter(Math.round(fps / 4))),
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          borderRadius: layout.cta.h / 2,
          background: '#f6f0e4',
          color: '#1d3038',
          fontSize: layout.bodySize,
          fontWeight: 700,
        }}
      >
        {cta}
      </div>
      {guides ? (
        <div style={{...box(layout.safe), boxSizing: 'border-box', border: '3px solid #ffbe00'}} />
      ) : null}
    </AbsoluteFill>
  );
};
