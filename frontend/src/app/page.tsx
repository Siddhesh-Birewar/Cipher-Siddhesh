import Link from "next/link";
import { ArrowRight, FileText, Lock, ShieldCheck, Search } from "lucide-react";

const DOMAIN_WORKSPACES = [
  {
    slug: "cybercrime",
    label: "Cybercrime",
    desc: "Phishing, account compromise, impersonation & digital offences",
    badge: "CYBERCRIME",
  },
  {
    slug: "online-fraud",
    label: "Online Fraud",
    desc: "UPI, banking, OTP, investment & e-commerce financial fraud",
    badge: "ONLINE_FRAUD",
  },
  {
    slug: "women-safety",
    label: "Women Safety",
    desc: "Restricted specialist clearance required · Identity-protected",
    badge: "WOMEN_SAFETY",
  },
  {
    slug: "child-safety",
    label: "Child Safety",
    desc: "Safeguarding clearance required · Protected handling",
    badge: "CHILD_SAFETY",
  },
];

export default function HomePage() {
  return (
    <div className="min-h-screen bg-[#f6f6f9] text-[#141414]">
      <header className="border-b border-[#e8e8ec] bg-white">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-6 py-4">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-[#1b1a33] text-white">
              <ShieldCheck className="h-5 w-5" />
            </div>
            <div>
              <p className="text-sm font-semibold tracking-wide text-[#141414]">
                CIPHER
              </p>
              <p className="text-[11px] text-[#6b6e78]">
                Unified Grievance Redressal Platform
              </p>
            </div>
          </div>
          <nav className="flex items-center gap-3 text-xs font-medium">
            <Link
              href="/citizen/intake"
              className="rounded-md px-3 py-1.5 text-[#4a4d57] hover:bg-slate-100 hover:text-[#141414]"
            >
              Report Grievance
            </Link>
            <Link
              href="/citizen/dashboard"
              className="rounded-md px-3 py-1.5 text-[#4a4d57] hover:bg-slate-100 hover:text-[#141414]"
            >
              Track Grievance
            </Link>
            <Link
              href="/admin/login"
              className="rounded-md bg-[#1b1a33] px-3.5 py-1.5 text-white hover:bg-indigo-900"
            >
              Administrator Sign-In
            </Link>
          </nav>
        </div>
      </header>

      <main className="mx-auto max-w-6xl space-y-10 px-6 py-12">
        <section className="max-w-3xl space-y-3">
          <p className="inline-block rounded-full border border-indigo-200 bg-indigo-50 px-3 py-1 text-[11px] font-semibold uppercase tracking-wider text-indigo-800">
            Four-Domain Specialized Portal
          </p>
          <h1 className="font-display text-3xl font-semibold tracking-tight text-[#141414] sm:text-4xl">
            Report, track, and govern grievances across one verified platform.
          </h1>
          <p className="text-sm leading-relaxed text-[#4a4d57]">
            Citizens can submit complaints in natural language via Web, Telegram, or
            Gmail and track status or dispute resolutions. Authorized administrators
            access live domain-isolated workspaces backed by Supabase PostgreSQL,
            Case Memory, OPA Policy Enforcement, Duplicate Detection, Predictive
            Intelligence, and the Action Orchestrator.
          </p>
        </section>

        <section className="grid gap-5 md:grid-cols-2">
          <div className="flex flex-col justify-between rounded-xl border border-[#e8e8ec] bg-white p-6 shadow-sm">
            <div className="space-y-3">
              <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-indigo-50 text-indigo-700">
                <FileText className="h-5 w-5" />
              </div>
              <h2 className="text-lg font-semibold text-[#141414]">
                Citizen Portal
              </h2>
              <p className="text-xs leading-relaxed text-[#4a4d57]">
                Describe your grievance in English, Hindi, Marathi, or other supported
                Indian languages using text, voice, or evidence attachments. Review and
                confirm every extracted detail before final submission.
              </p>
            </div>
            <div className="mt-6 flex flex-wrap gap-3">
              <Link
                href="/citizen/intake"
                className="inline-flex items-center gap-1.5 rounded-md bg-[#1b1a33] px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-900"
              >
                Start Grievance Report
                <ArrowRight className="h-3.5 w-3.5" />
              </Link>
              <Link
                href="/citizen/dashboard"
                className="inline-flex items-center gap-1.5 rounded-md border border-[#c9cce0] bg-white px-4 py-2 text-xs font-semibold text-[#141414] hover:bg-slate-50"
              >
                <Search className="h-3.5 w-3.5" />
                Track / Dispute My Case
              </Link>
            </div>
          </div>

          <div className="flex flex-col justify-between rounded-xl border border-[#e8e8ec] bg-[#1b1a33] p-6 text-white shadow-sm">
            <div className="space-y-3">
              <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-white/10 text-indigo-200">
                <Lock className="h-5 w-5" />
              </div>
              <h2 className="text-lg font-semibold text-white">
                Administrator Portal
              </h2>
              <p className="text-xs leading-relaxed text-indigo-100/85">
                Centralized Supabase Auth sign-in enforcing server-side role, domain,
                and restricted-clearance boundaries across four domain workspaces plus
                District Administrator and Read-Only Auditor access.
              </p>
            </div>
            <div className="mt-6 flex flex-wrap gap-3">
              <Link
                href="/admin/login"
                className="inline-flex items-center gap-1.5 rounded-md bg-white px-4 py-2 text-xs font-semibold text-[#1b1a33] hover:bg-indigo-50"
              >
                Open Administrator Sign-In
                <ArrowRight className="h-3.5 w-3.5" />
              </Link>
            </div>
          </div>
        </section>

        <section className="space-y-3">
          <h2 className="text-xs font-semibold uppercase tracking-wider text-[#6b6e78]">
            Authorized Administrator Workspaces
          </h2>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            {DOMAIN_WORKSPACES.map((w) => (
              <Link
                key={w.slug}
                href={`/admin/login?domain=${encodeURIComponent(w.badge)}`}
                className="rounded-lg border border-[#e8e8ec] bg-white p-4 transition hover:border-indigo-400 hover:shadow-sm"
              >
                <span className="inline-block rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[10px] font-semibold text-slate-700">
                  {w.badge}
                </span>
                <p className="mt-2 text-sm font-semibold text-[#141414]">
                  {w.label}
                </p>
                <p className="mt-1 text-xs leading-relaxed text-[#6b6e78]">
                  {w.desc}
                </p>
              </Link>
            ))}
          </div>
        </section>
      </main>
    </div>
  );
}
