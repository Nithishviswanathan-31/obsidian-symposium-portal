import Link from "next/link";

import { LiveEventGrid } from "@/components/public/LiveEventGrid";
import { SectionHeader } from "@/components/ui/PageHeader";

export function HomePage() {
  return (
    <main className="home-main">
      <section className="hero-section" aria-labelledby="hero-title">
        <div className="hero-copy"><p className="eyebrow">Connect · compete · create</p><h1 id="hero-title">Ideas that<br /><em>move the room.</em></h1><p className="hero-lede">OBSIDIAN is a symposium for people who turn a sharp question into something the room can feel.</p><div className="hero-actions"><Link className="button button-primary" href="/events">Explore events <span aria-hidden="true">→</span></Link><Link className="button button-quiet" href="/register">Create participant account</Link></div></div>
        <div className="hero-aside"><span className="hero-glyph" aria-hidden="true">◒</span><p>Registration &amp; events<br />for the curious.</p><span className="hero-scroll">Scroll to explore ↓</span></div>
      </section>
      <section className="info-band" aria-label="Programme highlights"><div><strong>01</strong><span>Signature events</span><p>Challenges with room for a point of view.</p></div><div><strong>02</strong><span>Simple, fair pricing</span><p>Clear entry fees. No surprises at checkout.</p></div><div><strong>03</strong><span>One live programme</span><p>Briefs, schedules, and updates in one place.</p></div></section>
      <section className="programme-section" aria-labelledby="programme-title"><SectionHeader eyebrow="The programme" title="Choose your challenge" description="Explore the current public catalogue and find the room where your idea belongs." /><LiveEventGrid /></section>
      <section className="feature-section" aria-labelledby="feature-title"><SectionHeader eyebrow="Make it yours" title="A better way to show up." /><div className="feature-grid"><article><span>01</span><h3>Read the brief</h3><p>Start with the question, the rules, and the details that make each event distinct.</p></article><article><span>02</span><h3>Build your entry</h3><p>Register as an individual or with your team, then keep every next step together.</p></article><article><span>03</span><h3>Stay event-ready</h3><p>Follow attendance, judging, results, certificates, and notifications from your workspace.</p></article></div></section>
    </main>
  );
}
