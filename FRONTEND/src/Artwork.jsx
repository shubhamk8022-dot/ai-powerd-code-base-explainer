export function Brand() {
  return (
    <svg viewBox="0 0 36 36" fill="none" aria-hidden="true">
      <g stroke="currentColor" strokeWidth="2.3">
        {[0, 45, 90, 135].map((angle) => (
          <ellipse
            key={angle}
            cx="18"
            cy="18"
            rx="16"
            ry="7.2"
            transform={`rotate(${angle} 18 18)`}
          />
        ))}
      </g>
    </svg>
  );
}

// A stack of offset ellipses creates the same optical motif at different sizes.
export function LensArt() {
  return (
    <svg
      viewBox="0 0 300 148"
      className="lens-art"
      fill="none"
      aria-hidden="true"
    >
      {Array.from({ length: 54 }, (_, i) => {
        const t = i / 53;
        const x = 71 + t * 158;
        const y = 74 + Math.sin(t * Math.PI * 2) * 10;
        const angle = -28 + t * 205;
        return (
          <ellipse
            key={i}
            cx={x}
            cy={y}
            rx="34"
            ry="62"
            transform={`rotate(${angle} ${x} ${y})`}
            stroke="currentColor"
            strokeWidth="1.25"
          />
        );
      })}
    </svg>
  );
}

export function FolderArt() {
  return (
    <svg className="art" viewBox="0 0 320 162" aria-hidden="true" fill="none">
      <path
        d="M74 133V39a6 6 0 0 1 6-6h50l14 14h94a6 6 0 0 1 6 6v80Z"
        fill="#171717"
        stroke="#171717"
        strokeWidth="2"
      />
      {[0, 1, 2].map((i) => (
        <g key={i} transform={`rotate(${i * 8 - 10} 150 100)`}>
          <rect
            x="101"
            y="20"
            width="120"
            height="103"
            rx="4"
            fill="white"
            stroke="#171717"
            strokeWidth="2"
          />
          <path
            d="M112 34h62m-55 10h80m-80 10h38m-45 10h60"
            stroke="#171717"
            strokeWidth="3"
          />
        </g>
      ))}
      <path
        d="M76 137 60 72q-1-6 6-6h187q7 0 6 6l-16 65q-1 5-8 5H84q-7 0-8-5Z"
        fill="white"
        stroke="#171717"
        strokeWidth="2.5"
      />
      <path
        d="m146 94-12 10 12 10m28-20 12 10-12 10m-10-25-8 30"
        stroke="#171717"
        strokeWidth="4"
        strokeLinejoin="round"
      />
    </svg>
  );
}
