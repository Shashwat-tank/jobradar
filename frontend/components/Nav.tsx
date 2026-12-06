"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";

const LINKS = [
  { href: "/", label: "Dashboard" },
  { href: "/jobs", label: "Jobs" },
  { href: "/match", label: "Resume match" },
  { href: "/salary", label: "Salary model" },
  { href: "/about", label: "How it works" },
];

export function Logo() {
  return (
    <svg width="26" height="26" viewBox="0 0 32 32" aria-hidden>
      <circle cx="16" cy="16" r="14" fill="none" stroke="#338ced" strokeWidth="2" opacity=".35" />
      <circle cx="16" cy="16" r="9" fill="none" stroke="#338ced" strokeWidth="2" opacity=".6" />
      <circle cx="16" cy="16" r="3" fill="#338ced" />
      <path d="M16 16 L27 7" stroke="#efefef" strokeWidth="2" strokeLinecap="round" />
      <circle cx="23" cy="20" r="2" fill="#e76624" />
    </svg>
  );
}

export default function Nav() {
  const path = usePathname();
  return (
    <nav className="nav">
      <Link href="/" className="brand">
        <Logo /> JobRadar
      </Link>
      <div className="nav-links">
        {LINKS.map((l) => (
          <Link key={l.href} href={l.href} className={(l.href === "/" ? path === "/" : path.startsWith(l.href)) ? "active" : ""}>
            {l.label}
          </Link>
        ))}
      </div>
      <div className="nav-right">Canadian tech job market, refreshed daily</div>
    </nav>
  );
}
