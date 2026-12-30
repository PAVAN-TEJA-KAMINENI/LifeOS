import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Upload } from "lucide-react";
import { useAuth } from "../app/auth";
import { AuthGate, StatusBadge } from "../components/AuthGate";
import { EmptyState, PageHeading } from "../components/PageParts";
import { apiClient, ApiError } from "../services/api";
import type {
  DocumentDetailRead,
  DocumentListItemRead,
  PageResponse,
} from "../types/api";
import ws from "./Workspace.module.css";

export function DocumentsPage() {
  const { status } = useAuth();
  const [items, setItems] = useState<DocumentListItemRead[]>([]);
  const [total, setTotal] = useState(0);
  const [offset, setOffset] = useState(0);
  const [query, setQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [title, setTitle] = useState("");
  const [docType, setDocType] = useState("");
  const [notes, setNotes] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [uploading, setUploading] = useState(false);
  const [refresh, setRefresh] = useState(0);
  const limit = 20;

  const load = useCallback(async () => {
    if (status !== "authenticated") return;
    setLoading(true);
    setError(null);
    const params = new URLSearchParams({
      offset: String(offset),
      limit: String(limit),
    });
    if (query.trim()) params.set("q", query.trim());
    if (statusFilter) params.set("status", statusFilter);
    try {
      const page = await apiClient.get<PageResponse<DocumentListItemRead>>(
        `/api/v1/documents?${params.toString()}`,
      );
      setItems(page.items);
      setTotal(page.total);
    } catch (err) {
      setError(
        err instanceof ApiError ? err.message : "Failed to load documents.",
      );
    } finally {
      setLoading(false);
    }
  }, [offset, query, status, statusFilter]);

  useEffect(() => {
    void load();
  }, [load, refresh]);

  useEffect(() => {
    if (
      !items.some(
        (item) => item.status === "uploaded" || item.status === "processing",
      )
    )
      return;
    const timer = window.setInterval(() => void load(), 5000);
    return () => window.clearInterval(timer);
  }, [items, load]);

  async function handleUpload(event: React.FormEvent) {
    event.preventDefault();
    if (!file) {
      setError("Select a file to upload.");
      return;
    }
    setUploading(true);
    setError(null);
    const form = new FormData();
    form.set("title", title);
    if (docType.trim()) form.set("document_type", docType.trim());
    if (notes.trim()) form.set("notes", notes.trim());
    form.set("file", file);
    const uploadForm = event.currentTarget as HTMLFormElement;
    try {
      const uploaded = await apiClient.postForm<DocumentDetailRead>(
        "/api/v1/documents",
        form,
      );
      setItems((previous) => [
        { ...uploaded, version_count: uploaded.versions.length },
        ...previous.filter((item) => item.id !== uploaded.id),
      ]);
      setQuery("");
      setStatusFilter("");
      uploadForm.reset();
      setTitle("");
      setDocType("");
      setNotes("");
      setFile(null);
      setOffset(0);
      setRefresh((value) => value + 1);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Upload failed.");
    } finally {
      setUploading(false);
    }
  }

  return (
    <>
      <PageHeading
        eyebrow="Records"
        title="Documents"
        description="Upload private documents, track versions, and review extracted fields."
      />
      <AuthGate>
        {error && <div className={ws.error}>{error}</div>}
        <section className={ws.panel}>
          <h2 className={ws.sectionTitle}>Upload document</h2>
          <form onSubmit={(e) => void handleUpload(e)}>
            <div className={ws.formGrid}>
              <label className={ws.field}>
                Title
                <input
                  required
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  placeholder="Electricity Bill"
                />
              </label>
              <label className={ws.field}>
                Type
                <input
                  value={docType}
                  onChange={(e) => setDocType(e.target.value)}
                  placeholder="bill, insurance, warranty"
                />
              </label>
              <label className={ws.field}>
                File (PDF, PNG, JPG, TXT)
                <input
                  type="file"
                  required
                  accept=".pdf,.png,.jpg,.jpeg,.txt"
                  onChange={(e) => setFile(e.target.files?.[0] ?? null)}
                />
              </label>
            </div>
            <div className={ws.row} style={{ marginTop: 12 }}>
              <label className={ws.field} style={{ flex: 1 }}>
                Notes
                <input
                  value={notes}
                  onChange={(e) => setNotes(e.target.value)}
                  placeholder="Optional notes"
                />
              </label>
              <button
                type="submit"
                className={`${ws.btn} ${ws.btnPrimary}`}
                disabled={uploading}
                style={{ alignSelf: "flex-end" }}
              >
                <Upload size={15} /> {uploading ? "Uploading…" : "Upload"}
              </button>
            </div>
          </form>
        </section>

        <section className={ws.panel}>
          <div className={ws.toolbar}>
            <div className={ws.row}>
              <label className={ws.field}>
                Search
                <input
                  value={query}
                  onChange={(e) => {
                    setOffset(0);
                    setQuery(e.target.value);
                  }}
                  placeholder="Filter by title or notes"
                />
              </label>
              <label className={ws.field}>
                Status
                <select
                  value={statusFilter}
                  onChange={(e) => {
                    setOffset(0);
                    setStatusFilter(e.target.value);
                  }}
                >
                  <option value="">All statuses</option>
                  <option value="uploaded">Uploaded</option>
                  <option value="processing">Processing</option>
                  <option value="needs_review">Needs review</option>
                  <option value="ready">Ready</option>
                  <option value="failed">Failed</option>
                  <option value="archived">Archived</option>
                </select>
              </label>
            </div>
          </div>

          {loading ? (
            <p className={ws.itemMeta}>Loading documents…</p>
          ) : items.length === 0 ? (
            <EmptyState title="No documents yet">
              Upload a document above to start tracking versions and extraction
              results.
            </EmptyState>
          ) : (
            <div className={ws.tableWrap}>
              <table className={ws.table}>
                <thead>
                  <tr>
                    <th>Title</th>
                    <th>Type</th>
                    <th>Versions</th>
                    <th>Status</th>
                    <th>Uploaded</th>
                  </tr>
                </thead>
                <tbody>
                  {items.map((doc) => (
                    <tr key={doc.id}>
                      <td>
                        <Link className={ws.link} to={`/documents/${doc.id}`}>
                          {doc.title}
                        </Link>
                        {doc.current_version && (
                          <div className={ws.itemMeta}>
                            {doc.current_version.original_filename}
                          </div>
                        )}
                      </td>
                      <td>{doc.document_type ?? "—"}</td>
                      <td>{doc.version_count}</td>
                      <td>
                        <StatusBadge value={doc.status} />
                      </td>
                      <td>
                        {new Date(
                          doc.current_version?.uploaded_at ?? doc.created_at,
                        ).toLocaleDateString()}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {total > limit && (
            <div className={ws.pagination}>
              <span>
                Showing {offset + 1}–{Math.min(offset + limit, total)} of{" "}
                {total}
              </span>
              <div className={ws.row}>
                <button
                  className={ws.btn}
                  disabled={offset === 0}
                  onClick={() => setOffset(Math.max(0, offset - limit))}
                >
                  Previous
                </button>
                <button
                  className={ws.btn}
                  disabled={offset + limit >= total}
                  onClick={() => setOffset(offset + limit)}
                >
                  Next
                </button>
              </div>
            </div>
          )}
        </section>
      </AuthGate>
    </>
  );
}
