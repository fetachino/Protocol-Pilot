import Link from "next/link";

interface LogoProps {
  showWordmark?: boolean;
  size?: number;
  href?: string;
}

/** Brand mark: a paper plane inside a dashed flight orbit on deep forest ink. */
export function LogoMark({ size = 42 }: { size?: number }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 64 64"
      role="img"
      aria-label="ProtocolPilot logo"
      className="logo-mark"
    >
      <rect width="64" height="64" rx="16" fill="#132019" />
      <circle
        cx="32"
        cy="33"
        r="21"
        fill="none"
        stroke="#C8E06A"
        strokeWidth="1.8"
        strokeDasharray="2.5 5.5"
        strokeLinecap="round"
        opacity="0.82"
      />
      <path d="M12 32 L51 14 L38 51 L29 35 Z" fill="#F4EEE1" />
      <path d="M29 35 L51 14 L27 29 Z" fill="#C65A3A" />
      <path d="M29 35 L38 51 L34 37.5 Z" fill="#E2A53C" opacity="0.92" />
      <circle cx="51" cy="14" r="3.4" fill="#E2A53C" />
      <path d="M10 49 L20 49" stroke="#C8E06A" strokeWidth="2.4" strokeLinecap="round" />
      <path d="M14 55 L18 55" stroke="#C8E06A" strokeWidth="2.4" strokeLinecap="round" />
    </svg>
  );
}

export default function Logo({ showWordmark = true, size = 42, href = "/" }: LogoProps) {
  const content = (
    <>
      <LogoMark size={size} />
      {showWordmark ? (
        <span className="logo-wordmark">
          <span className="logo-wordmark-main">Protocol</span>
          <span className="logo-wordmark-accent">Pilot</span>
        </span>
      ) : null}
    </>
  );

  if (!href) return <span className="logo-lockup">{content}</span>;
  return (
    <Link href={href} className="logo-lockup" aria-label="ProtocolPilot home">
      {content}
    </Link>
  );
}
