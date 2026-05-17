"use client";

import { useEffect, useState } from "react";

import { Button, Panel } from "@/components/ui";
import { api, clearUser, getUserId, getUsername } from "@/lib/api";
import type { Stats, User } from "@/lib/types";

export default function ProfilePage() {
  const [stats, setStats] = useState<Stats | null>(null);
  const [userId, setUserId] = useState("");
  const [user, setUser] = useState<User | null>(null);

  useEffect(() => {
    setUserId(getUserId());
    setUser(getUsername() ? { id: getUserId(), username: getUsername(), created_at: "" } : null);
    api.me().then(setUser).catch(() => {});
    api.stats().then(setStats).catch(console.error);
  }, []);

  return (
    <div className="mx-auto max-w-2xl space-y-5">
      <div>
        <h1 className="text-2xl font-semibold">Profile</h1>
        <p className="mt-1 text-sm text-[#66736d]">Username auth for local MVP testing.</p>
      </div>
      <Panel className="p-5">
        <div className="text-sm text-[#66736d]">Username</div>
        <div className="mt-2 text-lg font-semibold">{user?.username || "Not signed in"}</div>
        <div className="mt-4 text-sm text-[#66736d]">User id</div>
        <div className="mt-2 break-all font-mono text-sm">{userId}</div>
        <Button
          className="mt-5"
          onClick={() => {
            clearUser();
            window.location.href = "/login";
          }}
        >
          Switch user
        </Button>
      </Panel>
      <div className="grid gap-3 sm:grid-cols-2">
        {[
          ["Levels", stats?.levels_count ?? 0],
          ["Ready levels", stats?.ready_levels_count ?? 0],
          ["Completed games", stats?.completed_sessions_count ?? 0],
          ["Total found", stats?.total_found_objects ?? 0],
          ["Total score", stats?.total_score ?? 0]
        ].map(([label, value]) => (
          <Panel key={label} className="p-4">
            <div className="text-sm text-[#66736d]">{label}</div>
            <div className="mt-2 text-2xl font-semibold">{value}</div>
          </Panel>
        ))}
      </div>
    </div>
  );
}
