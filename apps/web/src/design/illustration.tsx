/**
 * The hand-drawn loops that sit in empty and quiet places: a wave on a new
 * chat, a plant where nothing is waiting, a paper plane for routines and a
 * notebook for what was learned. Animated PNGs, so they move without script;
 * decorative, so a screen reader skips them.
 */
export type IllustrationName = 'wave-hello' | 'plant-sway' | 'paper-plane' | 'notebook-write';

export function Illustration({
  name,
  size = 96,
  className,
}: {
  name: IllustrationName;
  size?: number;
  className?: string;
}) {
  return (
    <img
      src={`${import.meta.env.BASE_URL}illustrations/${name}.png`}
      width={size}
      height={size}
      alt=""
      aria-hidden="true"
      decoding="async"
      loading="lazy"
      draggable={false}
      className={['illustration', className ?? ''].filter(Boolean).join(' ')}
    />
  );
}
