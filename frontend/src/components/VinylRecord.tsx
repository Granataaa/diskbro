// Groups of thin grooves with an empty ring between them, like the tracks of a real record.
const GROOVE_RADII = [46, 45, 44, 43, 42, 39, 38, 37, 36, 33, 32, 31, 30, 29, 26, 25, 24, 23, 22];

/** Shown in place of a missing album cover. */
export function VinylRecord({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 100 100" role="img" aria-label="No cover" className={className}>
      <circle cx="50" cy="50" r="49" className="fill-gray-900" />
      <g strokeWidth="0.3" className="fill-none stroke-gray-600">
        {GROOVE_RADII.map((radius) => (
          <circle key={radius} cx="50" cy="50" r={radius} />
        ))}
      </g>
      {/* Light reflected by the disc: two opposite wedges, each with a brighter one inside. */}
      <g className="fill-white/10">
        <path d="M50 50 L18.5 12.5 A49 49 0 0 1 41.5 1.7 Z M50 50 L81.5 87.5 A49 49 0 0 1 58.5 98.3 Z" />
        <path d="M50 50 L24 8.5 A49 49 0 0 1 35.7 3.1 Z M50 50 L76 91.5 A49 49 0 0 1 64.3 96.9 Z" />
      </g>
      <circle cx="50" cy="50" r="18" className="fill-indigo-700" />
      <g strokeWidth="0.6" className="fill-none stroke-indigo-300">
        <circle cx="50" cy="50" r="16" />
        <circle cx="50" cy="50" r="5" />
        {/* Lines of print on the label. */}
        <path d="M42 40h16 M45 42.5h10 M43 58h14 M46 60.5h8" />
      </g>
      <circle cx="50" cy="50" r="1.8" className="fill-gray-50" />
    </svg>
  );
}
