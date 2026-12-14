import { useEffect, useState } from 'react';
import type { WorkspaceConfigDto } from '../lib/api';
import { api } from '../lib/api';
import { formatCurrency, safeNumber } from '../lib/format';

interface WaterfallRow {
  Stage: string;
  Amount: number;
  Type: string;
}

interface SimulatorTabProps {
  config: WorkspaceConfigDto | null;
}

export function SimulatorTab({ config }: SimulatorTabProps) {
  const [delayDays, setDelayDays] = useState(0);
  const [qaHoldPct, setQaHoldPct] = useState(0);
  const [surgeMult, setSurgeMult] = useState(1.0);
  const [simResult, setSimResult] = useState<{
    delta_net_exposure: number;
    delta_total_exposure: number;
    delta_min_hours_to_halt: number;
    min_hours_to_halt: number;
    waterfall: WaterfallRow[];
    exposure_summary: Record<string, unknown>;
  } | null>(null);
  const [loading, setLoading] = useState(false);

  const run = async (d: number, q: number, s: number) => {
    setLoading(true);
    try {
      const res = await api.simulate(d, q / 100.0, s);
      setSimResult(res);
    } catch {
      // keep existing state cleanly on transient error
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    run(delayDays, qaHoldPct, surgeMult);
  }, [delayDays, qaHoldPct, surgeMult]);

  const applyPreset = (d: number, q: number, s: number) => {
    setDelayDays(d);
    setQaHoldPct(q);
    setSurgeMult(s);
  };

  const stages = Array.isArray(simResult?.waterfall) ? simResult.waterfall : [];
  const maxAbs = Math.max(1, ...stages.map((item) => Math.abs(safeNumber(item.Amount))));

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-lg font-bold text-ink">What-If Sensitivity &amp; Supply Disruption Planner</h2>
        <p className="text-xs text-moss">
          Model inbound transit delays, incoming QA inspection holds, or demand surges without altering live DuckDB tables.
        </p>
      </div>

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-2.5">
        <button
          type="button"
          onClick={() => applyPreset(0, 0, 1.0)}
          className="rounded-xl border border-border bg-surface px-3.5 py-2.5 text-xs font-semibold text-ink hover:border-forest"
        >
          Baseline Schedule
        </button>
        <button
          type="button"
          onClick={() => applyPreset(3, 5, 1.0)}
          className="rounded-xl border border-border bg-surface px-3.5 py-2.5 text-xs font-semibold text-ink hover:border-forest"
        >
          +3d Transit Delay
        </button>
        <button
          type="button"
          onClick={() => applyPreset(1, 35, 1.0)}
          className="rounded-xl border border-border bg-surface px-3.5 py-2.5 text-xs font-semibold text-ink hover:border-forest"
        >
          35% QA Inspection Hold
        </button>
        <button
          type="button"
          onClick={() => applyPreset(2, 15, 1.35)}
          className="rounded-xl border border-border bg-surface px-3.5 py-2.5 text-xs font-semibold text-ink hover:border-forest"
        >
          1.35x Demand Surge
        </button>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-5 rounded-xl border border-border bg-surface p-5">
        <label className="block space-y-2 text-xs">
          <div className="flex justify-between font-semibold">
            <span className="text-ink">Inbound Transit Delay</span>
            <span className="font-mono text-forest">{delayDays} day(s)</span>
          </div>
          <input
            type="range"
            min={0}
            max={14}
            step={1}
            value={delayDays}
            onChange={(e) => setDelayDays(Number(e.target.value))}
            className="w-full accent-[#2F6B4F]"
          />
        </label>

        <label className="block space-y-2 text-xs">
          <div className="flex justify-between font-semibold">
            <span className="text-ink">Incoming QA Hold Rate</span>
            <span className="font-mono text-forest">{qaHoldPct}%</span>
          </div>
          <input
            type="range"
            min={0}
            max={60}
            step={5}
            value={qaHoldPct}
            onChange={(e) => setQaHoldPct(Number(e.target.value))}
            className="w-full accent-[#2F6B4F]"
          />
        </label>

        <label className="block space-y-2 text-xs">
          <div className="flex justify-between font-semibold">
            <span className="text-ink">Schedule Demand Multiplier</span>
            <span className="font-mono text-forest">{surgeMult.toFixed(2)}x</span>
          </div>
          <input
            type="range"
            min={0.8}
            max={1.6}
            step={0.05}
            value={surgeMult}
            onChange={(e) => setSurgeMult(Number(e.target.value))}
            className="w-full accent-[#2F6B4F]"
          />
        </label>
      </div>

      {simResult && (
        <div className="space-y-5">
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div className="rounded-xl border border-border bg-surface p-4">
              <div className="text-[11px] font-semibold uppercase tracking-wider text-moss">Simulated Net Exposure</div>
              <div className="mt-1 text-2xl font-bold text-ink tabular-nums">
                {formatCurrency(simResult.exposure_summary.net_exposure, config || undefined)}
              </div>
              <div className={`text-xs mt-1 font-mono ${simResult.delta_net_exposure > 0 ? 'text-danger' : 'text-forest'}`}>
                Delta: {simResult.delta_net_exposure >= 0 ? '+' : ''}
                {formatCurrency(simResult.delta_net_exposure, config || undefined)}
              </div>
            </div>

            <div className="rounded-xl border border-border bg-surface p-4">
              <div className="text-[11px] font-semibold uppercase tracking-wider text-moss">Total Stoppage Exposure</div>
              <div className="mt-1 text-2xl font-bold text-ink tabular-nums">
                {formatCurrency(simResult.exposure_summary.total_stoppage_exposure, config || undefined)}
              </div>
              <div className={`text-xs mt-1 font-mono ${simResult.delta_total_exposure > 0 ? 'text-danger' : 'text-forest'}`}>
                Delta: {simResult.delta_total_exposure >= 0 ? '+' : ''}
                {formatCurrency(simResult.delta_total_exposure, config || undefined)}
              </div>
            </div>

            <div className="rounded-xl border border-border bg-surface p-4">
              <div className="text-[11px] font-semibold uppercase tracking-wider text-moss">Shortest Line Coverage</div>
              <div className="mt-1 text-2xl font-bold text-ink tabular-nums">
                {safeNumber(simResult.min_hours_to_halt, 48).toFixed(1)} hrs
              </div>
              <div className="text-xs mt-1 font-mono text-moss">
                {loading ? 'Updating...' : `Shift: ${safeNumber(simResult.delta_min_hours_to_halt).toFixed(1)} hrs`}
              </div>
            </div>
          </div>

          <div className="rounded-xl border border-border bg-surface p-5 space-y-3">
            <h3 className="text-sm font-bold text-ink">Additive Exposure Attribution Waterfall</h3>
            <div className="space-y-2.5">
              {stages.map((item, idx) => {
                const val = safeNumber(item.Amount);
                const pct = Math.min(100, (Math.abs(val) / maxAbs) * 100);
                const isIncrease = val > 0 && idx > 0 && item.Type !== 'total';
                return (
                  <div key={`${item.Stage}-${idx}`} className="grid grid-cols-12 items-center gap-3 text-xs">
                    <div className="col-span-5 sm:col-span-4 font-medium text-ink truncate">{item.Stage}</div>
                    <div className="col-span-4 sm:col-span-6 h-5 rounded bg-surface-muted overflow-hidden">
                      <div
                        className={`h-full rounded transition-all ${isIncrease ? 'bg-danger' : 'bg-forest'}`}
                        style={{ width: `${Math.max(2, pct)}%` }}
                      />
                    </div>
                    <div className="col-span-3 sm:col-span-2 text-right font-mono font-semibold tabular-nums text-ink">
                      {formatCurrency(val, config || undefined)}
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
