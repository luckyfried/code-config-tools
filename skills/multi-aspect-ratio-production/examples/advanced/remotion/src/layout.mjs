// Pure layout: every number derives from the frame size and the safe-area profile,
// so one composition serves every ratio.
import safeAreas from '../../../../templates/safe-areas.json' with {type: 'json'};

export const SIZES = {
  '16x9': [1920, 1080],
  '9x16': [1080, 1920],
  '1x1': [1080, 1080],
  '4x5': [1080, 1350],
};

export const profileFor = (width, height) => {
  const aspect = width / height;
  if (aspect < 0.7) return 'vertical-social-house';
  if (aspect < 1.4) return 'social-feed-house';
  return 'ebu-r95';
};

export const safeRect = (width, height, [l, t, r, b]) => {
  const x = Math.round(width * l);
  const y = Math.round(height * t);
  return {x, y, w: width - x - Math.round(width * r), h: height - y - Math.round(height * b)};
};

export const layoutFor = (width, height, profile = profileFor(width, height)) => {
  const safe = safeRect(width, height, safeAreas.profiles[profile].graphics);
  const short = Math.min(width, height);
  // Type is sized from the short side: it reads at the same size on the same phone.
  const headlineSize = Math.round(short * 0.072);
  const bodySize = Math.round(short * 0.036);
  const wide = width / height > 1.4;
  // Wide frames put copy in a left column beside the product; others stack top and bottom.
  const headline = wide
    ? {x: safe.x, y: safe.y + Math.round(safe.h * 0.3), w: Math.round(safe.w * 0.28), h: headlineSize * 4}
    : {x: safe.x, y: safe.y, w: safe.w, h: Math.round(headlineSize * 2.4)};
  const ctaHeight = Math.round(bodySize * 2.4);
  const cta = {
    x: wide ? safe.x : safe.x + Math.round(safe.w * 0.2),
    y: safe.y + safe.h - ctaHeight,
    w: wide ? Math.round(safe.w * 0.24) : Math.round(safe.w * 0.6),
    h: ctaHeight,
  };
  // What is left for the product, as [left, top, right, bottom] margins of the frame.
  // The 3D camera is fitted to these, so copy and product never share pixels.
  const gap = bodySize;
  const subjectMargins = (
    wide
      ? // Wide frames also get compositional breathing room, more than the safe area asks.
        [headline.x + headline.w + gap, height * 0.11, width * 0.1, height * 0.11]
      : [safe.x, headline.y + headline.h + gap, width - safe.x - safe.w, height - cta.y + gap]
  ).map((px, i) => Math.ceil((px / (i % 2 ? height : width)) * 1e4) / 1e4);
  return {profile, safe, wide, headline, cta, headlineSize, bodySize, subjectMargins};
};
