import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Plus } from "lucide-react";
import { useAuth } from "../app/auth";
import { AuthGate, StatusBadge } from "../components/AuthGate";
import { EmptyState, PageHeading } from "../components/PageParts";
import { apiClient, ApiError } from "../services/api";
import type { AssetDetailRead, AssetRead, PageResponse } from "../types/api";
import ws from "./Workspace.module.css";

export function AssetsPage() {
  const { status } = useAuth();
  const [items, setItems] = useState<AssetRead[]>([]);
  const [total, setTotal] = useState(0);
  const [offset, setOffset] = useState(0);
  const [query, setQuery] = useState("");
  const [typeFilter, setTypeFilter] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [name, setName] = useState("");
  const [assetType, setAssetType] = useState("vehicle");
  const [description, setDescription] = useState("");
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
    if (typeFilter.trim()) params.set("asset_type", typeFilter.trim());
    try {
      const page = await apiClient.get<PageResponse<AssetRead>>(
        `/api/v1/assets?${params.toString()}`,
      );
      setItems(page.items);
      setTotal(page.total);
    } catch (err) {
      setError(
        err instanceof ApiError ? err.message : "Failed to load assets.",
      );
    } finally {
      setLoading(false);
    }
  }, [offset, query, status, typeFilter]);

  useEffect(() => {
    void load();
  }, [load]);

  async function handleCreate(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      await apiClient.post<AssetDetailRead>("/api/v1/assets", {
        name,
        asset_type: assetType,
        description: description.trim() || null,
      });
      setName("");
      setDescription("");
      setOffset(0);
      await load();
    } catch (err) {
      setError(
        err instanceof ApiError ? err.message : "Failed to create asset.",
      );
    }
  }

  return (
    <>
      <PageHeading
        eyebrow="Connected items"
        title="Assets"
        description="Track vehicles, homes, devices, policies, and link supporting documents."
      />
      <AuthGate>
        {error && <div className={ws.error}>{error}</div>}
        <section className={ws.panel}>
          <h2 className={ws.sectionTitle}>Add asset</h2>
          <form onSubmit={(e) => void handleCreate(e)}>
            <div className={ws.formGrid}>
              <label className={ws.field}>
                Name
                <input
                  required
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="Honda City"
                />
              </label>
              <label className={ws.field}>
                Type
                <input
                  required
                  value={assetType}
                  onChange={(e) => setAssetType(e.target.value)}
                  placeholder="vehicle, home, appliance"
                />
              </label>
              <label className={ws.field}>
                Description
                <input
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                  placeholder="Optional details"
                />
              </label>
            </div>
            <div className={ws.row} style={{ marginTop: 12 }}>
              <button type="submit" className={`${ws.btn} ${ws.btnPrimary}`}>
                <Plus size={15} /> Create asset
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
                  placeholder="Filter by name"
                />
              </label>
              <label className={ws.field}>
                Asset type
                <input
                  value={typeFilter}
                  onChange={(e) => {
                    setOffset(0);
                    setTypeFilter(e.target.value);
                  }}
                  placeholder="e.g. vehicle"
                />
              </label>
            </div>
          </div>

          {loading ? (
            <p className={ws.itemMeta}>Loading assets…</p>
          ) : items.length === 0 ? (
            <EmptyState title="No assets yet">
              Create your first asset above to start linking documents and
              obligations.
            </EmptyState>
          ) : (
            <div className={ws.grid2}>
              {items.map((asset) => (
                <article key={asset.id} className={ws.item}>
                  <div className={ws.itemMain}>
                    <Link className={ws.link} to={`/assets/${asset.id}`}>
                      {asset.name}
                    </Link>
                    <div className={ws.itemMeta}>
                      {asset.asset_type}
                      {asset.description ? ` · ${asset.description}` : ""}
                    </div>
                  </div>
                  <StatusBadge value={asset.status} />
                </article>
              ))}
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
