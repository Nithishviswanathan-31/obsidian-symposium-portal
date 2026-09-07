"use client";

import { FormEvent, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";

import { useAuth } from "@/components/auth-provider";

function homeForRole(role: "PARTICIPANT" | "JUDGE" | "ADMIN"): string {
  if (role === "ADMIN") return "/admin";
  if (role === "JUDGE") return "/judge";
  return "/participant";
}

export function LoginForm() {
  const { signIn, loading, error } = useAuth();
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [submitted, setSubmitted] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSubmitted(true);
    try {
      const signedIn = await signIn(email, password);
      router.replace(homeForRole(signedIn.role));
    } catch {
      setSubmitted(false);
    }
  }

  return (
    <form className="auth-form" onSubmit={submit}>
      <label>Email<input name="email" type="email" autoComplete="email" value={email} onChange={(event) => setEmail(event.target.value)} required /></label>
      <label>Password<input name="password" type="password" autoComplete="current-password" value={password} onChange={(event) => setPassword(event.target.value)} required /></label>
      {error ? <p className="form-error" role="alert">{error}</p> : null}
      <button type="submit" disabled={loading || submitted}>{submitted ? "Signing in…" : "Sign in"}</button>
      <p className="form-note">New here? <Link href="/register">Create a participant account</Link></p>
    </form>
  );
}

export function RegisterForm() {
  const { signUp, loading, error } = useAuth();
  const router = useRouter();
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [submitted, setSubmitted] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSubmitted(true);
    try {
      const signedUp = await signUp(email, fullName, password);
      router.replace(homeForRole(signedUp.role));
    } catch {
      setSubmitted(false);
    }
  }

  return (
    <form className="auth-form" onSubmit={submit}>
      <label>Full name<input name="full_name" type="text" autoComplete="name" value={fullName} onChange={(event) => setFullName(event.target.value)} required /></label>
      <label>Email<input name="email" type="email" autoComplete="email" value={email} onChange={(event) => setEmail(event.target.value)} required /></label>
      <label>Password<input name="password" type="password" autoComplete="new-password" minLength={12} value={password} onChange={(event) => setPassword(event.target.value)} required /></label>
      {error ? <p className="form-error" role="alert">{error}</p> : null}
      <button type="submit" disabled={loading || submitted}>{submitted ? "Creating account…" : "Create account"}</button>
      <p className="form-note">Already registered? <Link href="/login">Sign in</Link></p>
    </form>
  );
}
