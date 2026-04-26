import React, { useEffect, useState } from "react";
import {
  addCounty,
  fetchCounties,
  runCountyNow,
  startCounty,
  stopCounty,
} from "../api";
import { CountyConfig, CountyListItem } from "../types";

const emptyForm: CountyConfig = {
  name: "",
  scraper: "",
  schedule: "0 */6 * * *",
  enabled: true,
};

export const CountiesPage: React.FC = () => {
  const [counties, setCounties] = useState<CountyListItem[]>([]);
  const [form, setForm] = useState<CountyConfig>(emptyForm);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const reload = async () => {
    try {
      setCounties(await fetchCounties());
      setError(null);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    reload();
    const id = setInterval(reload, 5000);
    return () => clearInterval(id);
  }, []);

  const onAdd = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await addCounty(form);
      setForm(emptyForm);
      await reload();
    } catch (err) {
      setError((err as Error).message);
    }
  };

  const guarded = (fn: () => Promise<unknown>) => async () => {
    try {
      await fn();
      await reload();
    } catch (err) {
      setError((err as Error).message);
    }
  };

  return (
    <div className="page">
      <div className="page-header">
        <h1>Counties</h1>
        <span className="muted">{counties.length} configured</span>
      </div>
      {error && <div className="page-error">{error}</div>}

      <form className="add-county" onSubmit={onAdd}>
        <h2>Add County</h2>
        <div className="form-row">
          <input
            placeholder="Name (e.g. Travis)"
            value={form.name}
            onChange={(e) => setForm({ ...form, name: e.target.value })}
            required
          />
          <input
            placeholder="Scraper file (e.g. travis.py)"
            value={form.scraper}
            onChange={(e) => setForm({ ...form, scraper: e.target.value })}
            required
          />
          <input
            placeholder="Cron schedule"
            value={form.schedule}
            onChange={(e) => setForm({ ...form, schedule: e.target.value })}
            required
          />
          <label className="inline-check">
            <input
              type="checkbox"
              checked={form.enabled}
              onChange={(e) => setForm({ ...form, enabled: e.target.checked })}
            />
            Enabled
          </label>
          <button type="submit">Add</button>
        </div>
      </form>

      {/* County cards — compact grid replacing the old table */}
      <div className="county-cards">
        {loading && counties.length === 0 && (
          <div className="muted">Loading counties…</div>
        )}
        {counties.map((c) => (
          <div key={c.name} className="county-card">
            <div className="county-card-header">
              <strong>{c.name}</strong>
              <span className={`badge badge--${c.job.status}`}>
                {c.job.status}
              </span>
            </div>
            <div className="county-card-body">
              <div><span className="hit-label">Scraper</span><code>{c.scraper}</code></div>
              <div><span className="hit-label">Schedule</span><code>{c.schedule}</code></div>
              <div><span className="hit-label">Files</span>{c.stats.total}</div>
            </div>
            <div className="county-card-actions">
              <button onClick={guarded(() => startCounty(c.name))}>Start</button>
              <button onClick={guarded(() => stopCounty(c.name))}>Stop</button>
              <button onClick={guarded(() => runCountyNow(c.name))}>Run now</button>
            </div>
          </div>
        ))}
        {!loading && counties.length === 0 && (
          <div className="muted">No counties configured.</div>
        )}
      </div>
    </div>
  );
};
