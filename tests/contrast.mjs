// Shared color checks for the core interface and optional charts.
function luminance(hex) {
  if (!/^#[a-f0-9]{6}$/i.test(hex)) throw new Error('Expected #RRGGBB, got ' + hex);
  const [red, green, blue] = hex
    .slice(1)
    .match(/../g)
    .map(pair => {
      const component = parseInt(pair, 16) / 255;
      return component <= 0.04045 ? component / 12.92 : ((component + 0.055) / 1.055) ** 2.4;
    });
  return 0.2126 * red + 0.7152 * green + 0.0722 * blue;
}

export function contrast(foreground, background) {
  const a = luminance(foreground);
  const b = luminance(background);
  return (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
}
