import type { Metadata } from "next";
import type { ReactNode } from "react";
import "./globals.css";
import { AuthProvider } from "@/components/auth-provider";
import { PortalShell } from "@/components/layout/PortalShell";

export const metadata: Metadata = {
  title: "OBSIDIAN | Symposium",
  description: "Symposium registration and event management portal.",
  robots: { index: false, follow: false },
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body><AuthProvider><PortalShell>{children}</PortalShell></AuthProvider></body>
    </html>
  );
}
