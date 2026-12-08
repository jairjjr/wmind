interface WolfMarkProps {
  size?: number;
}

export function WolfMark({ size = 28 }: WolfMarkProps) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 128 128"
      fill="none"
      aria-hidden="true"
      style={{ flexShrink: 0 }}
    >
      <path
        d="M30 22L48 38L64 34L80 38L98 22L102 58L90 86L64 110L38 86L26 58L30 22Z"
        fill="#14161A"
        stroke="#D4A359"
        strokeWidth="4"
        strokeLinejoin="round"
      />
      <path
        d="M48 38L56 64L64 88L72 64L80 38"
        stroke="#EAE6DF"
        strokeWidth="2.8"
        strokeLinejoin="round"
      />
      <path d="M40 58L52 63L42 66Z" fill="#D4A359" />
      <path d="M88 58L76 63L86 66Z" fill="#D4A359" />
      <path d="M58 88L64 96L70 88L64 84Z" fill="#EAE6DF" />
    </svg>
  );
}
