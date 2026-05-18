"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";

import { Button, Panel } from "@/components/ui";
import { api, getUsername, saveUser } from "@/lib/api";

export default function LoginPage() {
  const router = useRouter();
  const [mode, setMode] = useState<"login" | "register">("login");
  const [username, setUsername] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    setUsername(getUsername());
  }, []);

  async function submit() {
    setError("");
    setBusy(true);
    try {
      const user = mode === "login" ? await api.loginUsername(username) : await api.registerUsername(username);
      saveUser(user);
      router.push("/dashboard");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not continue");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="mx-auto max-w-md">
      <Panel className="p-6">
        <h1 className="text-2xl font-semibold">{mode === "login" ? "Sign in" : "Create player"}</h1>
        <p className="mt-2 text-sm text-[#66736d]">
          No password for now. Sign in with an existing username or create a new one.
        </p>
        <div className="mt-5 grid grid-cols-2 rounded-md border border-border bg-muted p-1">
          <button
            type="button"
            className={`h-9 rounded text-sm font-medium ${mode === "login" ? "bg-white text-[#1d2522] shadow-sm" : "text-[#66736d]"}`}
            onClick={() => {
              setMode("login");
              setError("");
            }}
          >
            Sign in
          </button>
          <button
            type="button"
            className={`h-9 rounded text-sm font-medium ${mode === "register" ? "bg-white text-[#1d2522] shadow-sm" : "text-[#66736d]"}`}
            onClick={() => {
              setMode("register");
              setError("");
            }}
          >
            Register
          </button>
        </div>
        <label className="mt-5 block text-sm font-medium">Username</label>
        <input
          value={username}
          onChange={(event) => setUsername(event.target.value)}
          placeholder="alex"
          className="mt-2 h-11 w-full rounded-md border border-border bg-white px-3 outline-none focus:border-primary"
          onKeyDown={(event) => {
            if (event.key === "Enter") submit().catch(console.error);
          }}
        />
        {error && <div className="mt-3 rounded-md bg-red-50 p-3 text-sm text-red-700">{error}</div>}
        <Button className="mt-5 w-full" disabled={busy || username.trim().length < 3} onClick={submit}>
          {busy ? "Checking..." : mode === "login" ? "Sign in" : "Create player"}
        </Button>
      </Panel>
    </div>
  );
}
