import { useState } from "react";
import {
  Activity,
  CheckSquare2,
  FileText,
  Layers3,
  Search,
  ShieldCheck,
} from "lucide-react";
import { DemoBadge, EmptyState, PageHeading } from "../components/PageParts";
import { collections, type CollectionKind } from "../features/demo";
import styles from "./Collection.module.css";

const icons = {
  documents: FileText,
  obligations: ShieldCheck,
  assets: Layers3,
  actions: CheckSquare2,
  activity: Activity,
};

export function CollectionPage({ kind }: { kind: CollectionKind }) {
  const [query, setQuery] = useState("");
  const [category, setCategory] = useState("All");
  const collection = collections[kind];
  const Icon = icons[kind];
  const categories = [
    "All",
    ...new Set(collection.records.map((record) => record.category)),
  ];
  const records = collection.records.filter(
    (record) =>
      (category === "All" || record.category === category) &&
      `${record.name} ${record.category}`
        .toLowerCase()
        .includes(query.toLowerCase()),
  );
  return (
    <>
      <PageHeading
        eyebrow="Workspace library"
        title={collection.title}
        description={collection.description}
      >
        <DemoBadge />
      </PageHeading>
      <section className={styles.panel}>
        <div className={styles.toolbar}>
          <div className={styles.panelTitle}>
            <span className={styles.icon}>
              <Icon size={19} />
            </span>
            <div>
              <h2>{collection.title} overview</h2>
              <p>Illustrative records only</p>
            </div>
          </div>
          <label className={styles.search}>
            <Search size={16} />
            <input
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              placeholder="Filter records"
            />
          </label>
        </div>
        <div className={styles.tabs} aria-label="Filter by category">
          {categories.map((item) => (
            <button
              key={item}
              aria-pressed={category === item}
              onClick={() => setCategory(item)}
            >
              {item}
            </button>
          ))}
        </div>
        {!records.length ? (
          <EmptyState title="No matching records">
            Try another category or search term.
          </EmptyState>
        ) : kind === "assets" ? (
          <div className={styles.assetGrid}>
            {records.map((record) => (
              <article key={record.name} className={styles.assetCard}>
                <span className={styles.icon}>
                  <Layers3 size={20} />
                </span>
                <div className={styles.smallLabel}>{record.category}</div>
                <h3>{record.name}</h3>
                <p>Linked record · {record.note}</p>
              </article>
            ))}
          </div>
        ) : kind === "actions" || kind === "obligations" ? (
          <div className={styles.workList}>
            {records.map((record) => (
              <article key={record.name} className={styles.workRow}>
                <span className={styles.rowIcon}>
                  <Icon size={18} />
                </span>
                <div>
                  <h3>{record.name}</h3>
                  <p>
                    {record.category} · {record.note}
                  </p>
                </div>
                <span className={styles.badge}>{record.state}</span>
              </article>
            ))}
          </div>
        ) : kind === "activity" ? (
          <div className={styles.workList}>
            {records.map((record) => (
              <article key={record.name} className={styles.workRow}>
                <span className={styles.rowIcon}>
                  <Activity size={18} />
                </span>
                <div>
                  <h3>{record.name}</h3>
                  <p>
                    {record.category} · {record.note}
                  </p>
                </div>
                <span className={styles.badge}>Demo event</span>
              </article>
            ))}
          </div>
        ) : (
          <div className={styles.tableWrap}>
            <table>
              <thead>
                <tr>
                  <th>Name</th>
                  <th>Category</th>
                  <th>Type</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                {records.map((record) => (
                  <tr key={record.name}>
                    <td>
                      <span className={styles.record}>
                        <Icon size={17} />
                        {record.name}
                      </span>
                    </td>
                    <td>{record.category}</td>
                    <td>{record.note}</td>
                    <td>
                      <span className={styles.badge}>{record.state}</span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </>
  );
}
