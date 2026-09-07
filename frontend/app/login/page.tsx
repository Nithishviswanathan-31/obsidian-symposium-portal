import { LoginForm } from "@/components/auth-form";

export default function LoginPage() {
  return <main className="auth-main"><div className="auth-intro"><p className="eyebrow">OBSIDIAN account</p><h1>Welcome back.</h1><p className="page-lede">Your programme, registrations, and next move are waiting.</p></div><div className="auth-card"><LoginForm /></div></main>;
}
