"use client";

import Link from "next/link";
import { FormEvent, useCallback, useEffect, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import { api, tokenStore, type Conversation, type Document, type KnowledgeBase, type Message } from "@/lib/api";

export default function KnowledgeBasePage() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const id = params.id;
  const [base, setBase] = useState<KnowledgeBase | null>(null);
  const [documents, setDocuments] = useState<Document[]>([]);
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [conversation, setConversation] = useState<Conversation | null>(null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [question, setQuestion] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [busy, setBusy] = useState(true);
  const [sending, setSending] = useState(false);
  const [preparingId, setPreparingId] = useState<string | null>(null);
  const [indexedIds, setIndexedIds] = useState<Set<string>>(new Set());
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const load = useCallback(async () => {
    try {
      const [kb, docs, chats] = await Promise.all([
        api<KnowledgeBase>(`/knowledge-bases/${id}`),
        api<Document[]>(`/knowledge-bases/${id}/documents`),
        api<Conversation[]>(`/knowledge-bases/${id}/conversations`),
      ]);
      setBase(kb); setDocuments(docs); setConversations(chats);
    } catch (err) { setError(err instanceof Error ? err.message : "Unable to load collection"); }
    finally { setBusy(false); }
  }, [id]);
  useEffect(() => { if (!tokenStore.hasSession()) router.replace("/login"); else void load(); }, [load, router]);

  async function upload(event: FormEvent) {
    event.preventDefault(); if (!file) return;
    setError("");
    const body = new FormData(); body.append("file", file);
    try {
      await api<Document>(`/knowledge-bases/${id}/documents`, { method: "POST", body });
      setFile(null); await load();
    } catch (err) { setError(err instanceof Error ? err.message : "Upload failed"); }
  }

  async function prepareDocument(document: Document) {
    setError(""); setNotice(""); setPreparingId(document.id);
    try {
      let current = document;
      if (current.status !== "ready") {
        if (current.status !== "processing") {
          current = await api<Document>(`/documents/${document.id}/process`, { method: "POST" });
        }
        for (let attempt = 0; attempt < 90 && current.status === "processing"; attempt += 1) {
          await new Promise(resolve => setTimeout(resolve, 2000));
          current = await api<Document>(`/documents/${document.id}`);
          setDocuments(items => items.map(item => item.id === current.id ? current : item));
        }
        if (current.status !== "ready") {
          throw new Error(current.status === "failed" ? current.error_message || "Document processing failed" : "Processing is taking longer than expected. Check the document status and try again.");
        }
      }
      const result = await api<{ embedded_chunks: number; skipped_chunks: number }>(`/documents/${document.id}/embed`, { method: "POST" });
      setIndexedIds(items => new Set(items).add(document.id));
      setNotice(`Document ready for AI. Indexed ${result.embedded_chunks} chunks.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not prepare document");
    } finally {
      setPreparingId(null);
      await load();
    }
  }

  async function openConversation(item: Conversation) {
    setConversation(item);
    try { setMessages(await api<Message[]>(`/conversations/${item.id}/messages`)); }
    catch (err) { setError(err instanceof Error ? err.message : "Could not load messages"); }
  }

  async function newConversation() {
    try {
      const item = await api<Conversation>(`/knowledge-bases/${id}/conversations`, { method: "POST", body: JSON.stringify({}) });
      setConversations(current => [item, ...current]); setConversation(item); setMessages([]);
    } catch (err) { setError(err instanceof Error ? err.message : "Could not start conversation"); }
  }

  async function send(event: FormEvent) {
    event.preventDefault(); if (!question.trim() || sending) return;
    let active = conversation;
    if (!active) {
      active = await api<Conversation>(`/knowledge-bases/${id}/conversations`, { method: "POST", body: JSON.stringify({}) });
      setConversation(active); setConversations(current => [active!, ...current]);
    }
    const prompt = question.trim(); setQuestion(""); setSending(true); setError("");
    try {
      const result = await api<{ user_message: Message; assistant_message: Message; insufficient_evidence: boolean }>(`/conversations/${active.id}/messages`, { method: "POST", body: JSON.stringify({ question: prompt, limit: 5 }) });
      setMessages(current => [...current, result.user_message, result.assistant_message]);
      setConversations(current => current.map(item => item.id === active!.id ? { ...item, title: prompt.slice(0, 157) } : item));
    } catch (err) { setQuestion(prompt); setError(err instanceof Error ? err.message : "Could not send question"); }
    finally { setSending(false); }
  }

  const readyCount = documents.filter(doc => doc.status === "ready").length;
  return <div className="app-shell"><aside className="sidebar"><Link href="/app" className="brand"><span className="brand-mark">K</span> knowbase</Link><div className="side-label">WORKSPACE</div><Link href="/app" className="side-link"><span>▦</span> Overview</Link><div className="side-label side-label-spaced">THIS COLLECTION</div><span className="side-link active"><span>▤</span>{base?.name || "Knowledge base"}</span><div className="sidebar-bottom"><Link href="/app" className="side-link">← Back to workspace</Link></div></aside>
    <main className="main-area"><header className="topbar"><span className="breadcrumb"><Link href="/app">Workspace</Link> <span>/</span> {base?.name || "Collection"}</span><span className="topbar-status"><i /> Private collection</span></header>
      <div className="page-content detail-content"><div className="detail-heading"><div><span className="eyebrow">KNOWLEDGE BASE</span><h1>{base?.name || (busy ? "Loading…" : "Collection")}</h1><p className="muted">{base?.description || "Your documents and AI conversations, together."}</p></div><div className="detail-count"><strong>{readyCount}/{documents.length}</strong><span>DOCUMENTS READY</span></div></div>
        {error && <div className="error-box">{error}</div>}{notice && <div className="notice-box">{notice}</div>}
        <div className="detail-grid"><section className="panel documents-panel"><div className="panel-heading"><div><span className="eyebrow">SOURCE MATERIAL</span><h2>Documents</h2></div><span className="count-pill">{documents.length} files</span></div>
          <form className="upload-zone" onSubmit={upload}><div className="upload-symbol">↑</div><strong>Add documents to your collection</strong><p>PDF, DOCX, TXT or Markdown · Up to 20 MB</p><label className="file-picker">Choose a file<input type="file" accept=".pdf,.docx,.txt,.md" onChange={e => setFile(e.target.files?.[0] || null)} /></label>{file && <span className="selected-file">{file.name}</span>}<button className="button button-primary" disabled={!file}>Upload document</button></form>
          <div className="document-list">{documents.map(doc => <div className="document-row" key={doc.id}><span className="file-type">{doc.extension.toUpperCase()}</span><div className="document-info"><strong>{doc.original_filename}</strong><span>{(doc.size_bytes / 1024).toFixed(0)} KB · {new Date(doc.created_at).toLocaleDateString()}</span>{doc.error_message && <small className="error-text">{doc.error_message}</small>}</div><span className={`status status-${doc.status}`}>{doc.status}</span>{(doc.status !== "ready" || !indexedIds.has(doc.id)) && <button className="small-button" disabled={preparingId === doc.id} onClick={() => void prepareDocument(doc)}>{preparingId === doc.id ? "Preparing…" : doc.status === "ready" ? "Index for AI" : "Prepare for AI"}</button>}</div>)}{!busy && documents.length === 0 && <div className="empty-inline">No documents yet. Upload a file to begin.</div>}</div>
        </section>
        <section className="panel assistant-panel"><div className="panel-heading"><div><span className="eyebrow">GROUNDED AI</span><h2>Ask your knowledge</h2></div><button className="small-button" onClick={() => void newConversation()}>＋ New chat</button></div>
          <div className="chat-layout"><div className="chat-history">{conversations.map(item => <button key={item.id} onClick={() => void openConversation(item)} className={`chat-history-item ${conversation?.id === item.id ? "selected" : ""}`}>{item.title}</button>)}{conversations.length === 0 && <span className="muted tiny">Your conversations will appear here.</span>}</div>
            <div className="chat-main"><div className="messages">{messages.length === 0 ? <div className="chat-empty"><span className="chat-orbit">✳</span><h3>Ask something meaningful.</h3><p>Questions are answered using relevant passages from documents in this collection.</p><span className="evidence-note">Answers include source references where available.</span></div> : messages.map(message => <article className={`message message-${message.role}`} key={message.id}><span className="message-role">{message.role === "user" ? "YOU" : "KNOWBASE"}</span><p>{message.content}</p>{message.sources?.length ? <div className="sources"><strong>Sources</strong>{message.sources.map((source, i) => <div key={i}><span>{source.document_name || "Document"}{source.page_number ? ` · p. ${source.page_number}` : ""}</span>{source.excerpt && <small>{source.excerpt}</small>}</div>)}</div> : null}</article>)}{sending && <div className="thinking">Searching your documents and preparing an answer…</div>}</div>
              <form className="chat-compose" onSubmit={send}><textarea value={question} onChange={e => setQuestion(e.target.value)} placeholder="Ask a question about your documents…" rows={2} maxLength={4000} /><div><span>Grounded in this collection</span><button className="button button-primary" disabled={sending || question.trim().length < 2}>Send question ↗</button></div></form>
            </div>
          </div>
        </section></div>
      </div>
    </main></div>;
}
