"use client";

import { useEffect, useState } from "react";

import { Panel } from "@/components/ui";
import { api } from "@/lib/api";
import type { LeaderboardRow } from "@/lib/types";

export default function LeaderboardPage() {
  const [rows, setRows] = useState<LeaderboardRow[]>([]);

  useEffect(() => {
    api.leaderboard().then(setRows).catch(console.error);
  }, []);

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-semibold">Leaderboard</h1>
        <p className="mt-1 text-sm text-[#66736d]">Completed sessions across local users.</p>
      </div>
      <Panel className="overflow-hidden">
        <table className="w-full border-collapse text-sm">
          <thead className="bg-muted text-left">
            <tr>
              <th className="p-3">User</th>
              <th className="p-3">Found</th>
              <th className="p-3">Score</th>
              <th className="p-3">Completed</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr key={row.user_id} className="border-t border-border">
                <td className="p-3 font-medium">{row.username}</td>
                <td className="p-3">{row.total_found_objects}</td>
                <td className="p-3">{row.total_score}</td>
                <td className="p-3">{row.completed_levels_count}</td>
              </tr>
            ))}
            {rows.length === 0 && (
              <tr>
                <td className="p-6 text-center text-[#66736d]" colSpan={4}>
                  No completed games yet.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </Panel>
    </div>
  );
}
