import React, { useEffect, useMemo, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { downloadRagPdf, fetchRecent, fetchStats, viewRagPdf } from "../api";
import { DashboardStats, RecentFile } from "../types";

type SortKey = "county" | "date" | "fileName" | "modifiedAt";
type SortDir = "asc" | "desc";

const REFRESH_MS = 5000;

function fmtTime(iso: string | null | undefined): string {
  if (!iso) return "—";
  return new Date(iso).toLocaleString();
}

export const DashboardPage: React.FC = () => {
  const [stats, setStats] = useState<DashboardStats | null>(null);
  const [recent, setRecent] = useState<RecentFile[]>([]);
  const [error, setError] = useState<string | null>(null);

  // File list controls: search, sort, pagination
  const [fileSearch, setFileSearch] = useState("");
  const [sortKey, setSortKey] = useState<SortKey>("modifiedAt");
  const [sortDir, setSortDir] = useState<SortDir>("desc");
  const [pageSize, setPageSize] = useState(10);
  const [page, setPage] = useState(1);
  const [viewingPath, setViewingPath] = useState<string | null>(null);

  useEffect(() => {
    let mounted = true;
    const load = async () => {
      try {
        const [s, r] = await Promise.all([fetchStats(), fetchRecent(10000)]);
        if (mounted) {
          setStats(s);
          setRecent(r);
          setError(null);
        }
      } catch (err) {
        if (mounted) setError((err as Error).message);
      }
    };
    load();
    const id = setInterval(load, REFRESH_MS);
    return () => {
      mounted = false;
      clearInterval(id);
    };
  }, []);

  const perCountyData = useMemo(
    () =>
      (stats?.counties ?? [])
        .map((c) => ({ county: c.county, total: c.total }))
        .sort((a, b) => b.total - a.total),
    [stats]
  );

  const filteredFiles = useMemo(() => {
    const q = fileSearch.trim().toLowerCase();
    const base = q
      ? recent.filter(
          (r) =>
            r.fileName.toLowerCase().includes(q) ||
            r.county.toLowerCase().includes(q) ||
            r.date.toLowerCase().includes(q)
        )
      : recent.slice();

    base.sort((a, b) => {
      const av = (a[sortKey] ?? "") as string;
      const bv = (b[sortKey] ?? "") as string;
      if (av === bv) return 0;
      const cmp = av < bv ? -1 : 1;
      return sortDir === "asc" ? cmp : -cmp;
    });
    return base;
  }, [recent, fileSearch, sortKey, sortDir]);

  const pageCount = Math.max(1, Math.ceil(filteredFiles.length / pageSize));
  const currentPage = Math.min(page, pageCount);
  const pageStart = (currentPage - 1) * pageSize;
  const pageFiles = filteredFiles.slice(pageStart, pageStart + pageSize);

  const changeSort = (key: SortKey) => {
    if (sortKey === key) {
      setSortDir((d) => (d === "asc" ? "desc" : "asc"));
    } else {
      setSortKey(key);
      setSortDir(key === "modifiedAt" ? "desc" : "asc");
    }
    setPage(1);
  };

  const sortArrow = (key: SortKey) => (
    <span className={`sort-arrow ${sortKey === key ? "sort-arrow--active" : ""}`}>
      {sortKey === key ? (sortDir === "asc" ? "▲" : "▼") : "↕"}
    </span>
  );

  const renderPageNumbers = () => {
    const pages = [];
    const maxVisible = 5;
    let start = Math.max(1, currentPage - Math.floor(maxVisible / 2));
    let end = Math.min(pageCount, start + maxVisible - 1);

    if (end - start + 1 < maxVisible) {
      start = Math.max(1, end - maxVisible + 1);
    }

    for (let i = start; i <= end; i++) {
      pages.push(
        <button
          key={i}
          className={`pagination-btn ${currentPage === i ? "pagination-btn--active" : ""}`}
          onClick={() => setPage(i)}
        >
          {i}
        </button>
      );
    }
    return pages;
  };

  const onViewFile = async (filePath: string) => {
    try {
      setViewingPath(filePath);
      await viewRagPdf(filePath);
    } catch (err) {
      setError("Failed to open PDF: " + (err as Error).message);
    } finally {
      setViewingPath(null);
    }
  };

  const onDownloadFile = async (filePath: string, fileName: string) => {
    try {
      await downloadRagPdf(filePath, fileName);
    } catch (err) {
      setError("Failed to download: " + (err as Error).message);
    }
  };

  const perDayData = useMemo(() => {
    if (!stats) return [];
    const byDate: Record<string, number> = {};
    for (const c of stats.counties) {
      for (const [date, n] of Object.entries(c.byDate ?? {})) {
        byDate[date] = (byDate[date] ?? 0) + (n as number);
      }
    }
    return Object.entries(byDate)
      .sort((a, b) => (a[0] < b[0] ? -1 : 1))
      .slice(-14)
      .map(([date, count]) => ({ date, count }));
  }, [stats]);

  if (error) return <div className="page-error">{error}</div>;
  if (!stats) return <div className="page-loading">Loading…</div>;

  return (
    <div className="page">
      <div className="page-header">
        <h1>Dashboard</h1>
        <span className="muted">Last updated {fmtTime(stats.lastUpdated)}</span>
      </div>

      <div className="card-grid">
        <div className="stat-card">
          <span className="stat-label">Total Documents</span>
          <span className="stat-value">{stats.total}</span>
        </div>
        <div className="stat-card">
          <span className="stat-label">Counties Tracked</span>
          <span className="stat-value">{stats.counties.length}</span>
        </div>
      </div>

      <div className="chart-grid">
        <div className="chart-card">
          <h3 className="chart-title">Documents per County</h3>
          <ResponsiveContainer width="100%" height={260}>
            <BarChart data={perCountyData} margin={{ top: 8, right: 16, left: 0, bottom: 8 }}>
              <CartesianGrid stroke="#2d3548" strokeDasharray="3 3" />
              <XAxis dataKey="county" stroke="#9ca3af" fontSize={12} />
              <YAxis stroke="#9ca3af" fontSize={12} allowDecimals={false} />
              <Tooltip
                contentStyle={{
                  background: "#1e2330",
                  border: "1px solid #2d3548",
                  borderRadius: 6,
                  color: "#e5e7eb",
                }}
                cursor={{ fill: "rgba(59,130,246,0.08)" }}
              />
              <Bar dataKey="total" fill="#3b82f6" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>

        {perDayData.length > 0 && (
          <div className="chart-card">
            <h3 className="chart-title">Documents per Day (last 14)</h3>
            <ResponsiveContainer width="100%" height={260}>
              <LineChart data={perDayData} margin={{ top: 8, right: 16, left: 0, bottom: 8 }}>
                <CartesianGrid stroke="#2d3548" strokeDasharray="3 3" />
                <XAxis dataKey="date" stroke="#9ca3af" fontSize={12} />
                <YAxis stroke="#9ca3af" fontSize={12} allowDecimals={false} />
                <Tooltip
                  contentStyle={{
                    background: "#1e2330",
                    border: "1px solid #2d3548",
                    borderRadius: 6,
                    color: "#e5e7eb",
                  }}
                />
                <Legend wrapperStyle={{ color: "#9ca3af" }} />
                <Line
                  type="monotone"
                  dataKey="count"
                  stroke="#10b981"
                  strokeWidth={2}
                  dot={{ fill: "#10b981", r: 3 }}
                />
              </LineChart>
            </ResponsiveContainer>
          </div>
        )}
      </div>

      <h2>Per-County</h2>
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>County</th>
              <th>Total</th>
              <th>Last File</th>
            </tr>
          </thead>
          <tbody>
            {stats.counties.map((c) => (
              <tr key={c.county}>
                <td>{c.county}</td>
                <td>{c.total}</td>
                <td>{fmtTime(c.lastFileAt)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <h2>All Documents</h2>
      <div className="dashboard-controls">
        <div className="search-input-wrapper">
          <svg
            className="search-icon"
            width="18"
            height="18"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="2"
            strokeLinecap="round"
            strokeLinejoin="round"
          >
            <circle cx="11" cy="11" r="8"></circle>
            <line x1="21" y1="21" x2="16.65" y2="16.65"></line>
          </svg>
          <input
            placeholder="Search file name, county, or date folder…"
            value={fileSearch}
            onChange={(e) => {
              setFileSearch(e.target.value);
              setPage(1);
            }}
          />
        </div>
        <div className="page-size-selector">
          <span>Page size:</span>
          <select
            value={pageSize}
            onChange={(e) => {
              setPageSize(Number(e.target.value));
              setPage(1);
            }}
          >
            <option value={10}>10</option>
            <option value={20}>20</option>
            <option value={30}>30</option>
            <option value={50}>50</option>
          </select>
        </div>
        <span className="muted">
          {filteredFiles.length} file(s)
          {fileSearch && ` matching "${fileSearch}"`}
        </span>
      </div>

      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th className="sortable" onClick={() => changeSort("county")}>
                County{sortArrow("county")}
              </th>
              <th className="sortable" onClick={() => changeSort("date")}>
                Date Folder{sortArrow("date")}
              </th>
              <th className="sortable" onClick={() => changeSort("fileName")}>
                File{sortArrow("fileName")}
              </th>
              <th className="sortable" onClick={() => changeSort("modifiedAt")}>
                Modified{sortArrow("modifiedAt")}
              </th>
              <th>Actions</th>
            </tr>
          </thead>
          <tbody>
            {pageFiles.map((r) => (
              <tr key={r.filePath}>
                <td>{r.county}</td>
                <td>{r.date}</td>
                <td className="mono">{r.fileName}</td>
                <td>{fmtTime(r.modifiedAt)}</td>
                <td>
                  <div style={{ display: "flex", gap: 6 }}>
                    <button
                      className="source-btn source-btn--view"
                      title="View PDF"
                      onClick={() => onViewFile(r.filePath)}
                      disabled={viewingPath === r.filePath}
                    >
                      👁 View
                    </button>
                    <button
                      className="source-btn source-btn--dl"
                      title="Download PDF"
                      onClick={() => onDownloadFile(r.filePath, r.fileName)}
                    >
                      ⬇
                    </button>
                  </div>
                </td>
              </tr>
            ))}
            {filteredFiles.length === 0 && (
              <tr>
                <td colSpan={5} className="muted">
                  {recent.length === 0 ? "No files yet." : "No files match your search."}
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      {filteredFiles.length > 0 && (
        <div className="pagination">
          <div className="pagination-info" style={{ marginRight: "auto", marginLeft: 0 }}>
            Showing <strong>{pageStart + 1}</strong> to{" "}
            <strong>{Math.min(pageStart + pageSize, filteredFiles.length)}</strong> of{" "}
            <strong>{filteredFiles.length}</strong> documents
          </div>

          <button
            className="pagination-btn"
            onClick={() => setPage(1)}
            disabled={currentPage === 1}
            title="First Page"
          >
            «
          </button>
          <button
            className="pagination-btn"
            onClick={() => setPage((p) => Math.max(1, p - 1))}
            disabled={currentPage === 1}
            title="Previous Page"
          >
            ‹
          </button>

          {renderPageNumbers()}

          <button
            className="pagination-btn"
            onClick={() => setPage((p) => Math.min(pageCount, p + 1))}
            disabled={currentPage === pageCount}
            title="Next Page"
          >
            ›
          </button>
          <button
            className="pagination-btn"
            onClick={() => setPage(pageCount)}
            disabled={currentPage === pageCount}
            title="Last Page"
          >
            »
          </button>
        </div>
      )}
    </div>
  );
};
