"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";

import { useAuth } from "@/components/auth-provider";

export default function AccountPage() {
  const router = useRouter();
  const { user, loading, error, signOut } = useAuth();

  useEffect(() => {
    if (!loading && !user) router.replace("/login");
  }, [loading, router, user]);

  if (loading) return <main><p className="eyebrow">OBSIDIAN account</p><p>Loading your session…</p></main>;
  if (!user) return <main><p role="status">Redirecting to sign in…</p></main>;
  return <main><p className="eyebrow">OBSIDIAN account</p><h1>Welcome, {user.full_name}.</h1><p className="intro">Signed in as {user.email}.</p>{error ? <p className="form-error" role="alert">{error}</p> : null}<button type="button" onClick={() => void signOut()}>Sign out</button></main>;
}
