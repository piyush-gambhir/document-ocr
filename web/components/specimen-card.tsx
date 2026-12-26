import type { ReactNode } from "react";

/**
 * Made-up papers of one made-up person, drawn to look like the kinds of
 * documents the service reads. None of them copies a real design.
 */

const INK = "#1d2126";
const SOFT = "#5d666e";
const PEN = "#24408f";

/** Turned ellipses, like the fine line pattern on security paper. */
const Rosette = ({
  x,
  y,
  r,
  color,
  opacity = 0.35,
}: {
  x: number;
  y: number;
  r: number;
  color: string;
  opacity?: number;
}) => (
  <g
    transform={`translate(${x} ${y})`}
    fill="none"
    stroke={color}
    strokeWidth=".35"
    opacity={opacity}
  >
    {Array.from({ length: 24 }, (_, index) => (
      <g key={index} transform={`rotate(${index * 7.5})`}>
        <ellipse rx={r} ry={r * 0.42} />
        <ellipse rx={r * 0.55} ry={r * 0.2} />
      </g>
    ))}
  </g>
);

const Waves = ({
  y,
  rows,
  color,
}: {
  y: number;
  rows: number;
  color: string;
}) => (
  <g fill="none" stroke={color} strokeWidth=".35" opacity=".5">
    {Array.from({ length: rows }, (_, row) => (
      <path
        key={row}
        d={`M-10 ${y + row * 3.4}q15-6 30 0t30 0 30 0 30 0 30 0 30 0 30 0 30 0`}
      />
    ))}
  </g>
);

const Portrait = ({
  x,
  y,
  width,
  back,
  tone,
  dark,
}: {
  x: number;
  y: number;
  width: number;
  back: string;
  tone: string;
  dark: string;
}) => (
  <svg x={x} y={y} width={width} height={width * 1.27} viewBox="0 0 60 76">
    <rect width="60" height="76" fill={back} />
    <path
      d="M30 11c-13 0-17 10-16 21 .6 8-1 13-3 17 6 5 32 5 38 0-2-4-3.600-9-3-17 1-11-3-21-16-21z"
      fill={dark}
    />
    <path d="M24 44h12v13H24z" fill={tone} />
    <path
      d="M3 76c1-14 9-19 21-22 2 5 10 5 12 0 12 3 20 8 21 22z"
      fill={dark}
    />
    <path d="M24 46c3 4 9 4 12 0v5c-3 4-9 4-12 0z" fill={dark} opacity=".3" />
    <ellipse cx="30" cy="33" rx="11" ry="14.5" fill={tone} />
    <path
      d="M18 32c1-9 7-13 14-13 6 0 10 5 10.5 13C44 20 38 14 30 14S16 21 18 32z"
      fill={dark}
    />
  </svg>
);

const Field = ({
  x,
  y,
  label,
  children,
  size = 7,
  color = INK,
  found,
}: {
  x: number;
  y: number;
  label: string;
  children: string;
  size?: number;
  color?: string;
  /** Width of the box around a value that was read. */
  found?: number;
}) => (
  <g transform={`translate(${x} ${y})`}>
    <text fontSize="4" fill={SOFT}>
      {label}
    </text>
    {found ? (
      <rect
        x="-2.5"
        y="2.4"
        width={found}
        height={size * 1.45}
        rx="1.5"
        fill="#c026a8"
        fillOpacity=".15"
        stroke="#b01e99"
        strokeWidth=".9"
      />
    ) : null}
    <text y={size + 2.6} fontSize={size} fontWeight="500" fill={color}>
      {children}
    </text>
  </g>
);

const Specimen = ({
  x,
  y,
  turn = -16,
  size = 13,
}: {
  x: number;
  y: number;
  turn?: number;
  size?: number;
}) => (
  <text
    transform={`translate(${x} ${y}) rotate(${turn})`}
    textAnchor="middle"
    fontSize={size}
    fontWeight="600"
    letterSpacing="1"
    fill="#c62f35"
    opacity=".62"
  >
    SPECIMEN
  </text>
);

const Signature = ({ x, y }: { x: number; y: number }) => (
  <path
    transform={`translate(${x} ${y})`}
    d="M0 0c6-17 13-16 10-3s6 3 11-4 8-1 5 3 8 2 15-6 10 5 17 1 8-6 13-2"
    fill="none"
    stroke={PEN}
    strokeWidth="1.2"
    strokeLinecap="round"
  />
);

const Mrz = ({ y, lines }: { y: number; lines: string[] }) =>
  lines.map((line, index) => (
    <text
      key={line}
      x="12"
      y={y + index * 9}
      fontSize="6.4"
      textLength="176"
      lengthAdjust="spacing"
      fill={INK}
      style={{ fontFamily: "var(--font-geist-mono)" }}
    >
      {line}
    </text>
  ));

const Stamp = ({
  x,
  y,
  turn,
  color,
  place,
  date,
  round,
}: {
  x: number;
  y: number;
  turn: number;
  color: string;
  place: string;
  date: string;
  round?: boolean;
}) => (
  <g
    transform={`translate(${x} ${y}) rotate(${turn})`}
    fill="none"
    stroke={color}
    strokeWidth="1.3"
    opacity=".72"
  >
    {round ? (
      <>
        <circle r="24" />
        <circle r="21" strokeWidth=".6" />
      </>
    ) : (
      <>
        <rect x="-33" y="-19" width="66" height="38" rx="5" />
        <rect
          x="-30.5"
          y="-16.5"
          width="61"
          height="33"
          rx="3.5"
          strokeWidth=".6"
        />
      </>
    )}
    <g fill={color} stroke="none" textAnchor="middle" fontWeight="600">
      <text y="-6" fontSize="5.5" letterSpacing=".6">
        {place}
      </text>
      <text y="3.5" fontSize="7.5">
        {date}
      </text>
      <text y="11.5" fontSize="4.5" letterSpacing=".6">
        ENTRY
      </text>
    </g>
  </g>
);

const cards: ReactNode[] = [
  <g key="licence">
    <rect width="200" height="272" fill="#fbe3d3" />
    <Rosette x={150} y={190} r={92} color="#d9643a" />
    <Rosette x={30} y={90} r={60} color="#c0498b" opacity={0.25} />
    <rect width="200" height="44" fill="#d4552b" />
    <text x="16" y="20" fontSize="6" fill="#fff" letterSpacing=".5">
      UTOPIA
    </text>
    <text x="16" y="34" fontSize="12" fontWeight="600" fill="#fff">
      Driving licence
    </text>
    <text
      x="184"
      y="34"
      fontSize="17"
      fontWeight="600"
      textAnchor="end"
      fill="#fff"
    >
      B
    </text>
    <Portrait
      x={16}
      y={58}
      width={76}
      back="#f3cdb8"
      tone="#e09a78"
      dark="#7d3520"
    />
    <Specimen x={56} y={138} />
    <Field x={104} y={66} label="Licence number" size={9} found={84}>
      ZN 4418 0927
    </Field>
    <Field x={104} y={92} label="Valid until">
      15 APR 2032
    </Field>
    <Field x={104} y={114} label="Blood group">
      O+
    </Field>
    <Field x={104} y={136} label="Vehicle class">
      B, AM
    </Field>
    <Field x={16} y={176} label="Name" size={11}>
      Anna Maria Eriksson
    </Field>
    <Field x={16} y={203} label="Date of birth">
      12 AUG 1974
    </Field>
    <Field x={104} y={203} label="Date of issue">
      16 APR 2022
    </Field>
    <Field x={16} y={226} label="Address">
      8 Lantern Row, Zenith
    </Field>
    <Signature x={120} y={255} />
  </g>,
  <g key="form">
    <rect width="200" height="272" fill="#fff" />
    <text x="16" y="28" fontSize="13" fontWeight="600" fill={INK}>
      Taxpayer details
    </text>
    <text x="16" y="38" fontSize="4.8" fill={SOFT}>
      Give this form to the person who asked for it.
    </text>
    <text
      x="184"
      y="28"
      fontSize="13"
      fontWeight="600"
      textAnchor="end"
      fill={INK}
    >
      T-20
    </text>
    <path d="M16 46h168" stroke={INK} strokeWidth="1.4" />
    {[
      ["1  Name", "Anna Maria Eriksson"],
      ["2  Business name", "Eriksson Clock Repair"],
      ["3  Address", "8 Lantern Row"],
      ["4  Town and postcode", "Zenith 40118"],
    ].map(([label, value], row) => (
      <g key={label} transform={`translate(16 ${57 + row * 25})`}>
        <text fontSize="4.5" fill={SOFT}>
          {label}
        </text>
        <text y="11.5" fontSize="8" fill={PEN} fontWeight="500">
          {value}
        </text>
        <path d="M0 16h168" stroke="#c9ced3" strokeWidth=".7" />
      </g>
    ))}
    <text x="16" y="157" fontSize="4.5" fill={SOFT}>
      5 Taxpayer number
    </text>
    {"00-0412907".split("").map((digit, index) =>
      digit === "-" ? (
        <path key={index} d={`M${16 + index * 15.5 + 5} 172h6`} stroke={INK} />
      ) : (
        <g key={index} transform={`translate(${16 + index * 15.5} 162)`}>
          <rect
            width="15.5"
            height="19"
            fill="none"
            stroke="#8d969e"
            strokeWidth=".7"
          />
          <text
            x="7.75"
            y="13.5"
            fontSize="11"
            textAnchor="middle"
            fill={PEN}
            fontWeight="500"
          >
            {digit}
          </text>
        </g>
      ),
    )}
    <rect
      x="13"
      y="159"
      width="161"
      height="25"
      rx="2"
      fill="#c026a8"
      fillOpacity=".13"
      stroke="#b01e99"
      strokeWidth="1"
    />
    <text x="16" y="200" fontSize="4.8" fill={SOFT}>
      <tspan x="16">The number shown on this form is my own, and the</tspan>
      <tspan x="16" dy="7.5">
        name matches the one in the tax register.
      </tspan>
    </text>
    <Signature x={20} y={238} />
    <path d="M16 244h92M124 244h60" stroke={INK} strokeWidth=".6" />
    <text x="124" y="239" fontSize="7" fill={PEN} fontWeight="500">
      3 Feb 2026
    </text>
    <text x="16" y="252" fontSize="4.5" fill={SOFT}>
      Signature
    </text>
    <text x="124" y="252" fontSize="4.5" fill={SOFT}>
      Date
    </text>
    <Specimen x={112} y={120} turn={-24} size={24} />
  </g>,
  <g key="passport">
    <rect width="200" height="272" fill="#e6efe9" />
    <Waves y={34} rows={24} color="#7fa99b" />
    <Rosette x={128} y={74} r={50} color="#2f7a86" opacity={0.3} />
    <rect width="200" height="24" fill="#1f4a5f" />
    <g fill="#fff" fontSize="9" fontWeight="500">
      <text x="12" y="15.5">
        UTOPIA
      </text>
      <text x="188" y="15.5" textAnchor="end">
        PASSPORT
      </text>
    </g>
    <Portrait
      x={12}
      y={34}
      width={52}
      back="#cfdcd8"
      tone="#a9bcb8"
      dark="#476470"
    />
    <Specimen x={39} y={84} size={10} />
    <Field x={74} y={36} label="Surname" size={8} found={52}>
      ERIKSSON
    </Field>
    <Field x={136} y={36} label="Passport no." size={8}>
      L898902C3
    </Field>
    <Field x={74} y={55} label="Given names">
      ANNA MARIA
    </Field>
    <Field x={136} y={55} label="Nationality">
      UTOPIAN
    </Field>
    <Field x={74} y={73} label="Date of birth">
      12 AUG 1974
    </Field>
    <Field x={136} y={73} label="Sex">
      F
    </Field>
    <Field x={74} y={91} label="Date of issue">
      16 APR 2007
    </Field>
    <Field x={136} y={91} label="Date of expiry">
      15 APR 2012
    </Field>
    <rect y="108" width="200" height="28" fill="#fbfcfa" />
    <Mrz
      y={119}
      lines={[
        "P<UTOERIKSSON<<ANNA<MARIA<<<<<<<<<<<<<<<<<<<",
        "L898902C36UTO7408122F1204159ZE184226B<<<<<10",
      ]}
    />
    <rect y="136" width="200" height="136" fill="#efeadf" />
    <Rosette x={100} y={206} r={78} color="#b08c4f" opacity={0.28} />
    <path d="M0 136h200" stroke="#00000030" strokeWidth="1.2" />
    <Stamp
      x={56}
      y={176}
      turn={-9}
      color="#2b5fa8"
      place="NORTH QUAY"
      date="03 MAY 08"
    />
    <Stamp
      x={142}
      y={196}
      turn={12}
      color="#a8324a"
      place="ZENITH"
      date="21 SEP 09"
      round
    />
    <Stamp
      x={70}
      y={236}
      turn={5}
      color="#2c7a55"
      place="HIGH PASS"
      date="11 JAN 11"
    />
  </g>,
  <g key="voter">
    <rect width="200" height="272" fill="#d9efdf" />
    <Waves y={60} rows={64} color="#5fa67a" />
    <rect width="200" height="50" fill="#1f6b49" />
    <text x="100" y="22" fontSize="6" textAnchor="middle" fill="#fff">
      ZENITH ELECTION OFFICE
    </text>
    <text
      x="100"
      y="38"
      fontSize="13"
      fontWeight="600"
      textAnchor="middle"
      fill="#fff"
    >
      Voter card
    </text>
    <rect x="58" y="60" width="84" height="104" fill="#fff" />
    <Portrait
      x={61}
      y={63}
      width={78}
      back="#c3dccb"
      tone="#94b8a1"
      dark="#2e5743"
    />
    <Specimen x={100} y={140} size={15} />
    <Field x={16} y={180} label="Card number" size={10} found={78}>
      UTX0448129
    </Field>
    <Field x={122} y={180} label="Sex" size={10}>
      F
    </Field>
    <Field x={16} y={206} label="Name" size={9}>
      Anna Maria Eriksson
    </Field>
    <Field x={16} y={230} label="Father’s name">
      Nils Eriksson
    </Field>
    <Field x={122} y={230} label="Date of birth">
      12 AUG 1974
    </Field>
    <rect y="256" width="200" height="16" fill="#1f6b49" />
  </g>,
  <g key="visa">
    <rect width="200" height="272" fill="#f1ece2" />
    <Rosette x={100} y={215} r={74} color="#b08c4f" opacity={0.24} />
    <text x="186" y="18" fontSize="7" textAnchor="end" fill="#8b7a58">
      17
    </text>
    <g transform="translate(0 24)">
      <rect x="6" width="188" height="130" rx="3" fill="#e4dcf6" />
      <Rosette x={150} y={62} r={42} color="#6c4bc0" opacity={0.4} />
      <rect x="6" width="188" height="22" rx="3" fill="#5a3fa8" />
      <text x="14" y="15" fontSize="10" fontWeight="600" fill="#fff">
        VISA
      </text>
      <text x="186" y="15" fontSize="7" textAnchor="end" fill="#fff">
        Republic of Meridia
      </text>
      <Portrait
        x={14}
        y={30}
        width={46}
        back="#d0c3ee"
        tone="#ab98d8"
        dark="#493384"
      />
      <Field x={70} y={36} label="Visa number" size={8} found={56}>
        M4401873
      </Field>
      <Field x={138} y={36} label="Type" size={8}>
        Visit
      </Field>
      <Field x={70} y={56} label="Holder">
        ERIKSSON ANNA MARIA
      </Field>
      <Field x={70} y={74} label="Valid from">
        01 MAY 2008
      </Field>
      <Field x={138} y={74} label="Valid until">
        31 JUL 2008
      </Field>
      <rect x="6" y="102" width="188" height="28" rx="3" fill="#f8f6fd" />
      <Mrz
        y={113}
        lines={[
          "V<MRDERIKSSON<<ANNA<MARIA<<<<<<<<<<<<<<<<<<<",
          "M4401873<9UTO7408122F0807316<<<<<<<<<<<<<<<0",
        ]}
      />
      <Specimen x={40} y={76} size={9} />
    </g>
    <Stamp
      x={58}
      y={196}
      turn={-7}
      color="#a8324a"
      place="MERIDIA AIR"
      date="03 MAY 08"
    />
    <Stamp
      x={140}
      y={222}
      turn={14}
      color="#2b5fa8"
      place="PORT SOL"
      date="29 JUN 08"
      round
    />
  </g>,
  <g key="letter">
    <rect width="200" height="272" fill="#fdfcf8" />
    <circle cx="27" cy="29" r="10" fill="#a43078" />
    <path d="M21 29h12M27 23v12" stroke="#fff" strokeWidth="1.6" />
    <text x="43" y="27" fontSize="9" fontWeight="600" fill={INK}>
      Population register
    </text>
    <text x="43" y="36" fontSize="5" fill={SOFT}>
      Zenith district office
    </text>
    <Field x={17} y={58} label="Reference number" size={9} found={80}>
      PR-2026-008841
    </Field>
    <Field x={122} y={58} label="Date" size={9}>
      9 Jan 2026
    </Field>
    <text fontSize="6.5" fill={INK} y="92">
      <tspan x="17">Anna Maria Eriksson</tspan>
      <tspan x="17" dy="9.5">
        8 Lantern Row
      </tspan>
      <tspan x="17" dy="9.5">
        Zenith 40118
      </tspan>
    </text>
    <text x="17" y="134" fontSize="9" fontWeight="600" fill={INK}>
      Your entry has been updated
    </text>
    <text fontSize="6" fill="#3d444b" y="149">
      {[
        "We have recorded your new address. It is the one",
        "at the top of this letter, from 2 January 2026.",
        "",
        "Keep this letter. You can show it to your bank,",
        "your doctor or your school if they ask where you",
        "live. It is valid for twelve months.",
      ].map((line, index) => (
        <tspan key={index} x="17" y={149 + index * 9}>
          {line}
        </tspan>
      ))}
    </text>
    <Signature x={20} y={230} />
    <text x="17" y="246" fontSize="5.5" fill={SOFT}>
      Registrar, Zenith district
    </text>
    <Specimen x={142} y={228} size={16} />
  </g>,
];

export const SPECIMENS = cards.map((card, index) => (
  <svg
    key={index}
    viewBox="0 0 200 272"
    className="block size-full"
    textRendering="geometricPrecision"
  >
    {card}
  </svg>
));
