export function Landscape() {
  return (
    <svg className="land" viewBox="0 0 660 310" fill="none" aria-hidden="true">
      <defs>
        <linearGradient id="hill" x2="0" y2="1">
          <stop stopColor="#a3e2ce" />
          <stop offset="1" stopColor="#69c4bc" />
        </linearGradient>
        <linearGradient id="page" x2="1" y2="0">
          <stop stopColor="#fff" />
          <stop offset=".8" stopColor="#fffef8" />
          <stop offset="1" stopColor="#c5dbee" />
        </linearGradient>
        <linearGradient id="blue" x2=".4" y2="1">
          <stop stopColor="#6cafff" />
          <stop offset="1" stopColor="#346ee8" />
        </linearGradient>
      </defs>
      <circle cx="473" cy="118" r="75" fill="#ffdf8b" />
      <circle cx="473" cy="118" r="87" stroke="#fff" opacity=".66" />
      <path
        fill="white"
        opacity=".83"
        d="M459 112q5-16 22-14c6-29 52-30 57 0q24-4 30 14zM148 99q4-11 18-11c8-28 42-24 45-2q18 0 20 13z"
      />
      <path d="M0 310Q169 162 326 195T660 139V310" fill="#bee9ef" />
      <path d="M109 310Q258 130 474 197T660 165V310" fill="url(#hill)" />
      <path d="M299 310Q465 214 660 231V310" fill="#61b4ae" />
      <path d="M660 245Q580 224 520 285T163 287L0 310H660" fill="#94d8cb" />
      <g
        stroke="#64a4dc"
        strokeWidth="2"
        strokeLinecap="round"
        strokeDasharray="5 7"
      >
        <path d="M51 205C233 192 92 123 98 160S237 189 291 74" />
      </g>
      <path d="M231 63l116-33-57 75-11-27z" fill="url(#blue)" />
      <path d="M279 78l68-48-85 41 4 25z" fill="#a5ceff" />
      <path d="M266 96l13-18 5 10z" fill="#356bd3" />
      <g transform="translate(516 223) rotate(18)">
        <path
          d="M0 30Q-15-49 14-104M0 6L44-64M2-7L-28-73"
          stroke="#248d80"
          strokeWidth="4"
        />
        {[
          [11, -90, 8],
          [33, -53, 32],
          [-21, -59, -37],
          [42, -25, 63],
          [-20, -26, -51],
        ].map(([x, y, r]) => (
          <ellipse
            key={y}
            cx={x}
            cy={y}
            rx="12"
            ry="28"
            transform={`rotate(${r} ${x} ${y})`}
            fill={x > 0 ? "#289c84" : "#56c49c"}
          />
        ))}
      </g>
      <ellipse
        cx="370"
        cy="273"
        rx="192"
        ry="17"
        fill="#167b88"
        opacity=".21"
      />
      <g transform="translate(207 132) rotate(-5 155 80)">
        <path
          d="M2 42Q85 9 155 44Q224 14 304 43L327 139Q232 124 158 153Q79 122-16 137Z"
          fill="#1a55b1"
          stroke="#1a55b1"
          strokeWidth="12"
          strokeLinejoin="round"
        />
        <path
          d="M-4 38Q85 10 155 42Q224 14 305 35L322 130Q232 116 158 146Q79 110-13 130Z"
          fill="#b9dcff"
          stroke="#558ff1"
          strokeWidth="5"
        />
        <path d="M156 138Q92 98 -5 120L11 20Q92 0 155 39Z" fill="url(#page)" />
        <path d="M156 138Q218 99 314 118L293 19Q218 2 155 39Z" fill="#fffefa" />
        {[0, 1, 2, 3].map((i) => (
          <g
            key={i}
            transform={`translate(0 ${i * 15})`}
            stroke="#bdd6ef"
            strokeWidth="4"
            strokeLinecap="round"
          >
            <path d="M36 43Q91 34 130 54" />
            <path d="M182 54Q222 34 273 42" />
          </g>
        ))}
        <path d="M200 97l16-4 8 68-12-6-9 10z" fill="#ff936c" />
      </g>
      <g transform="translate(472 48) rotate(32)">
        <rect width="23" height="137" rx="6" fill="#ffc657" />
        <path d="M0 135l12 31 11-31z" fill="#f1c795" />
        <path d="M7 154l5 12 4-12z" fill="#304c82" />
        <rect width="23" height="20" rx="5" fill="#fe917e" />
        <path d="M0 20H23" stroke="#f4f9ff" strokeWidth="8" />
        <path d="M18 24v111" stroke="#efa137" strokeWidth="8" />
      </g>
      {[
        [369, 101],
        [164, 208],
        [586, 67],
        [121, 239],
      ].map(([x, y]) => (
        <path
          key={x}
          transform={`translate(${x} ${y})`}
          d="M0-13Q1 0 11 0Q0 1 0 13Q-1 0-11 0Q0-1 0-13"
          fill="#fff"
        />
      ))}
    </svg>
  );
}

export function Stationery({ id }: { id: number }) {
  if (id === 3)
    return (
      <svg viewBox="0 0 120 100" width="108" height="90" aria-hidden="true">
        <ellipse cx="59" cy="89" rx="48" ry="6" fill="#ffead5" />
        <rect x="20" y="49" width="39" height="39" rx="7" fill="#64b6ed" />
        <path
          d="M30 77l9-18 9 18M34 71h11"
          stroke="white"
          strokeWidth="4"
          strokeLinecap="round"
          strokeLinejoin="round"
          fill="none"
        />
        <rect x="61" y="49" width="39" height="39" rx="7" fill="#ffba47" />
        <circle cx="80" cy="68" r="10" fill="white" />
        <path
          d="M36 40L56 12Q60 6 64 12L84 40Q88 47 80 47H40Q32 47 36 40"
          fill="#ff855f"
        />
        <circle cx="54" cy="32" r="2" />
        <circle cx="66" cy="32" r="2" />
        <path d="M56 37q4 5 8 0" stroke="#71382c" fill="none" strokeWidth="2" />
      </svg>
    );
  return (
    <svg viewBox="0 0 120 100" width="108" height="90" aria-hidden="true">
      <ellipse
        cx="60"
        cy="88"
        rx="45"
        ry="6"
        fill="currentColor"
        opacity=".13"
      />
      <g transform="rotate(-9 58 51)">
        <rect
          x="22"
          y="14"
          width="65"
          height="72"
          rx="8"
          fill="currentColor"
          opacity=".33"
        />
      </g>
      <g transform="rotate(6 55 50)">
        <rect x="29" y="10" width="61" height="77" rx="7" fill="currentColor" />
        <rect x="36" y="16" width="48" height="64" rx="4" fill="white" />
        {id === 0 ? (
          <>
            <rect x="45" y="5" width="27" height="13" rx="4" fill="#95c6ff" />
            {[31, 48, 65].map((y) => (
              <path
                key={y}
                d={`M42 ${y}l3 3 6-7m5 4h18`}
                stroke="currentColor"
                strokeWidth="3"
                fill="none"
                strokeLinecap="round"
              />
            ))}
          </>
        ) : id === 1 ? (
          <>
            {[24, 38, 52, 66].map((y) => (
              <path
                key={y}
                d={`M25 ${y}h11m12 1h24`}
                stroke="#97e0cb"
                strokeWidth="5"
                strokeLinecap="round"
              />
            ))}
            <path d="M62 10v27l7-6 7 6V10" fill="#ffb343" />
          </>
        ) : (
          <>
            <rect x="42" y="24" width="35" height="10" rx="3" fill="#c9baff" />
            <path
              d="M44 44h28M44 54h21M44 64h27"
              stroke="#c5b6fb"
              strokeWidth="4"
              strokeLinecap="round"
            />
          </>
        )}
      </g>
      {id === 2 ? (
        <g stroke="#6452bf" strokeWidth="7" strokeLinecap="round">
          <path d="M87 68l17 18" />
          <circle cx="78" cy="57" r="18" fill="#ebf6ff" fillOpacity=".8" />
          <path d="M69 55q1-5 7-6" stroke="white" strokeWidth="4" />
        </g>
      ) : (
        <g transform="translate(94 30) rotate(31)">
          <rect width="13" height="54" rx="3" fill="#ffb438" />
          <path d="M0 52l6 14 7-14" fill="#ed9850" />
          <path d="M0 8h13" stroke="white" strokeWidth="4" />
        </g>
      )}
    </svg>
  );
}
