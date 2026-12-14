"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { api, signOut, tokenStore, type KnowledgeBase, type User } from "@/lib/api";

export default function DashboardPage() {
  const router = useRouter();
  const [user, setUser] = useState<User | null>(null);
  const [bases, setBases] = useState<KnowledgeBase[]>([]);
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [creating, setCreating] = useState(false);
  const [busy, setBusy] = useState(true);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    try {
      const [me, items] = await Promise.all([api<User>("/auth/me"), api<KnowledgeBase[]>("/knowledge-bases")]);
      setUser(me); setBases(items);
    } catch (err) {
      tokenStore.clear(); router.replace("/login");
      setError(err instanceof Error ? err.message : "Unable to load workspace");
    } finally { setBusy(false); }
  }, [router]);
  useEffect(() => { if (!tokenStore.hasSession()) router.replace("/login"); else void load(); }, [load, router]);

  async function createBase(event: React.FormEvent) {
    event.preventDefault(); setError(""); setCreating(true);
    try {
      const item = await api<KnowledgeBase>("/knowledge-bases", { method: "POST", body: JSON.stringify({ name, description: description || null }) });
      router.push(`/app/knowledge-bases/${item.id}`);
    } catch (err) { setError(err instanceof Error ? err.message : "Could not create knowledge base"); setCreating(false); }
  }

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <Link href="/app" className="brand"><span className="brand-mark">K</span> knowbase</Link>
        <div className="side-label">WORKSPACE</div>
        <Link href="/app" className="side-link active"><span>▦</span> Overview</Link>
        <div className="side-label side-label-spaced">YOUR LIBRARY</div>
        <div className="side-library">{bases.slice(0, 5).map(base => <Link key={base.id} href={`/app/knowledge-bases/${base.id}`} className="side-link"><span className="folder-icon">▱</span>{base.name}</Link>)}</div>
        <div className="sidebar-bottom"><div className="user-avatar">{user?.full_name?.slice(0, 1).toUpperCase() || "U"}</div><div className="user-meta"><strong>{user?.full_name || "Your account"}</strong><span>{user?.email || " "}</span></div><button className="icon-button" title="Sign out" onClick={async () => { await signOut(); router.replace("/login"); }}>↗</button></div>
      </aside>
      <main className="main-area">
        <header className="topbar"><span className="breadcrumb">Workspace <span>/</span> Overview</span><span className="topbar-status"><i /> All systems operational</span></header>
        <div className="page-content">
          <div className="welcome-row"><div><span className="eyebrow">YOUR KNOWLEDGE WORKSPACE</span><h1>Good to have you here{user?.full_name ? `, ${user.full_name.split(" ")[0]}` : ""}.</h1><p className="muted">Bring your documents together. Find the answers that matter.</p></div><span className="date-chip">PERSONAL WORKSPACE</span></div>
          <div className="stats-grid"><div className="stat-card"><span>KNOWLEDGE BASES</span><strong>{busy ? "—" : bases.length.toString().padStart(2, "0")}</strong><small>Your organized collections</small></div><div className="stat-card"><span>AI WORKSPACE</span><strong className="stat-word">Ready</strong><small>Ask questions across your files</small></div><div className="stat-card"><span>YOUR DATA</span><strong className="stat-word">Private</strong><small>Only accessible to your account</small></div></div>
          <div className="section-heading"><div><span className="eyebrow">ORGANIZE YOUR THINKING</span><h2>Your knowledge bases</h2></div><span className="count-pill">{bases.length} collections</span></div>
          {error && <div className="error-box">{error}</div>}
          <div className="library-grid">
            <form className="create-card" onSubmit={createBase}>
              <div className="create-icon">＋</div><h3>Create a knowledge base</h3><p>Start a focused space for a project, topic, or body of research.</p>
              <input aria-label="Knowledge base name" required minLength={2} maxLength={120} value={name} onChange={e => setName(e.target.value)} placeholder="e.g. Product research" />
              <textarea aria-label="Description (optional)" rows={2} maxLength={2000} value={description} onChange={e => setDescription(e.target.value)} placeholder="What will this collection contain?" />
              <button className="button button-primary button-wide" disabled={creating || name.trim().length < 2} onClick={() => setCreating(true)}>Create collection <span>↗</span></button>
            </form>
            {busy && <div className="empty-card">Loading your knowledge bases…</div>}
            {!busy && bases.map((base, index) => <Link href={`/app/knowledge-bases/${base.id}`} className="base-card" key={base.id}><div className="base-card-top"><span className={`base-icon tone-${index % 4}`}>▤</span><span className="card-arrow">↗</span></div><h3>{base.name}</h3><p>{base.description || "A private collection of documents and conversations."}</p><div className="base-card-foot"><span>OPEN COLLECTION</span><span>{new Date(base.updated_at).toLocaleDateString()}</span></div></Link>)}
            {!busy && bases.length === 0 && <div className="empty-card"><span className="empty-symbol">▤</span><h3>Your library starts here</h3><p>Create your first knowledge base, then add documents to start asking questions.</p></div>}
          </div>
        </div>
      </main>
    </div>
  );
}
