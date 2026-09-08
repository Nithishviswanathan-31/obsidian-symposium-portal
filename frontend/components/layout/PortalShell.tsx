"use client";

import Link from "next/link";
import Image from "next/image";
import { usePathname } from "next/navigation";
import { useRouter } from "next/navigation";
import { useEffect, type ReactNode } from "react";

import { useAuth } from "@/components/auth-provider";
import { CoordinatorSection } from "@/components/public/CoordinatorSection";

type WorkspaceKind = "participant" | "judge" | "admin";

const workspaceLinks: Record<WorkspaceKind, { label: string; href: string }[]> = {
  participant: [
    { label: "Overview", href: "/participant" },
    { label: "Events", href: "/participant/events" },
    { label: "Registrations", href: "/participant/registrations" },
    { label: "Teams", href: "/participant/teams" },
    { label: "Attendance", href: "/participant/attendance" },
    { label: "Notifications", href: "/participant/notifications" },
    { label: "Results", href: "/participant/results" },
    { label: "Certificates", href: "/participant/certificates" },
  ],
  judge: [
    { label: "Overview", href: "/judge" },
    { label: "Assignments", href: "/judge/assignments" },
  ],
  admin: [
    { label: "Overview", href: "/admin" },
    { label: "Registrations", href: "/admin/registrations" },
    { label: "On-Spot Registration", href: "/admin/on-spot" },
    { label: "Participants", href: "/admin/participants" },
    { label: "Teams", href: "/admin/teams" },
    { label: "Payments", href: "/admin/payments" },
    { label: "Events", href: "/admin/events" },
    { label: "Venues", href: "/admin/venues" },
    { label: "Schedules", href: "/admin/schedules" },
    { label: "Judging", href: "/admin/judging" },
    { label: "Results", href: "/admin/results" },
    { label: "Certificates", href: "/admin/certificates" },
    { label: "Attendance", href: "/admin/attendance" },
    { label: "Notifications", href: "/admin/notifications" },
    { label: "Reports", href: "/admin/reports" },
    { label: "Audit logs", href: "/admin/audit-logs" },
  ],
};

function Brand({ compact = false }: { compact?: boolean }) {
  return (
    <Link className={`brand ${compact ? "brand-compact" : ""}`} href="/" aria-label="OBSIDIAN home">
      <Image className="brand-logo" src="/assets/obsidian-logo.png" alt="OBSIDIAN" width={172} height={96} priority={compact} />
      <span className="brand-copy"><small>Registration &amp; events</small></span>
    </Link>
  );
}

function workspaceForPath(pathname: string): WorkspaceKind | null {
  if (pathname.startsWith("/admin")) return "admin";
  if (pathname.startsWith("/judge")) return "judge";
  if (pathname.startsWith("/participant")) return "participant";
  return null;
}

function workspaceForRole(role: "PARTICIPANT" | "JUDGE" | "ADMIN"): WorkspaceKind {
  if (role === "ADMIN") return "admin";
  if (role === "JUDGE") return "judge";
  return "participant";
}

function homeForRole(role: "PARTICIPANT" | "JUDGE" | "ADMIN"): string {
  if (role === "ADMIN") return "/admin";
  if (role === "JUDGE") return "/judge";
  return "/participant";
}

function PublicNav() {
  return (
    <nav className="public-nav" aria-label="Main navigation">
      <Link href="/events">Events</Link>
      <Link href="/login">Sign in</Link>
      <Link className="nav-cta" href="/register">Create account</Link>
    </nav>
  );
}

function WorkspaceNav({ kind, pathname }: { kind: WorkspaceKind; pathname: string }) {
  const labels = { participant: "Participant workspace", judge: "Judge workspace", admin: "OBSIDIAN operations" };
  return (
    <aside className={`workspace-sidebar sidebar-${kind}`} aria-label={labels[kind]}>
      <div className="sidebar-heading"><span className="sidebar-kicker">Workspace</span><strong>{labels[kind]}</strong></div>
      <nav className="workspace-nav" aria-label={`${labels[kind]} navigation`}>
        {workspaceLinks[kind].map((link) => (
          <Link className={pathname === link.href || pathname.startsWith(`${link.href}/`) ? "active" : ""} href={link.href} key={link.href}>
            <span className="nav-index" aria-hidden="true">{String(workspaceLinks[kind].indexOf(link) + 1).padStart(2, "0")}</span>
            {link.label}
          </Link>
        ))}
      </nav>
      <Link className="sidebar-home" href="/">← Public portal</Link>
    </aside>
  );
}

export function PortalShell({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const workspace = workspaceForPath(pathname);
  const { user, loading, signOut } = useAuth();

  useEffect(() => {
    if (!workspace || loading) return;
    if (!user) {
      router.replace("/login");
      return;
    }
    if (workspaceForRole(user.role) !== workspace) router.replace(homeForRole(user.role));
  }, [loading, router, user, workspace]);

  if (workspace && loading) {
    return <div className="site-frame workspace-frame"><header className="topbar"><Brand compact /></header><main className="workspace-main"><p role="status">Loading your session…</p></main></div>;
  }
  if (workspace && !user) {
    return <div className="site-frame workspace-frame"><header className="topbar"><Brand compact /></header><main className="workspace-main"><p role="status">Redirecting to sign in…</p></main></div>;
  }
  if (workspace && user && workspaceForRole(user.role) !== workspace) {
    return <div className="site-frame workspace-frame"><header className="topbar"><Brand compact /></header><main className="workspace-main"><p role="status">Opening your workspace…</p></main></div>;
  }

  return (
    <div className={`site-frame ${workspace ? "workspace-frame" : "public-frame"}`}>
      <header className="topbar">
        <Brand compact={Boolean(workspace)} />
        {workspace ? (
          <div className="topbar-account">
            <span className="account-role">{loading ? "Loading session" : user?.role ?? "Protected area"}</span>
            {user ? <button className="text-button" type="button" onClick={() => void signOut()}>Sign out</button> : <Link className="text-button" href="/login">Sign in</Link>}
          </div>
        ) : <PublicNav />}
      </header>
      {workspace ? (
        <div className="workspace-layout">
          <WorkspaceNav kind={workspace} pathname={pathname} />
          <div className="workspace-main">{children}</div>
        </div>
      ) : <div className="public-content">{children}</div>}
      {!workspace ? <footer className="site-footer"><CoordinatorSection /><div><Brand /><p>Ideas, entries, and people worth bringing into the room.</p></div><div className="footer-links"><Link href="/events">Explore events</Link><Link href="/login">Participant login</Link><Link href="/register">Create account</Link></div><small>© {new Date().getFullYear()} OBSIDIAN Symposium</small></footer> : null}
    </div>
  );
}

export { Brand };
