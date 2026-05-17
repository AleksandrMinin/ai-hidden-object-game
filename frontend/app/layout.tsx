import type { Metadata } from "next";
import type { ReactNode } from "react";
import Link from "next/link";
import { Layers3, PlaySquare, Trophy, User } from "lucide-react";

import { UserChip } from "@/components/user-chip";
import "./globals.css";

export const metadata: Metadata = {
  title: "AI Hidden Object Game",
  description: "Upload an image and turn it into a hidden object level."
};

const nav = [
  { href: "/dashboard", label: "Play", icon: PlaySquare },
  { href: "/levels", label: "Manage", icon: Layers3 },
  { href: "/leaderboard", label: "Leaderboard", icon: Trophy },
  { href: "/profile", label: "Profile", icon: User }
];

export default function RootLayout({ children }: Readonly<{ children: ReactNode }>) {
  return (
    <html lang="en">
      <body className="min-h-screen">
        <div className="border-b border-border bg-white">
          <div className="mx-auto flex max-w-7xl items-center justify-between px-4 py-3">
            <Link href="/dashboard" className="flex items-center gap-2 font-semibold">
              <img src="/logo.svg" alt="" className="h-8 w-8 rounded-md" />
              Hidden Object AI
            </Link>
            <div className="flex items-center gap-2">
              <nav className="flex items-center gap-1">
                {nav.map((item) => (
                  <Link
                    key={item.href}
                    href={item.href}
                    className="inline-flex h-9 items-center gap-2 rounded-md px-3 text-sm text-[#43504b] hover:bg-muted"
                  >
                    <item.icon className="h-4 w-4" />
                    <span className="hidden sm:inline">{item.label}</span>
                  </Link>
                ))}
              </nav>
              <UserChip />
            </div>
          </div>
        </div>
        <main className="mx-auto max-w-7xl px-4 py-6">{children}</main>
      </body>
    </html>
  );
}
