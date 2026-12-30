import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ArrowLeft, Download, RefreshCw, Upload } from "lucide-react";
import { useAuth } from "../app/auth";
import { AuthGate, StatusBadge } from "../components/AuthGate";
import { EmptyState, PageHeading } from "../components/PageParts";
import { SuggestionReviewCard } from "../components/SuggestionReviewCard";
import { apiClient, ApiError } from "../services/api";
import type {
  DocumentDetailRead,
  ExtractedFieldRead,
  ExtractionRunRead,
  ObligationSuggestionRead,
  PageResponse,
} from "../types/api";
import ws from "./Workspace.module.css";

function fieldLabel(key: string) {
  return key
    .replaceAll("_", " ")
    .replace(/^./, (letter) => letter.toUpperCase());
}

function fieldValue(field: ExtractedFieldRead) {
  const value = field.user_value ?? field.normalized_value;
  if (!value) return field.raw_value ?? "—";
  if (value.amount != null)
    return `${value.currency ?? ""} ${value.amount}`.trim();
  if (value.date != null) return String(value.date);
  if (value.value != null) return String(value.value);
  return JSON.stringify(value);
}

export function DocumentDetailPage() {
  const { documentId } = useParams<{ documentId: string }>();
  const { status } = useAuth();
  const [doc, setDoc] = useState<DocumentDetailRead | null>(null);
  const [run, setRun] = useState<ExtractionRunRead | null>(null);
  const [suggestions, setSuggestions] = useState<ObligationSuggestionRead[]>(
    [],
  );
  const [title, setTitle] = useState("");
  const [docType, setDocType] = useState("");
  const [notes, setNotes] = useState("");
  const [versionFile, setVersionFile] = useState<File | null>(null);
  const [corrections, setCorrections] = useState<Record<string, string>>({});
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (status !== "authenticated" || !documentId) return;
    setLoading(true);
    setError(null);
    try {
      const detail = await apiClient.get<DocumentDetailRead>(
        `/api/v1/documents/${documentId}`,
      );
      setDoc(detail);
      setTitle(detail.title);
      setDocType(detail.document_type ?? "");
      setNotes(detail.notes ?? "");
      const [latestRun, suggestionPage] = await Promise.all([
        apiClient.get<ExtractionRunRead | null>(
          `/api/v1/documents/${documentId}/extractions/latest`,
        ),
        apiClient.get<PageResponse<ObligationSuggestionRead>>(
          `/api/v1/obligation-suggestions?document_id=${documentId}&limit=100`,
        ),
      ]);
      setRun(latestRun);
      setSuggestions(suggestionPage.items);
    } catch (err) {
      setError(
        err instanceof ApiError ? err.message : "Failed to load document.",
      );
    } finally {
      setLoading(false);
    }
  }, [documentId, status]);

  useEffect(() => {
    void load();
  }, [load]);

  useEffect(() => {
    if (doc?.status !== "uploaded" && doc?.status !== "processing") return;
    const timer = window.setInterval(() => void load(), 5000);
    return () => window.clearInterval(timer);
  }, [doc?.status, load]);

  async function reviewSuggestion(id: string, decision: "accept" | "reject") {
    setError(null);
    setNotice(null);
    try {
      await apiClient.post(
        `/api/v1/obligation-suggestions/${id}/${decision}`,
        {},
      );
      setNotice(
        decision === "accept"
          ? "Responsibility approved."
          : "Suggestion rejected.",
      );
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Review failed.");
    }
  }

  async function saveMetadata(e: React.FormEvent) {
    e.preventDefault();
    if (!documentId) return;
    setError(null);
    setNotice(null);
    try {
      const updated = await apiClient.patch<DocumentDetailRead>(
        `/api/v1/documents/${documentId}`,
        {
          title,
          document_type: docType.trim() || null,
          notes: notes.trim() || null,
        },
      );
      setDoc(updated);
      setNotice("Metadata saved.");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to save.");
    }
  }

  async function uploadVersion(e: React.FormEvent) {
    e.preventDefault();
    if (!documentId || !versionFile) return;
    setError(null);
    setNotice(null);
    const form = new FormData();
    form.set("file", versionFile);
    try {
      await apiClient.postForm(
        `/api/v1/documents/${documentId}/versions`,
        form,
      );
      setVersionFile(null);
      setNotice("New version uploaded.");
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Upload failed.");
    }
  }

  async function runExtraction() {
    if (!documentId) return;
    setError(null);
    setNotice(null);
    try {
      const result = await apiClient.post<ExtractionRunRead>(
        `/api/v1/documents/${documentId}/extractions/run`,
      );
      setRun(result);
      setNotice(`Extraction finished with status: ${result.status}.`);
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Extraction failed.");
    }
  }

  async function reviewField(
    field: ExtractedFieldRead,
    decision: "accepted" | "corrected" | "rejected",
  ) {
    setError(null);
    setNotice(null);
    let userValue: unknown = undefined;
    if (decision === "corrected") {
      const raw = (corrections[field.id] ?? "").trim();
      if (!raw) {
        setError("Enter a corrected value before saving.");
        return;
      }
      userValue = { value: raw };
    }
    try {
      await apiClient.patch(`/api/v1/extracted-fields/${field.id}`, {
        review_status: decision,
        user_value: userValue,
      });
      setNotice(`Field marked as ${decision}.`);
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Review failed.");
    }
  }

  return (
    <>
      <Link className={ws.backLink} to="/documents">
        <ArrowLeft size={15} /> Back to documents
      </Link>
      <PageHeading
        eyebrow="Document detail"
        title={doc?.title ?? "Document"}
        description="Edit metadata, manage preserved file versions, and review extracted fields."
      >
        {doc && <StatusBadge value={doc.status} />}
      </PageHeading>
      <AuthGate>
        {error && <div className={ws.error}>{error}</div>}
        {notice && <div className={ws.notice}>{notice}</div>}
        {loading && !doc ? (
          <section className={ws.panel}>Loading…</section>
        ) : !doc ? (
          <section className={ws.panel}>
            <EmptyState title="Document not found">
              It may have been removed or belongs to another account.
            </EmptyState>
          </section>
        ) : (
          <>
            <section className={ws.panel}>
              <div className={ws.toolbar}>
                <h2 className={ws.sectionTitle}>Document information</h2>
                <StatusBadge value={doc.status} />
              </div>
              {doc.current_version ? (
                <p className={ws.itemMeta}>
                  {doc.current_version.original_filename} ·{" "}
                  {doc.current_version.mime_type} ·{" "}
                  {doc.current_version.size_bytes.toLocaleString()} bytes ·
                  Uploaded{" "}
                  {new Date(doc.current_version.uploaded_at).toLocaleString()}
                </p>
              ) : (
                <p className={ws.itemMeta}>No file version is available.</p>
              )}
              <p className={ws.itemMeta}>
                Category: {doc.document_type ?? "Not yet identified"}
              </p>
            </section>
            <section className={ws.panel}>
              <h2 className={ws.sectionTitle}>Metadata</h2>
              <form onSubmit={(e) => void saveMetadata(e)}>
                <div className={ws.formGrid}>
                  <label className={ws.field}>
                    Title
                    <input
                      required
                      value={title}
                      onChange={(e) => setTitle(e.target.value)}
                    />
                  </label>
                  <label className={ws.field}>
                    Type
                    <input
                      value={docType}
                      onChange={(e) => setDocType(e.target.value)}
                    />
                  </label>
                </div>
                <label className={ws.field} style={{ marginTop: 12 }}>
                  Notes
                  <textarea
                    value={notes}
                    onChange={(e) => setNotes(e.target.value)}
                  />
                </label>
                <div className={ws.row} style={{ marginTop: 12 }}>
                  <button
                    className={`${ws.btn} ${ws.btnPrimary}`}
                    type="submit"
                  >
                    Save metadata
                  </button>
                  <button
                    className={ws.btn}
                    type="button"
                    onClick={() => void runExtraction()}
                  >
                    <RefreshCw size={15} /> Run extraction now
                  </button>
                </div>
              </form>
            </section>

            <section className={ws.panel}>
              <div className={ws.toolbar}>
                <h2 className={ws.sectionTitle}>Version history</h2>
                <form
                  className={ws.row}
                  onSubmit={(e) => void uploadVersion(e)}
                >
                  <input
                    type="file"
                    accept=".pdf,.png,.jpg,.jpeg,.txt"
                    onChange={(e) =>
                      setVersionFile(e.target.files?.[0] ?? null)
                    }
                  />
                  <button
                    className={ws.btn}
                    type="submit"
                    disabled={!versionFile}
                  >
                    <Upload size={14} /> Upload new version
                  </button>
                </form>
              </div>
              <div className={ws.list}>
                {doc.versions.map((v) => (
                  <div key={v.id} className={ws.item}>
                    <div className={ws.itemMain}>
                      <div className={ws.itemTitle}>
                        v{v.version_number} · {v.original_filename}
                      </div>
                      <div className={ws.itemMeta}>
                        {v.mime_type} · {v.size_bytes} bytes ·{" "}
                        {new Date(v.uploaded_at).toLocaleString()}
                      </div>
                    </div>
                    {v.is_current && <StatusBadge value="current" />}
                    <a
                      className={ws.btn}
                      href={`/api/v1/documents/${doc.id}/files/${v.id}`}
                    >
                      <Download size={14} /> Download
                    </a>
                  </div>
                ))}
              </div>
            </section>

            <section className={ws.panel}>
              <div className={ws.toolbar}>
                <h2 className={ws.sectionTitle}>Extraction review</h2>
                {run && <StatusBadge value={run.status} />}
              </div>
              {!run ? (
                <EmptyState title="No extraction run yet">
                  {doc.status === "uploaded" || doc.status === "processing"
                    ? "Waiting for the background worker. You can also run extraction now."
                    : "No extraction has been recorded. Run extraction to read selectable PDF or text content."}
                </EmptyState>
              ) : (
                <>
                  <p className={ws.itemMeta} style={{ marginBottom: 12 }}>
                    Extractor:{" "}
                    <span className={ws.mono}>{run.extractor_version}</span> ·
                    Source file:{" "}
                    <span className={ws.mono}>
                      {run.source_document_file_id ?? "unknown"}
                    </span>
                  </p>
                  {run.error_summary && (
                    <div className={ws.error}>
                      <strong>{run.error_code}:</strong> {run.error_summary}
                    </div>
                  )}
                  {run.fields.length === 0 ? (
                    <p className={ws.itemMeta}>
                      No candidate fields were detected in this run.
                    </p>
                  ) : (
                    <div className={ws.list}>
                      {run.fields.map((field) => (
                        <div key={field.id} className={ws.item}>
                          <div className={ws.itemMain}>
                            <div className={ws.itemTitle}>
                              {fieldLabel(field.field_key)}
                            </div>
                            <div className={ws.itemMeta}>
                              Extracted: {fieldValue(field)}
                            </div>
                            {field.user_value && (
                              <div className={ws.itemMeta}>
                                Corrected:{" "}
                                <span className={ws.mono}>
                                  {JSON.stringify(field.user_value)}
                                </span>
                              </div>
                            )}
                          </div>
                          <StatusBadge value={field.review_status} />
                          <div className={ws.row}>
                            <input
                              placeholder="Corrected value"
                              value={corrections[field.id] ?? ""}
                              onChange={(e) =>
                                setCorrections((prev) => ({
                                  ...prev,
                                  [field.id]: e.target.value,
                                }))
                              }
                              style={{
                                padding: "6px 10px",
                                borderRadius: 8,
                                border: "1px solid var(--line)",
                              }}
                            />
                            <button
                              className={ws.btn}
                              onClick={() =>
                                void reviewField(field, "accepted")
                              }
                            >
                              Accept
                            </button>
                            <button
                              className={ws.btn}
                              onClick={() =>
                                void reviewField(field, "corrected")
                              }
                            >
                              Correct
                            </button>
                            <button
                              className={`${ws.btn} ${ws.btnDanger}`}
                              onClick={() =>
                                void reviewField(field, "rejected")
                              }
                            >
                              Reject
                            </button>
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </>
              )}
            </section>
            <section className={ws.panel}>
              <h2 className={ws.sectionTitle}>Suggested responsibilities</h2>
              {suggestions.length === 0 ? (
                <p className={ws.itemMeta}>
                  No suggestions yet. Paid bills and bills without a clear due
                  date, amount and payment status do not create payment
                  suggestions.
                </p>
              ) : (
                <div className={ws.list}>
                  {suggestions.map((suggestion) => (
                    <SuggestionReviewCard
                      key={suggestion.id}
                      suggestion={suggestion}
                      onReview={(id, decision) =>
                        void reviewSuggestion(id, decision)
                      }
                    />
                  ))}
                </div>
              )}
            </section>
          </>
        )}
      </AuthGate>
    </>
  );
}
