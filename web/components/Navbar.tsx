"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { Moon, Sun, Zap } from "lucide-react";
import { useEffect, useState } from "react";

const NAV_LINKS = [
  { href: "/", label: "Dashboard" },
  { href: "/tenders/new", label: "Ingest Document" },
];

export default function Navbar() {
  const pathname = usePathname();
  const [dark, setDark] = useState(false);

  useEffect(() => {
    document.documentElement.classList.toggle("dark", dark);
  }, [dark]);

  return (
    <nav className="navbar">
      <div className="flex items-center gap-5">
        {/* Brand */}
        <Link href="/" className="navbar-brand group">
          <div className="navbar-logo">
            <Zap className="h-5 w-5" />
          </div>
          <div>
            <div className="navbar-title">TIS</div>
            <div className="navbar-subtitle">Tender Intelligence Studio</div>
          </div>
        </Link>

        {/* System Badge */}
        <span className="navbar-badge">
          AI-Powered Tender Analysis System
        </span>
      </div>

      <div className="navbar-links">
        {NAV_LINKS.map((link) => (
          <Link
            key={link.href}
            href={link.href}
            className={`navbar-link ${pathname === link.href ? "active" : ""}`}
          >
            {link.label}
          </Link>
        ))}

        {/* Separator */}
        <div className="mx-2 h-5 w-px bg-white/15" />

        {/* Dark Mode Toggle */}
        <button
          onClick={() => setDark(!dark)}
          className="rounded-lg p-2 text-white/50 transition-colors hover:text-white hover:bg-white/10"
          aria-label="Toggle dark mode"
        >
          {dark ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
        </button>
      </div>
    </nav>
  );
}
