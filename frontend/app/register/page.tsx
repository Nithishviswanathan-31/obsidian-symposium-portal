import { RegisterForm } from "@/components/auth-form";

export default function RegisterPage() {
  return <main className="auth-main"><div className="auth-intro"><p className="eyebrow">OBSIDIAN account</p><h1>Make room for your idea.</h1><p className="page-lede">Create a participant account and keep every event step in one place.</p></div><div className="auth-card"><RegisterForm /></div></main>;
}
