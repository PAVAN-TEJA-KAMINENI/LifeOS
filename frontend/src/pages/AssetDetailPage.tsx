import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ArrowLeft, Link2, Unlink } from "lucide-react";
import { useAuth } from "../app/auth";
import { AuthGate, StatusBadge } from "../components/AuthGate";
import { EmptyState, PageHeading } from "../components/PageParts";
import { apiClient, ApiError } from "../services/api";
import type {
  AssetDetailRead,
  DocumentListItemRead,
  PageResponse,
} from "../types/api";
import ws from "./Workspace.module.css";

export function AssetDetailPage() {
  const { assetId } = useParams<{ assetId: string }>();
  const { status } = useAuth();
  const [asset, setAsset] = useState<AssetDetailRead | null>(null);
  const [allDocs, setAllDocs] = useState<DocumentListItemRead[]>([]);
  const [name, setName] = useState("");
  const [assetType, setAssetType] = useState("");
  const [description, setDescription] = useState("");
  const [assetStatus, setAssetStatus] = useState("active");
  const [docId, setDocId] = useState("");
  const [relType, setRelType] = useState("supporting");
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (status !== "authenticated" || !assetId) return;
    setError(null);
    try {
      const [detail, docsPage] = await Promise.all([
        apiClient.get<AssetDetailRead>(`/api/v1/assets/${assetId}`),
        apiClient.get<PageResponse<DocumentListItemRead>>(
          "/api/v1/documents?limit=100",
        ),
      ]);
      setAsset(detail);
      setName(detail.name);
      setAssetType(detail.asset_type);
      setDescription(detail.description ?? "");
      setAssetStatus(detail.status);
      setAllDocs(docsPage.items);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load asset.");
    }
  }, [assetId, status]);

  useEffect(() => {
    void load();
  }, [load]);

  async function save(e: React.FormEvent) {
    e.preventDefault();
    if (!assetId) return;
    setError(null);
    setNotice(null);
    try {
      const updated = await apiClient.patch<AssetDetailRead>(
        `/api/v1/assets/${assetId}`,
        {
          name,
          asset_type: assetType,
          description: description.trim() || null,
          status: assetStatus,
        },
      );
      setAsset(updated);
      setNotice("Asset updated.");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Update failed.");
    }
  }

  async function linkDocument(e: React.FormEvent) {
    e.preventDefault();
    if (!assetId || !docId) return;
    setError(null);
    setNotice(null);
    try {
      const updated = await apiClient.post<AssetDetailRead>(
        `/api/v1/assets/${assetId}/documents/${docId}`,
        { relationship_type: relType.trim() || "supporting" },
      );
      setAsset(updated);
      setDocId("");
      setNotice("Document linked.");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Link failed.");
    }
  }

  async function unlinkDocument(documentId: string) {
    if (!assetId) return;
    setError(null);
    setNotice(null);
    try {
      const updated = await apiClient.del<AssetDetailRead>(
        `/api/v1/assets/${assetId}/documents/${documentId}`,
      );
      setAsset(updated);
      setNotice("Document unlinked.");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Unlink failed.");
    }
  }

  return (
    <>
      <Link className={ws.backLink} to="/assets">
        <ArrowLeft size={15} /> Back to assets
      </Link>
      <PageHeading
        eyebrow="Asset detail"
        title={asset?.name ?? "Asset"}
        description="Edit asset details and maintain linked documents."
      >
        {asset && <StatusBadge value={asset.status} />}
      </PageHeading>
      <AuthGate>
        {error && <div className={ws.error}>{error}</div>}
        {notice && <div className={ws.notice}>{notice}</div>}
        {asset && (
          <>
            <section className={ws.panel}>
              <h2 className={ws.sectionTitle}>Details</h2>
              <form onSubmit={(e) => void save(e)}>
                <div className={ws.formGrid}>
                  <label className={ws.field}>
                    Name
                    <input
                      required
                      value={name}
                      onChange={(e) => setName(e.target.value)}
                    />
                  </label>
                  <label className={ws.field}>
                    Type
                    <input
                      required
                      value={assetType}
                      onChange={(e) => setAssetType(e.target.value)}
                    />
                  </label>
                  <label className={ws.field}>
                    Status
                    <select
                      value={assetStatus}
                      onChange={(e) => setAssetStatus(e.target.value)}
                    >
                      <option value="active">Active</option>
                      <option value="archived">Archived</option>
                    </select>
                  </label>
                </div>
                <label className={ws.field} style={{ marginTop: 12 }}>
                  Description
                  <textarea
                    value={description}
                    onChange={(e) => setDescription(e.target.value)}
                  />
                </label>
                <div className={ws.row} style={{ marginTop: 12 }}>
                  <button
                    className={`${ws.btn} ${ws.btnPrimary}`}
                    type="submit"
                  >
                    Save changes
                  </button>
                </div>
              </form>
            </section>

            <section className={ws.panel}>
              <h2 className={ws.sectionTitle}>Linked documents</h2>
              <form
                className={ws.row}
                onSubmit={(e) => void linkDocument(e)}
                style={{ marginBottom: 16 }}
              >
                <label className={ws.field} style={{ minWidth: 220 }}>
                  Document
                  <select
                    required
                    value={docId}
                    onChange={(e) => setDocId(e.target.value)}
                  >
                    <option value="">Choose a document…</option>
                    {allDocs.map((d) => (
                      <option key={d.id} value={d.id}>
                        {d.title}
                      </option>
                    ))}
                  </select>
                </label>
                <label className={ws.field}>
                  Relationship
                  <input
                    value={relType}
                    onChange={(e) => setRelType(e.target.value)}
                    placeholder="insurance, warranty, manual"
                  />
                </label>
                <button
                  type="submit"
                  className={ws.btn}
                  style={{ alignSelf: "flex-end" }}
                >
                  <Link2 size={14} /> Link
                </button>
              </form>

              {asset.documents.length === 0 ? (
                <EmptyState title="No linked documents">
                  Link a document above to connect records to this asset.
                </EmptyState>
              ) : (
                <div className={ws.list}>
                  {asset.documents.map((d) => (
                    <div key={d.document_id} className={ws.item}>
                      <div className={ws.itemMain}>
                        <Link
                          className={ws.link}
                          to={`/documents/${d.document_id}`}
                        >
                          {d.title}
                        </Link>
                        <div className={ws.itemMeta}>
                          {d.relationship_type} · {d.document_type ?? "record"}
                        </div>
                      </div>
                      <StatusBadge value={d.status} />
                      <button
                        className={ws.btn}
                        onClick={() => void unlinkDocument(d.document_id)}
                      >
                        <Unlink size={14} /> Unlink
                      </button>
                    </div>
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
