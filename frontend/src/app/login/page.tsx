"use client";

import { FormEvent, useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { api, tokenStore, type User } from "@/lib/api";

type Tokens = { access_token: string; refresh_token: string; token_type: string };

export default function LoginPage() {
  const router = useRouter();
  const [mode, setMode] = useState<"login" | "register">("login");
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setBusy(true);
    try {
      const path = mode === "login" ? "/auth/login" : "/auth/register";
      const body = mode === "login" ? { email, password } : { email, password, full_name: name };
      const tokens = await api<Tokens>(path, { method: "POST", body: JSON.stringify(body) }, false);
      tokenStore.set(tokens);
      await api<User>("/auth/me");
      router.replace("/app");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to authenticate");
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="auth-layout">
      <section className="auth-story">
        <Link href="/" className="brand"><span className="brand-mark">K</span> knowbase</Link>
        <div className="story-copy">
          <span className="eyebrow">A clearer way to work with information</span>
          <h1>Your documents.<br /><em>One conversation.</em></h1>
          <p>Bring your knowledge together, ask better questions, and get answers grounded in the material you trust.</p>
        </div>
        <div className="story-foot"><span className="story-dot" /> Private by design. Built around your knowledge.</div>
      </section>
      <section className="auth-panel">
        <div className="auth-card">
          <div className="mobile-brand"><span className="brand-mark">K</span> knowbase</div>
          <span className="eyebrow">{mode === "login" ? "WELCOME BACK" : "GET STARTED"}</span>
          <h2>{mode === "login" ? "Sign in to Knowbase" : "Create your account"}</h2>
          <p className="muted">{mode === "login" ? "Pick up where your thinking left off." : "Set up your private knowledge workspace."}</p>
          <form onSubmit={submit} className="form-stack">
            {mode === "register" && <label>Full name<input required minLength={2} maxLength={120} value={name} onChange={e => setName(e.target.value)} placeholder="Your name" /></label>}
            <label>Email address<input required type="email" value={email} onChange={e => setEmail(e.target.value)} placeholder="you@example.com" autoComplete="email" /></label>
            <label>Password<input required type="password" minLength={mode === "register" ? 12 : 1} maxLength={128} value={password} onChange={e => setPassword(e.target.value)} placeholder={mode === "register" ? "At least 12 characters" : "Your password"} autoComplete={mode === "login" ? "current-password" : "new-password"} /></label>
            {error && <div className="error-box" role="alert">{error}</div>}
            <button className="button button-primary button-wide" disabled={busy}>{busy ? "Please wait…" : mode === "login" ? "Sign in" : "Create account"} <span>↗</span></button>
          </form>
          <p className="auth-switch">{mode === "login" ? "New to Knowbase?" : "Already have an account?"} <button onClick={() => { setMode(mode === "login" ? "register" : "login"); setError(""); }} className="text-button">{mode === "login" ? "Create an account" : "Sign in"}</button></p>
          <p className="auth-legal">By continuing, you agree to use Knowbase responsibly and keep your account credentials secure.</p>
        </div>
      </section>
    </main>
  );
}
