import React from 'react';
import {Composition} from 'remotion';
import {Card} from './Card.jsx';
import {SIZES} from './layout.mjs';

// One component, one composition per delivery ratio.
export const Root = () => (
  <>
    {Object.entries(SIZES).map(([name, [width, height]]) => (
      <Composition
        key={name}
        id={`card-${name}`}
        component={Card}
        width={width}
        height={height}
        fps={30}
        durationInFrames={60}
        defaultProps={{
          plate: `plate_${name}.jpg`,
          headline: 'Meridian Tonic. Bitter, bright, slow.',
          cta: 'Find your bottle',
          guides: false,
        }}
      />
    ))}
  </>
);
