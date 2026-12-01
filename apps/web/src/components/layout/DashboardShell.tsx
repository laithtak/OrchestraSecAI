"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";

const nav = [
  { href: "/dashboard", label: "Dashboard" },
  { href: "/grc", label: "GRC" },
  { href: "/vulnerabilities", label: "Vulnerabilities" },
  { href: "/targets", label: "Targets" },
  { href: "/scans", label: "Scans" },
];

export function DashboardShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();

  const logout = () => {
    localStorage.removeItem("access_token");
    router.push("/login");
  };

  return (
    <div className="min-h-screen bg-slate-50">
      <header className="border-b bg-white">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-x-5 gap-y-3 px-4 py-4">
          <span className="text-lg font-semibold text-brand">OrchestraSecAI</span>
          <nav aria-label="Main navigation" className="order-last flex w-full flex-wrap gap-x-4 gap-y-2 sm:order-none sm:w-auto">
            {nav.map((item) => (
              <Link
                key={item.href}
                href={item.href}
                aria-current={pathname.startsWith(item.href) ? "page" : undefined}
                className={
                  pathname.startsWith(item.href)
                    ? "font-medium text-brand"
                    : "text-slate-600 hover:text-brand"
                }
              >
                {item.label}
              </Link>
            ))}
          </nav>
          <button onClick={logout} className="text-sm text-slate-600 hover:text-brand">
            Logout
          </button>
        </div>
      </header>
      <main className="mx-auto max-w-6xl px-4 py-8">{children}</main>
      <footer className="mx-auto max-w-6xl px-4 pb-8 text-xs text-amber-700">
        Scans run only against DNS-verified targets, limited to the verified hostname. Active probes are off unless explicitly enabled per scan.
      </footer>
    </div>
  );
}
