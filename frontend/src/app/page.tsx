import Link from "next/link";
import { ArrowRight, CheckCircle2, ShieldCheck, Smartphone, Users, Activity } from "lucide-react";

export default function LandingPage() {
  return (
    <div className="min-h-screen bg-[var(--bg)] text-[var(--text)]">
      <header className="border-b border-[var(--border)] bg-[var(--surface)]">
        <div className="max-w-7xl mx-auto px-6 h-16 flex items-center justify-between">
          <div className="flex items-center gap-2.5 font-bold text-lg">
            <span className="h-8 w-8 rounded-lg bg-[#635BFF] text-white flex items-center justify-center text-sm font-extrabold">
              AT
            </span>
            <span>AppTestHub</span>
          </div>
          <div className="flex items-center gap-3">
            <Link href="/login" className="px-4 py-2 text-sm font-medium hover:text-[#635BFF]">
              Sign In
            </Link>
            <Link
              href="/register"
              className="px-4 py-2 rounded-lg bg-[#635BFF] hover:bg-[#5249F5] text-white text-sm font-medium transition-colors"
            >
              Get Started
            </Link>
          </div>
        </div>
      </header>

      <section className="max-w-7xl mx-auto px-6 py-20 text-center">
        <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-[#635BFF]/10 text-[#635BFF] text-xs font-semibold mb-6">
          Production Android QA &amp; Google Play Closed Testing
        </div>
        <h1 className="text-4xl sm:text-5xl font-extrabold tracking-tight max-w-3xl mx-auto leading-tight">
          Ship Reliable Android Apps Before Google Play Production Release
        </h1>
        <p className="mt-5 text-lg text-[var(--text-muted)] max-w-2xl mx-auto">
          Combine real ADB &amp; Appium UIAutomator2 automated device testing with verified human
          closed-testing campaigns, crash diagnostics, and audit-ready PDF reports.
        </p>
        <div className="mt-8 flex flex-wrap justify-center gap-4">
          <Link
            href="/register"
            className="inline-flex items-center gap-2 px-6 py-3 rounded-lg bg-[#635BFF] hover:bg-[#5249F5] text-white font-semibold transition-colors"
          >
            Start Testing Free <ArrowRight className="h-4 w-4" />
          </Link>
          <Link
            href="/login"
            className="inline-flex items-center gap-2 px-6 py-3 rounded-lg border border-[var(--border)] bg-[var(--surface)] font-semibold hover:bg-[var(--surface-muted)] transition-colors"
          >
            Open Developer Console
          </Link>
        </div>
      </section>

      <section className="max-w-7xl mx-auto px-6 pb-20 grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
        {[
          {
            icon: Smartphone,
            title: "Real Device & Emulator QA",
            desc: "Install, launch, UI, logcat crash/ANR, performance, and network tests via ADB & Appium.",
          },
          {
            icon: Users,
            title: "Verified Human Testers",
            desc: "Recruit real Android testers and track invitations, verified opt-ins, installs, and feedback separately.",
          },
          {
            icon: Activity,
            title: "Live Socket.IO Monitoring",
            desc: "Watch test job execution progress, screenshots, and error logs in real time.",
          },
          {
            icon: ShieldCheck,
            title: "Policy-Compliant Workflow",
            desc: "Zero fake opt-ins or simulated results. Google Play Console remains the authoritative source.",
          },
        ].map((f) => {
          const Icon = f.icon;
          return (
            <div
              key={f.title}
              className="p-6 rounded-xl border border-[var(--border)] bg-[var(--surface)] shadow-sm"
            >
              <div className="h-10 w-10 rounded-lg bg-[#635BFF]/10 text-[#635BFF] flex items-center justify-center mb-4">
                <Icon className="h-5 w-5" />
              </div>
              <h3 className="font-semibold text-base mb-2">{f.title}</h3>
              <p className="text-sm text-[var(--text-muted)]">{f.desc}</p>
            </div>
          );
        })}
      </section>

      <footer className="border-t border-[var(--border)] py-8 text-center text-sm text-[var(--text-muted)]">
        <div className="flex items-center justify-center gap-2 mb-1">
          <CheckCircle2 className="h-4 w-4 text-[#16A36A]" />
          <span>AppTestHub — Built for Android Developers &amp; QA Teams</span>
        </div>
      </footer>
    </div>
  );
}
