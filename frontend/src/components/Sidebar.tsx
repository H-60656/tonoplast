import { useState } from 'react';
import { ArrowUpCircle, Database, Download, FolderPlus, Layers, RotateCcw, Sparkles, Trash2 } from 'lucide-react';
import { api, type DesktopUpdateCheckDto, type SummaryDto, type WorkspaceConfigDto } from '../lib/api';

interface SidebarProps {
  config: WorkspaceConfigDto | null;
  summary: SummaryDto | null;
  busy: boolean;
  onRefresh: () => Promise<void>;
  onResetApprovals: () => Promise<void>;
  onClearWorkspace: () => Promise<void>;
  onLoadDemo: () => Promise<void>;
  onSwitchWorkspace: (name: string, create: boolean) => Promise<void>;
}

export function Sidebar({
  config,
  summary,
  busy,
  onResetApprovals,
  onClearWorkspace,
  onLoadDemo,
  onSwitchWorkspace,
}: SidebarProps) {
  const [newWsName, setNewWsName] = useState('');
  const [wsOpen, setWsOpen] = useState(false);
  const [updateInfo, setUpdateInfo] = useState<DesktopUpdateCheckDto | null>(null);
  const [updateMsg, setUpdateMsg] = useState<string | null>(null);
  const [updating, setUpdating] = useState(false);

  const counts = summary?.telemetry?.table_row_counts || {};
  const totalAsns = counts.ASN_LINES_RAW ?? 0;
  const totalPos = counts.PURCHASE_ORDER_LINES ?? 0;
  const totalSkus = counts.ITEM_MASTER ?? 0;
  const queryMs = summary?.query_latency_ms ?? summary?.telemetry?.latency_ms ?? 0;
  const dbRaw = config ? config.db_path || ':memory:' : null;
  const dbDisplay = dbRaw === null ? 'Loading...' : dbRaw === ':memory:' ? 'In-Memory' : dbRaw.split(/[/\\]/).pop() || dbRaw;
  const connected = summary?.telemetry?.connected !== false;

  return (
    <aside className="w-full lg:w-72 shrink-0 bg-canopy text-white flex flex-col justify-between border-b lg:border-b-0 lg:border-r border-canopy-dark">
      <div className="p-5 space-y-5">
        <div className="flex items-center gap-3 pb-4 border-b border-white/10">
          <img src="/images/logo_white.png" alt="Tonoplast" className="h-10 w-10 rounded-lg" />
          <div>
            <div className="text-lg font-bold tracking-tight">Tonoplast</div>
            <div className="text-xs text-[#B4C7B9]">Reconciliation Workspace</div>
          </div>
        </div>

        <div className="space-y-2">
          <div className="text-[11px] font-bold uppercase tracking-wider text-[#A8BEB0] flex items-center gap-1.5">
            <Database className="h-3.5 w-3.5" />
            Workspace Status
          </div>
          <div className="rounded-lg border border-[#2B5E4E] bg-[#1F4D3F] p-3 text-xs space-y-2">
            <div className="flex justify-between items-center pb-1.5 border-b border-white/10">
              <span className="text-[#D1E0D7]">Engine</span>
              <span className={`font-semibold ${connected ? 'text-[#7FD19E]' : 'text-amber-300'}`}>
                {connected ? 'DuckDB Ready' : 'Offline'}
              </span>
            </div>
            <div className="flex justify-between items-center">
              <span className="text-[#A8BEB0]">Storage</span>
              <code className="rounded bg-black/25 px-1.5 py-0.5 text-[11px] text-white">{dbDisplay}</code>
            </div>
            <div className="flex justify-between items-center">
              <span className="text-[#A8BEB0]">Records</span>
              <span className="font-semibold tabular-nums">
                {totalAsns.toLocaleString()} ASNs &bull; {totalPos.toLocaleString()} POs
              </span>
            </div>
            <div className="flex justify-between items-center">
              <span className="text-[#A8BEB0]">Catalog</span>
              <span className="text-sage-soft tabular-nums">{totalSkus.toLocaleString()} SKUs</span>
            </div>
            <div className="flex justify-between items-center">
              <span className="text-[#A8BEB0]">Query Time</span>
              <span className="text-sage-soft tabular-nums">{queryMs.toFixed(1)} ms</span>
            </div>
          </div>
        </div>

        <div className="space-y-2">
          <div className="text-[11px] font-bold uppercase tracking-wider text-[#A8BEB0]">Exports &amp; Workspace</div>
          <a
            href="/api/v1/export/reconciliation"
            download="tonoplast_reconciliation_pack.xlsx"
            className="w-full inline-flex items-center justify-center gap-2 rounded-lg bg-forest px-3 py-2 text-xs font-semibold text-white hover:bg-[#387c5d] transition-colors"
          >
            <Download className="h-3.5 w-3.5" />
            Export Workbook (.xlsx)
          </a>
          <button
            type="button"
            disabled={busy}
            onClick={onResetApprovals}
            className="w-full inline-flex items-center justify-center gap-2 rounded-lg border border-white/15 bg-white/5 px-3 py-2 text-xs font-medium text-white/90 hover:bg-white/10 disabled:opacity-50 transition-colors"
          >
            <RotateCcw className="h-3.5 w-3.5" />
            Reset Manual Approvals
          </button>
          <button
            type="button"
            disabled={busy}
            onClick={onClearWorkspace}
            className="w-full inline-flex items-center justify-center gap-2 rounded-lg border border-white/15 bg-white/5 px-3 py-2 text-xs font-medium text-white/90 hover:bg-white/10 disabled:opacity-50 transition-colors"
          >
            <Trash2 className="h-3.5 w-3.5" />
            Clear Workspace
          </button>
        </div>

        <div className="space-y-2">
          <div className="text-[11px] font-bold uppercase tracking-wider text-[#A8BEB0]">Evaluation Data</div>
          <button
            type="button"
            disabled={busy}
            onClick={onLoadDemo}
            className="w-full inline-flex items-center justify-center gap-2 rounded-lg border border-sage/40 bg-sage/15 px-3 py-2 text-xs font-semibold text-sage-soft hover:bg-sage/25 disabled:opacity-50 transition-colors"
          >
            <Sparkles className="h-3.5 w-3.5" />
            Load Sample Plant Data
          </button>
        </div>

        {config?.desktop_mode && (
          <div className="rounded-lg border border-white/15 bg-white/5 p-3 space-y-2.5">
            <button
              type="button"
              onClick={() => setWsOpen((prev) => !prev)}
              className="w-full flex items-center justify-between text-xs font-semibold text-white"
            >
              <span className="inline-flex items-center gap-1.5">
                <Layers className="h-3.5 w-3.5 text-sage-soft" />
                Plant Workspaces
              </span>
              <span className="text-white/60">{wsOpen ? '−' : '+'}</span>
            </button>
            {wsOpen && (
              <div className="space-y-2.5 pt-1">
                <select
                  aria-label="Active Workspace"
                  value={config.active_workspace_slug || 'default'}
                  onChange={(e) => onSwitchWorkspace(e.target.value, false)}
                  disabled={busy}
                  className="w-full rounded-md border border-white/20 bg-canopy-dark px-2.5 py-1.5 text-xs text-white"
                >
                  {config.workspaces.map((ws) => (
                    <option key={ws.slug} value={ws.slug}>
                      {ws.display_name} ({ws.slug})
                    </option>
                  ))}
                </select>
                <div className="flex gap-1.5">
                  <input
                    type="text"
                    value={newWsName}
                    onChange={(e) => setNewWsName(e.target.value)}
                    placeholder="New plant name..."
                    className="flex-1 min-w-0 rounded-md border border-white/20 bg-canopy-dark px-2.5 py-1.5 text-xs text-white placeholder:text-white/45"
                  />
                  <button
                    type="button"
                    disabled={busy || !newWsName.trim()}
                    onClick={async () => {
                      const val = newWsName.trim();
                      if (!val) return;
                      await onSwitchWorkspace(val, true);
                      setNewWsName('');
                    }}
                    className="inline-flex items-center gap-1 rounded-md bg-forest px-2.5 py-1.5 text-xs font-semibold text-white hover:bg-[#387c5d] disabled:opacity-40"
                    title="Create & open workspace"
                  >
                    <FolderPlus className="h-3.5 w-3.5" />
                  </button>
                </div>
              </div>
            )}
          </div>
        )}

        {config?.desktop_mode && (
          <div className="rounded-lg border border-white/15 bg-white/5 p-3 space-y-2 text-xs">
            <div className="flex items-center justify-between gap-2">
              <span className="text-[#A8BEB0]">App v{config.app_version || '0.3.5'}</span>
              <button
                type="button"
                disabled={busy || updating}
                onClick={async () => {
                  setUpdating(true);
                  setUpdateMsg(null);
                  try {
                    const res = await api.checkDesktopUpdate();
                    setUpdateInfo(res);
                    if (res.status === 'offline') {
                      setUpdateMsg('Offline — update check skipped.');
                    } else if (!res.update_available) {
                      setUpdateMsg(`Up to date (v${res.current_version}).`);
                    }
                  } catch (err) {
                    setUpdateMsg(err instanceof Error ? err.message : 'Check failed.');
                  } finally {
                    setUpdating(false);
                  }
                }}
                className="text-[11px] font-semibold text-sage-soft hover:text-white underline disabled:opacity-50"
              >
                {updating ? 'Checking...' : 'Check Updates'}
              </button>
            </div>
            {updateInfo?.update_available && (
              <button
                type="button"
                disabled={busy || updating}
                onClick={async () => {
                  setUpdating(true);
                  setUpdateMsg(`Downloading & verifying v${updateInfo.latest_version}...`);
                  try {
                    const res = await api.applyDesktopUpdate();
                    setUpdateMsg(
                      res.status === 'launching'
                        ? `Installing v${res.latest_version} (SHA-256 verified)...`
                        : `Already up to date (v${res.current_version}).`,
                    );
                  } catch (err) {
                    setUpdateMsg(err instanceof Error ? err.message : 'Update failed.');
                  } finally {
                    setUpdating(false);
                  }
                }}
                className="w-full inline-flex items-center justify-center gap-1.5 rounded-md bg-forest px-2.5 py-1.5 text-xs font-semibold text-white hover:bg-[#387c5d] disabled:opacity-50"
              >
                <ArrowUpCircle className="h-3.5 w-3.5" />
                Update to v{updateInfo.latest_version}
              </button>
            )}
            {updateMsg && <p className="text-[11px] text-[#D1E0D7] leading-snug">{updateMsg}</p>}
          </div>
        )}
      </div>

      <div className="p-5 pt-0 text-[11px] text-white/55 border-t border-white/10 mt-4 pt-3">
        Local-first DuckDB SQL &bull; <a href="/docs" target="_blank" rel="noreferrer" className="underline hover:text-white">REST API Docs</a>
      </div>
    </aside>
  );
}
