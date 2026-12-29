import Link from "next/link";
import { ArrowRight, Cast, Globe, ShieldCheck, Smartphone } from "lucide-react";

export default function LandingPage() {
  return (
    <div className="min-h-screen bg-[var(--bg)] text-[var(--text)]">
      <header className="border-b border-[var(--border)] bg-[var(--surface)]">
        <div className="max-w-7xl mx-auto px-6 h-16 flex items-center justify-between">
          <div className="flex items-center gap-2.5 font-bold text-lg">
            <span className="h-8 w-8 rounded-lg bg-[#635BFF] text-white flex items-center justify-center text-sm font-extrabold">
              OC
            </span>
            <span>OmniControl</span>
          </div>
          <div className="flex items-center gap-3">
            <Link href="/report" className="px-4 py-2 text-sm font-medium hover:text-[#635BFF]">
              Public Reports
            </Link>
            <Link href="/submit" className="px-4 py-2 text-sm font-medium hover:text-[#635BFF]">
              Submit App
            </Link>
            <Link
              href="/login"
              className="px-4 py-2 rounded-lg bg-[#635BFF] hover:bg-[#5249F5] text-white text-sm font-medium"
            >
              Sign In
            </Link>
          </div>
        </div>
      </header>

      <section className="max-w-7xl mx-auto px-6 py-20 text-center">
        <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-[#635BFF]/10 text-[#635BFF] text-xs font-semibold mb-6">
          Real-Time Multi-Device Control • Any Wi-Fi or Mobile Network
        </div>
        <h1 className="text-4xl sm:text-5xl font-extrabold tracking-tight max-w-3xl mx-auto leading-tight">
          Control Multiple Android &amp; PC Devices Simultaneously From One Console
        </h1>
        <p className="mt-5 text-lg text-[var(--text-muted)] max-w-2xl mx-auto">
          Connect authorized Android phones and desktop agents over any Wi-Fi or cellular network using
          secure WebSockets and WebRTC. Stream live screens and mirror clicks, typing, and navigation
          across All, Selected, or Single devices in real time.
        </p>
        <div className="mt-8 flex flex-wrap justify-center gap-4">
          <Link
            href="/submit"
            className="inline-flex items-center gap-2 px-6 py-3 rounded-lg bg-[#635BFF] hover:bg-[#5249F5] text-white font-semibold"
          >
            Submit App Packages <ArrowRight className="h-4 w-4" />
          </Link>
          <Link
            href="/report"
            className="inline-flex items-center gap-2 px-6 py-3 rounded-lg border border-[var(--border)] bg-[var(--surface)] font-semibold"
          >
            View Testing Reports
          </Link>
        </div>
      </section>

      <section className="max-w-7xl mx-auto px-6 pb-20 grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
        {[
          {
            icon: Cast,
            title: "Synchronized Master Mode",
            desc: "Tap, swipe, type, or navigate once and mirror the exact action across 10+ selected devices simultaneously.",
          },
          {
            icon: Globe,
            title: "Cross-Network Wi-Fi & 4G/5G",
            desc: "Outbound WSS/WebRTC connections with STUN/TURN work across home Wi-Fi, office Wi-Fi, and mobile data.",
          },
          {
            icon: Smartphone,
            title: "Live Screen Streaming",
            desc: "View live screens of every connected device with battery, IP, OS, and network telemetry.",
          },
          {
            icon: ShieldCheck,
            title: "Explicit Pairing & Revocation",
            desc: "6-digit/QR pairing codes, Android Accessibility & MediaProjection consent, and instant token revocation.",
          },
        ].map((f) => {
          const Icon = f.icon;
          return (
            <div key={f.title} className="p-6 rounded-xl border border-[var(--border)] bg-[var(--surface)] shadow-sm">
              <div className="h-10 w-10 rounded-lg bg-[#635BFF]/10 text-[#635BFF] flex items-center justify-center mb-4">
                <Icon className="h-5 w-5" />
              </div>
              <h3 className="font-semibold text-base mb-2">{f.title}</h3>
              <p className="text-sm text-[var(--text-muted)]">{f.desc}</p>
            </div>
          );
        })}
      </section>
    </div>
  );
}
