"use client";

import Link from "next/link";
import { LogOut, User } from "lucide-react";
import { useEffect, useState } from "react";

import { clearUser, getUsername } from "@/lib/api";

export function UserChip() {
  const [username, setUsername] = useState("");

  useEffect(() => {
    setUsername(getUsername());
  }, []);

  if (!username) {
    return (
      <Link href="/login" className="inline-flex h-9 items-center gap-2 rounded-md bg-[#1d2522] px-3 text-sm font-medium text-white">
        <User className="h-4 w-4" />
        Sign in
      </Link>
    );
  }

  return (
    <div className="flex items-center gap-2 rounded-md border border-border bg-muted px-2 py-1">
      <Link href="/profile" className="inline-flex h-7 items-center gap-1.5 px-1 text-sm font-medium text-[#1d2522]">
        <User className="h-4 w-4 text-primary" />
        {username}
      </Link>
      <button
        aria-label="Switch user"
        className="inline-flex h-7 w-7 items-center justify-center rounded hover:bg-white"
        onClick={() => {
          clearUser();
          window.location.href = "/login";
        }}
      >
        <LogOut className="h-4 w-4" />
      </button>
    </div>
  );
}
