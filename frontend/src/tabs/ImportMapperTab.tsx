import { useEffect, useMemo, useState } from 'react';
import { api, type PreviewIngestResponse, type TableSchemaMeta } from '../lib/api';

const UNMAPPED = '__UNMAPPED__';

interface ImportMapperTabProps {
  onRefresh: () => Promise<void>;
}

export function ImportMapperTab({ onRefresh }: ImportMapperTabProps) {
  const [tables, setTables] = useState<TableSchemaMeta[]>([]);
  const [selectedTable, setSelectedTable] = useState('PURCHASE_ORDER_LINES');
  const [file, setFile] = useState<File | null>(null);
  const [selectedSheet, setSelectedSheet] = useState<string>('');
  const [bucketMode, setBucketMode] = useState<'gross_physical' | 'unrestricted_only'>('gross_physical');
  const [dateFormat, setDateFormat] = useState<'DD/MM/YYYY' | 'MM/DD/YYYY'>('DD/MM/YYYY');
  const [preview, setPreview] = useState<PreviewIngestResponse | null>(null);
  const [mapping, setMapping] = useState<Record<string, string>>({});
  const [profileJson, setProfileJson] = useState('');
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<{ kind: 'ok' | 'err'; text: string } | null>(null);

  useEffect(() => {
    api.getSchemas().then((res) => {
      setTables(res.tables);
      if (res.tables.length && !res.tables.some((t) => t.table_name === selectedTable)) {
        setSelectedTable(res.tables[0].table_name);
      }
    }).catch(() => {});
  }, []);

  const runPreview = async (
    targetFile: File,
    table: string,
    opts?: { sheet?: string; mappingJson?: string; bucket?: string; dateFmt?: string },
  ) => {
    setBusy(true);
    setNotice(null);
    try {
      const fd = new FormData();
      fd.append('file', targetFile);
      if (opts?.sheet) fd.append('sheet_name', opts.sheet);
      if (opts?.mappingJson) fd.append('explicit_mapping', opts.mappingJson);
      fd.append('stock_bucket_mode', opts?.bucket || bucketMode);
      fd.append('date_format', opts?.dateFmt || dateFormat);

      const res = await api.previewIngest(table, fd);
      setPreview(res);
      if (res.selected_sheet) setSelectedSheet(res.selected_sheet);

      // Build canonical -> source mapping state from auto-suggested mapping
      const allCanon = new Set([...res.required_columns, ...res.optional_columns]);
      const canonToSrc: Record<string, string> = {};
      for (const [k, v] of Object.entries(res.suggested_mapping)) {
        if (!v) continue;
        if (allCanon.has(k) && !(k in canonToSrc)) {
          canonToSrc[k] = v;
        } else if (allCanon.has(v) && !(v in canonToSrc)) {
          canonToSrc[v] = k;
        }
      }
      setMapping(canonToSrc);
    } catch (err) {
      setPreview(null);
      setNotice({ kind: 'err', text: err instanceof Error ? err.message : 'Preview failed' });
    } finally {
      setBusy(false);
    }
  };

  const duplicateErrors = useMemo(() => {
    const used: Record<string, string[]> = {};
    for (const [canon, src] of Object.entries(mapping)) {
      if (!src || src === UNMAPPED) continue;
      used[src] = used[src] || [];
      used[src].push(canon);
    }
    return Object.entries(used)
      .filter(([, targets]) => targets.length > 1)
      .map(([src, targets]) => `Source column '${src}' is mapped multiple times (${targets.join(', ')}).`);
  }, [mapping]);

  const missingRequired = useMemo(() => {
    if (!preview) return [];
    return preview.required_columns.filter((req) => !mapping[req] || mapping[req] === UNMAPPED);
  }, [preview, mapping]);

  const buildExplicitMappingJson = () => {
    if (!preview) return '{}';
    const srcToCanon: Record<string, string> = {};
    for (const [canon, src] of Object.entries(mapping)) {
      if (src && src !== UNMAPPED) {
        srcToCanon[src] = canon;
      }
    }
    for (const raw of preview.raw_columns) {
      if (!(raw in srcToCanon)) {
        srcToCanon[raw] = '';
      }
    }
    return JSON.stringify({
      version: 1,
      target_table: selectedTable,
      stock_bucket_mode: bucketMode,
      date_format: dateFormat,
      explicit_mapping: srcToCanon,
    });
  };

  const handleCommit = async () => {
    if (!file || !preview || duplicateErrors.length || missingRequired.length) return;
    setBusy(true);
    setNotice(null);
    try {
      const fd = new FormData();
      fd.append('file', file);
      if (selectedSheet) fd.append('sheet_name', selectedSheet);
      fd.append('explicit_mapping', buildExplicitMappingJson());
      fd.append('stock_bucket_mode', bucketMode);
      fd.append('date_format', dateFormat);
      const res = await api.commitIngest(selectedTable, fd);
      await onRefresh();
      setNotice({
        kind: 'ok',
        text: `Ingested ${res.rows_loaded.toLocaleString()} row(s) into ${res.table_name}.${
          res.warnings.length ? ` Warnings: ${res.warnings.join(' | ')}` : ''
        }`,
      });
    } catch (err) {
      setNotice({ kind: 'err', text: err instanceof Error ? err.message : 'Ingest failed' });
    } finally {
      setBusy(false);
    }
  };

  const downloadProfile = () => {
    const content = buildExplicitMappingJson();
    const blob = new Blob([JSON.stringify(JSON.parse(content), null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `tonoplast_mapping_${selectedTable.toLowerCase()}.json`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  };

  const activeMeta = tables.find((t) => t.table_name === selectedTable);

  return (
    <div className="space-y-6">
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-3">
        <div>
          <h2 className="text-lg font-bold text-ink">CSV / Excel Import &amp; Interactive Column Mapper</h2>
          <p className="text-xs text-moss">
            Upload SAP, TallyPrime, Zoho, or vendor spreadsheets, align headers 1-to-1 with zero Python edits, and reuse JSON mapping profiles.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <a
            href={`/api/v1/templates/${encodeURIComponent(selectedTable)}?format=csv`}
            download={`${selectedTable.toLowerCase()}_template.csv`}
            className="rounded-lg border border-border bg-surface px-3 py-1.5 text-xs font-semibold text-ink hover:border-forest"
          >
            Download CSV Template
          </a>
          <a
            href="/api/v1/templates"
            download="tonoplast_starter_templates.xlsx"
            className="rounded-lg border border-border bg-surface px-3 py-1.5 text-xs font-semibold text-ink hover:border-forest"
          >
            All Starter Templates (.xlsx)
          </a>
        </div>
      </div>

      {/* Step 1 Controls */}
      <div className="rounded-xl border border-border bg-surface p-5 space-y-4">
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <label className="block space-y-1 text-xs">
            <span className="font-semibold text-ink">1. Target Workspace Table</span>
            <select
              value={selectedTable}
              onChange={(e) => {
                const next = e.target.value;
                setSelectedTable(next);
                setSelectedSheet('');
                if (file) runPreview(file, next);
              }}
              className="w-full rounded-lg border border-border bg-ivory px-3 py-2 text-xs font-mono text-ink"
            >
              {tables.map((t) => (
                <option key={t.table_name} value={t.table_name}>
                  {t.table_name}
                </option>
              ))}
            </select>
            {activeMeta && <span className="block text-[11px] text-moss">{activeMeta.description}</span>}
          </label>

          <label className="block space-y-1 text-xs">
            <span className="font-semibold text-ink">2. Regional Date Parsing</span>
            <select
              value={dateFormat}
              onChange={(e) => setDateFormat(e.target.value as 'DD/MM/YYYY' | 'MM/DD/YYYY')}
              className="w-full rounded-lg border border-border bg-ivory px-3 py-2 text-xs text-ink"
            >
              <option value="DD/MM/YYYY">DD/MM/YYYY (India / EU / ISO)</option>
              <option value="MM/DD/YYYY">MM/DD/YYYY (US Standard)</option>
            </select>
          </label>

          {selectedTable === 'WAREHOUSE_INVENTORY_LEDGER' ? (
            <label className="block space-y-1 text-xs">
              <span className="font-semibold text-ink">3. Stock Bucket Mode (SAP MB52)</span>
              <select
                value={bucketMode}
                onChange={(e) => setBucketMode(e.target.value as 'gross_physical' | 'unrestricted_only')}
                className="w-full rounded-lg border border-border bg-ivory px-3 py-2 text-xs text-ink"
              >
                <option value="gross_physical">gross_physical (Unrestricted + Blocked/Inspection)</option>
                <option value="unrestricted_only">unrestricted_only (Strictly Unrestricted Use)</option>
              </select>
            </label>
          ) : (
            <div className="space-y-1 text-xs">
              <span className="font-semibold text-ink block">3. Optional Saved Mapping Profile (.json)</span>
              <input
                type="file"
                accept=".json"
                onChange={async (e) => {
                  const jf = e.target.files?.[0];
                  if (!jf) return;
                  const txt = await jf.text();
                  setProfileJson(txt);
                  if (file) runPreview(file, selectedTable, { sheet: selectedSheet, mappingJson: txt });
                }}
                className="block w-full text-xs text-moss file:mr-2 file:rounded-md file:border file:border-border file:bg-ivory file:px-2.5 file:py-1 file:text-xs file:font-semibold file:text-ink"
              />
            </div>
          )}
        </div>

        <div className="pt-2 border-t border-border-light flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <input
            type="file"
            accept=".csv,.xlsx,.xlsm,.xls,.pdf"
            onChange={(e) => {
              const f = e.target.files?.[0];
              if (!f) return;
              setFile(f);
              setSelectedSheet('');
              runPreview(f, selectedTable, { mappingJson: profileJson || undefined });
            }}
            className="text-xs text-ink file:mr-3 file:rounded-lg file:border-0 file:bg-forest file:px-4 file:py-2 file:text-xs file:font-semibold file:text-white hover:file:bg-canopy cursor-pointer"
          />

          {preview && preview.sheet_names.length > 1 && (
            <label className="flex items-center gap-2 text-xs">
              <span className="font-semibold text-moss">Excel Sheet:</span>
              <select
                value={selectedSheet}
                onChange={(e) => {
                  const s = e.target.value;
                  setSelectedSheet(s);
                  if (file) runPreview(file, selectedTable, { sheet: s });
                }}
                className="rounded-lg border border-border bg-ivory px-2.5 py-1.5 text-xs text-ink"
              >
                {preview.sheet_names.map((name) => (
                  <option key={name} value={name}>
                    {name}
                  </option>
                ))}
              </select>
            </label>
          )}
        </div>
      </div>

      {notice && (
        <div
          className={`rounded-xl border px-4 py-3 text-xs font-medium ${
            notice.kind === 'ok'
              ? 'border-forest/25 bg-sage-soft text-canopy'
              : 'border-danger/25 bg-danger-soft text-danger'
          }`}
        >
          {notice.text}
        </div>
      )}

      {preview && (
        <div className="rounded-xl border border-border bg-surface p-5 space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-border-light pb-3">
            <div>
              <h3 className="text-sm font-bold text-ink">
                Interactive Column Mapping &mdash; {preview.filename} ({preview.row_count.toLocaleString()} rows)
              </h3>
              <p className="text-xs text-moss">
                Map each required canonical column below, then commit to DuckDB.
              </p>
            </div>
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                onClick={downloadProfile}
                className="rounded-lg border border-border bg-ivory px-3 py-1.5 text-xs font-semibold text-ink hover:border-forest"
              >
                Save Mapping Profile (.json)
              </button>
              <button
                type="button"
                disabled={busy || duplicateErrors.length > 0 || missingRequired.length > 0}
                onClick={handleCommit}
                className="rounded-lg bg-forest px-4 py-1.5 text-xs font-semibold text-white hover:bg-canopy disabled:opacity-45"
              >
                {busy ? 'Importing...' : `Commit ${preview.row_count.toLocaleString()} Rows`}
              </button>
            </div>
          </div>

          {duplicateErrors.length > 0 && (
            <div className="rounded-lg border border-danger/30 bg-danger-soft px-3.5 py-2.5 text-xs text-danger space-y-1">
              {duplicateErrors.map((msg) => (
                <div key={msg}>{msg}</div>
              ))}
            </div>
          )}

          {missingRequired.length > 0 && (
            <div className="rounded-lg border border-warning/30 bg-warning-soft px-3.5 py-2.5 text-xs text-warning">
              Map required column(s) before committing: <strong>{missingRequired.join(', ')}</strong>
            </div>
          )}

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-3">
            {[...preview.required_columns, ...preview.optional_columns].map((canon) => {
              const isReq = preview.required_columns.includes(canon);
              const selectedSrc = mapping[canon] || UNMAPPED;
              return (
                <div
                  key={canon}
                  className="rounded-lg border border-border-light bg-ivory/60 px-3.5 py-2.5 flex flex-col sm:flex-row sm:items-center justify-between gap-2"
                >
                  <div>
                    <div className="text-xs font-mono font-semibold text-ink flex items-center gap-1.5">
                      <span>{canon}</span>
                      {isReq && (
                        <span className="rounded bg-danger-soft px-1.5 py-0.5 text-[10px] font-sans text-danger">Required</span>
                      )}
                    </div>
                    <div className="text-[11px] text-moss">
                      {selectedSrc !== UNMAPPED ? preview.sample_values[selectedSrc] : 'Unmapped'}
                    </div>
                  </div>
                  <select
                    value={selectedSrc}
                    onChange={(e) => setMapping((prev) => ({ ...prev, [canon]: e.target.value }))}
                    className="rounded-md border border-border bg-surface px-2.5 py-1.5 text-xs font-mono text-ink min-w-[180px]"
                  >
                    <option value={UNMAPPED}>&mdash; Not mapped &mdash;</option>
                    {preview.raw_columns.map((raw) => (
                      <option key={raw} value={raw}>
                        {raw}
                      </option>
                    ))}
                  </select>
                </div>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
}
