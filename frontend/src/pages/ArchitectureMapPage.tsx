import {
  ArrowLeft,
  Database,
  FileCode2,
  GitBranch,
  Globe,
  Loader2,
  Package,
  Search,
  ZoomIn,
  ZoomOut,
} from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ProGateBanner } from "../components/ProGateBanner";
import { RepoSubnav } from "../components/RepoSubnav";
import { ApiError, apiFetch } from "../lib/api";
import type { ArchNode, ArchitectureMapResponse } from "../types/api";

const LAYER_ORDER = ["frontend", "api", "middleware", "service", "backend", "database", "config", "module", "external", "test"] as const;

const LAYER_META: Record<string, { label: string; bg: string; stroke: string; badge: string }> = {
  frontend: { label: "Frontend", bg: "#eef2ff", stroke: "#4f46e5", badge: "bg-indigo-50 text-indigo-700 dark:bg-indigo-950/60 dark:text-indigo-300" },
  api: { label: "API / Routes", bg: "#ecfeff", stroke: "#0891b2", badge: "bg-cyan-50 text-cyan-700 dark:bg-cyan-950/60 dark:text-cyan-300" },
  middleware: { label: "Middleware", bg: "#fffbeb", stroke: "#d97706", badge: "bg-amber-50 text-amber-700 dark:bg-amber-950/60 dark:text-amber-300" },
  service: { label: "Services", bg: "#f5f3ff", stroke: "#7c3aed", badge: "bg-violet-50 text-violet-700 dark:bg-violet-950/60 dark:text-violet-300" },
  backend: { label: "Backend Core", bg: "#eff6ff", stroke: "#2563eb", badge: "bg-blue-50 text-blue-700 dark:bg-blue-950/60 dark:text-blue-300" },
  database: { label: "Database", bg: "#ecfdf5", stroke: "#059669", badge: "bg-emerald-50 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300" },
  external: { label: "Dependencies", bg: "#fdf2f8", stroke: "#db2777", badge: "bg-pink-50 text-pink-700 dark:bg-pink-950/60 dark:text-pink-300" },
  config: { label: "Config", bg: "#f8fafc", stroke: "#475569", badge: "bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300" },
  module: { label: "Modules", bg: "#f1f5f9", stroke: "#64748b", badge: "bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300" },
  test: { label: "Tests", bg: "#f0fdf4", stroke: "#16a34a", badge: "bg-green-50 text-green-700 dark:bg-green-950/60 dark:text-green-300" },
};

export function ArchitectureMapPage() {
  const { id } = useParams<{ id: string }>();
  const [data, setData] = useState<ArchitectureMapResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [layerFilter, setLayerFilter] = useState<string>("all");
  const [search, setSearch] = useState("");
  const [selectedNode, setSelectedNode] = useState<ArchNode | null>(null);
  const [zoom, setZoom] = useState(1);
  const [activeTab, setActiveTab] = useState<"map" | "routes" | "db" | "deps">("map");

  useEffect(() => {
    if (!id) return;
    let active = true;
    const load = async () => {
      setLoading(true);
      setError(null);
      try {
        const res = await apiFetch<ArchitectureMapResponse>(`/repos/${id}/architecture-map`);
        if (!active) return;
        setData(res);
        setSelectedNode(res.nodes[0] ?? null);
      } catch (err) {
        if (active) setError(err instanceof ApiError ? err.message : "Could not load architecture map.");
      } finally {
        if (active) setLoading(false);
      }
    };
    void load();
    return () => {
      active = false;
    };
  }, [id]);

  const { positionedNodes, visibleEdges, canvasWidth, canvasHeight, availableLayers } = useMemo(() => {
    if (!data) return { positionedNodes: [], visibleEdges: [], canvasWidth: 960, canvasHeight: 420, availableLayers: [] as string[] };
    const q = search.trim().toLowerCase();
    const layersPresent = Array.from(new Set(data.nodes.map((n) => n.layer))).sort(
      (a, b) => LAYER_ORDER.indexOf(a as (typeof LAYER_ORDER)[number]) - LAYER_ORDER.indexOf(b as (typeof LAYER_ORDER)[number]),
    );

    const filtered = data.nodes.filter((n) => {
      if (layerFilter !== "all" && n.layer !== layerFilter) return false;
      if (q && !`${n.label} ${n.path ?? ""} ${n.description}`.toLowerCase().includes(q)) return false;
      return true;
    });

    const grouped: Record<string, ArchNode[]> = {};
    for (const n of filtered) {
      grouped[n.layer] = grouped[n.layer] ?? [];
      grouped[n.layer].push(n);
    }

    const activeLayers = LAYER_ORDER.filter((l) => grouped[l]?.length);
    const colWidth = 225;
    const rowHeight = 82;
    const padX = 36;
    const padY = 54;
    const maxPerCol = Math.max(1, ...activeLayers.map((l) => grouped[l].length));

    const pos: (ArchNode & { x: number; y: number })[] = [];
    const posById: Record<string, { x: number; y: number }> = {};

    activeLayers.forEach((layer, colIdx) => {
      const colNodes = grouped[layer];
      colNodes.forEach((node, rowIdx) => {
        const x = padX + colIdx * colWidth;
        const y = padY + rowIdx * rowHeight;
        pos.push({ ...node, x, y });
        posById[node.id] = { x, y };
      });
    });

    const edges = data.edges
      .filter((e) => posById[e.source] && posById[e.target])
      .map((e) => ({
        ...e,
        x1: posById[e.source].x + 172,
        y1: posById[e.source].y + 28,
        x2: posById[e.target].x,
        y2: posById[e.target].y + 28,
      }));

    return {
      positionedNodes: pos,
      visibleEdges: edges,
      canvasWidth: Math.max(880, padX * 2 + activeLayers.length * colWidth),
      canvasHeight: Math.max(360, padY * 2 + maxPerCol * rowHeight),
      availableLayers: layersPresent,
    };
  }, [data, layerFilter, search]);

  if (loading) {
    return (
      <div className="flex min-h-[60vh] items-center justify-center">
        <Loader2 className="h-8 w-8 animate-spin text-brand-600" />
      </div>
    );
  }

  if (error || !data || !id) {
    return (
      <div className="mx-auto max-w-5xl px-4 py-10 sm:px-6">
        <div className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700 dark:border-red-900/60 dark:bg-red-950/40 dark:text-red-300">
          {error || "Architecture map not available."}
        </div>
      </div>
    );
  }

  const nodeW = 172;
  const nodeH = 56;

  return (
    <div className="mx-auto max-w-7xl px-4 py-6 sm:px-6 animate-fade-in">
      <Link
        to="/dashboard"
        className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-white"
      >
        <ArrowLeft className="h-4 w-4" />
        Back to Dashboard
      </Link>

      <div className="mt-3 flex flex-col justify-between gap-3 sm:flex-row sm:items-end">
        <div>
          <h1 className="flex items-center gap-2 text-2xl font-bold text-slate-900 dark:text-white">
            <GitBranch className="h-6 w-6 text-brand-600" />
            Interactive Architecture Map
          </h1>
          <p className="mt-1 text-sm text-slate-600 dark:text-slate-400">
            Explore layers, file relationships, API routes, databases, and dependencies in <span className="font-semibold">{data.repo_title}</span>.
          </p>
        </div>

        <div className="rounded-lg border border-slate-200 bg-white px-3.5 py-2 font-mono text-xs text-slate-700 shadow-sm dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300">
          {data.summary_flow}
        </div>
      </div>

      <RepoSubnav repoId={id} />

      {data.is_locked && (
        <div className="mt-5">
          <ProGateBanner
            compact
            title="Basic Architecture Preview (Free Plan)"
            description="Upgrade to Pro (₹149/mo or ₹999/yr) to unlock the full file-level graph, import relationships, API route explorer, database entities, and dependency map."
          />
        </div>
      )}

      {/* Sub-tabs */}
      <div className="mt-5 flex flex-wrap items-center justify-between gap-3">
        <div className="inline-flex rounded-lg border border-slate-200 bg-white p-1 shadow-sm dark:border-slate-800 dark:bg-slate-900">
          {[
            { id: "map", label: `Graph (${data.nodes.length})`, icon: GitBranch },
            { id: "routes", label: `API Routes (${data.api_routes.length})`, icon: Globe },
            { id: "db", label: `Database (${data.db_entities.length})`, icon: Database },
            { id: "deps", label: `Dependencies (${data.dependencies.length})`, icon: Package },
          ].map((t) => {
            const Icon = t.icon;
            return (
              <button
                key={t.id}
                type="button"
                onClick={() => setActiveTab(t.id as typeof activeTab)}
                className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-semibold transition ${
                  activeTab === t.id
                    ? "bg-brand-600 text-white"
                    : "text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800"
                }`}
              >
                <Icon className="h-3.5 w-3.5" />
                {t.label}
              </button>
            );
          })}
        </div>

        {activeTab === "map" && (
          <div className="flex flex-wrap items-center gap-2">
            <div className="relative">
              <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" />
              <input
                type="text"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search node or file..."
                className="w-48 rounded-lg border border-slate-300 bg-white py-1.5 pl-8 pr-3 text-xs text-slate-900 outline-none focus:border-brand-600 dark:border-slate-700 dark:bg-slate-900 dark:text-white"
              />
            </div>

            <div className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white p-1 dark:border-slate-800 dark:bg-slate-900">
              <button
                type="button"
                onClick={() => setZoom((z) => Math.max(0.6, Number((z - 0.1).toFixed(2))))}
                aria-label="Zoom out"
                className="rounded p-1 text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800"
              >
                <ZoomOut className="h-3.5 w-3.5" />
              </button>
              <span className="min-w-[3rem] text-center text-xs font-medium text-slate-600 dark:text-slate-300">
                {Math.round(zoom * 100)}%
              </span>
              <button
                type="button"
                onClick={() => setZoom((z) => Math.min(1.5, Number((z + 0.1).toFixed(2))))}
                aria-label="Zoom in"
                className="rounded p-1 text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800"
              >
                <ZoomIn className="h-3.5 w-3.5" />
              </button>
            </div>
          </div>
        )}
      </div>

      {activeTab === "map" && (
        <>
          <div className="mt-3 flex flex-wrap gap-1.5">
            <button
              type="button"
              onClick={() => setLayerFilter("all")}
              className={`rounded-full px-3 py-1 text-xs font-semibold transition ${
                layerFilter === "all"
                  ? "bg-slate-900 text-white dark:bg-white dark:text-slate-900"
                  : "bg-slate-100 text-slate-600 hover:bg-slate-200 dark:bg-slate-800 dark:text-slate-300"
              }`}
            >
              All layers
            </button>
            {availableLayers.map((layer) => (
              <button
                key={layer}
                type="button"
                onClick={() => setLayerFilter(layer)}
                className={`rounded-full px-3 py-1 text-xs font-semibold capitalize transition ${
                  layerFilter === layer
                    ? "bg-brand-600 text-white"
                    : "bg-slate-100 text-slate-600 hover:bg-slate-200 dark:bg-slate-800 dark:text-slate-300"
                }`}
              >
                {LAYER_META[layer]?.label ?? layer}
              </button>
            ))}
          </div>

          <div className="mt-4 grid gap-4 lg:grid-cols-12">
            {/* SVG Canvas */}
            <div className="overflow-auto rounded-2xl border border-slate-200 bg-white p-4 shadow-sm dark:border-slate-800 dark:bg-slate-900 lg:col-span-8">
              {positionedNodes.length === 0 ? (
                <div className="py-16 text-center text-sm text-slate-500">
                  No nodes match your current filter.
                </div>
              ) : (
                <svg
                  width={canvasWidth * zoom}
                  height={canvasHeight * zoom}
                  viewBox={`0 0 ${canvasWidth} ${canvasHeight}`}
                  className="mx-auto block select-none"
                >
                  <defs>
                    <marker id="arrow" markerWidth="8" markerHeight="8" refX="7" refY="3.5" orient="auto">
                      <polygon points="0 0, 8 3.5, 0 7" fill="#94a3b8" />
                    </marker>
                  </defs>

                  {/* Edges */}
                  {visibleEdges.map((edge) => {
                    const isHighlighted =
                      selectedNode && (edge.source === selectedNode.id || edge.target === selectedNode.id);
                    const mx = (edge.x1 + edge.x2) / 2;
                    return (
                      <path
                        key={edge.id}
                        d={`M ${edge.x1} ${edge.y1} C ${mx} ${edge.y1}, ${mx} ${edge.y2}, ${edge.x2} ${edge.y2}`}
                        fill="none"
                        stroke={isHighlighted ? "#4f46e5" : "#cbd5e1"}
                        strokeWidth={isHighlighted ? 2.4 : 1.4}
                        strokeOpacity={isHighlighted ? 0.95 : 0.65}
                        markerEnd="url(#arrow)"
                      />
                    );
                  })}

                  {/* Nodes */}
                  {positionedNodes.map((node) => {
                    const meta = LAYER_META[node.layer] ?? LAYER_META.module;
                    const isSelected = selectedNode?.id === node.id;
                    return (
                      <g
                        key={node.id}
                        transform={`translate(${node.x}, ${node.y})`}
                        onClick={() => setSelectedNode(node)}
                        className="cursor-pointer"
                      >
                        <rect
                          width={nodeW}
                          height={nodeH}
                          rx={10}
                          fill={meta.bg}
                          stroke={isSelected ? "#4f46e5" : meta.stroke}
                          strokeWidth={isSelected ? 2.5 : 1.3}
                        />
                        <text
                          x={10}
                          y={19}
                          fill={meta.stroke}
                          fontSize={9}
                          fontWeight={700}
                        >
                          {(meta.label ?? node.layer).toUpperCase()}
                        </text>
                        <text
                          x={10}
                          y={37}
                          fill="#0f172a"
                          fontSize={12}
                          fontWeight={600}
                        >
                          {node.label.length > 21 ? `${node.label.slice(0, 19)}…` : node.label}
                        </text>
                        {node.lines > 0 && (
                          <text x={nodeW - 10} y={19} textAnchor="end" fill="#64748b" fontSize={9}>
                            {node.lines}L
                          </text>
                        )}
                      </g>
                    );
                  })}
                </svg>
              )}
            </div>

            {/* Inspector */}
            <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900 lg:col-span-4">
              {selectedNode ? (
                <div className="space-y-4">
                  <div>
                    <span className={`inline-block rounded-full px-2.5 py-0.5 text-[11px] font-semibold capitalize ${LAYER_META[selectedNode.layer]?.badge ?? ""}`}>
                      {LAYER_META[selectedNode.layer]?.label ?? selectedNode.layer}
                    </span>
                    <h2 className="mt-2 break-words text-lg font-bold text-slate-900 dark:text-white">
                      {selectedNode.label}
                    </h2>
                    {selectedNode.path && (
                      <p className="mt-1 flex items-center gap-1 break-all font-mono text-xs text-slate-500 dark:text-slate-400">
                        <FileCode2 className="h-3.5 w-3.5 shrink-0" />
                        {selectedNode.path}
                      </p>
                    )}
                    <p className="mt-2 text-sm text-slate-600 dark:text-slate-300">{selectedNode.description}</p>
                  </div>

                  {selectedNode.features.length > 0 && (
                    <div>
                      <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">Features</p>
                      <div className="mt-1.5 flex flex-wrap gap-1.5">
                        {selectedNode.features.map((f) => (
                          <span key={f} className="rounded-md bg-brand-50 px-2 py-0.5 text-xs font-medium text-brand-700 dark:bg-brand-600/20 dark:text-indigo-300">
                            {f}
                          </span>
                        ))}
                      </div>
                    </div>
                  )}

                  {selectedNode.symbols.length > 0 && (
                    <div>
                      <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">Symbols / Models</p>
                      <div className="mt-1.5 flex flex-wrap gap-1.5">
                        {selectedNode.symbols.map((sym) => (
                          <span key={sym} className="rounded-md bg-slate-100 px-2 py-0.5 font-mono text-xs text-slate-700 dark:bg-slate-800 dark:text-slate-300">
                            {sym}
                          </span>
                        ))}
                      </div>
                    </div>
                  )}

                  {selectedNode.routes.length > 0 && (
                    <div>
                      <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">Routes Exposed</p>
                      <ul className="mt-1.5 space-y-1 font-mono text-xs text-cyan-700 dark:text-cyan-300">
                        {selectedNode.routes.map((rt) => (
                          <li key={rt} className="rounded bg-cyan-50 px-2 py-1 dark:bg-cyan-950/40">{rt}</li>
                        ))}
                      </ul>
                    </div>
                  )}

                  {selectedNode.imports.length > 0 && (
                    <div>
                      <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">Imports ({selectedNode.imports.length})</p>
                      <ul className="mt-1.5 max-h-32 space-y-1 overflow-auto font-mono text-xs text-slate-600 dark:text-slate-300">
                        {selectedNode.imports.map((imp) => (
                          <li key={imp}>→ {imp}</li>
                        ))}
                      </ul>
                    </div>
                  )}

                  {selectedNode.imported_by.length > 0 && (
                    <div>
                      <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">Imported By ({selectedNode.imported_by.length})</p>
                      <ul className="mt-1.5 max-h-32 space-y-1 overflow-auto font-mono text-xs text-slate-600 dark:text-slate-300">
                        {selectedNode.imported_by.map((imp) => (
                          <li key={imp}>← {imp}</li>
                        ))}
                      </ul>
                    </div>
                  )}
                </div>
              ) : (
                <p className="text-sm text-slate-500">Click any node in the architecture graph to inspect details.</p>
              )}
            </div>
          </div>
        </>
      )}

      {activeTab === "routes" && (
        <div className="mt-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
          {data.is_locked ? (
            <ProGateBanner title="Unlock API Route Explorer" description="Upgrade to Pro to view every extracted HTTP endpoint mapped to its handler file." />
          ) : data.api_routes.length === 0 ? (
            <p className="py-8 text-center text-sm text-slate-500">No explicit HTTP routes were extracted from this repository.</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="border-b border-slate-200 text-xs uppercase text-slate-500 dark:border-slate-800">
                  <tr>
                    <th className="py-2 pr-4">Method</th>
                    <th className="py-2 pr-4">Path</th>
                    <th className="py-2">File</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                  {data.api_routes.map((r, i) => (
                    <tr key={`${r.method}-${r.path}-${i}`}>
                      <td className="py-2.5 pr-4">
                        <span className="rounded bg-brand-50 px-2 py-0.5 font-mono text-xs font-bold text-brand-700 dark:bg-brand-600/20 dark:text-indigo-300">
                          {r.method}
                        </span>
                      </td>
                      <td className="py-2.5 pr-4 font-mono text-xs text-slate-800 dark:text-slate-200">{r.path}</td>
                      <td className="py-2.5 font-mono text-xs text-slate-500 dark:text-slate-400">{r.file}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {activeTab === "db" && (
        <div className="mt-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
          {data.is_locked ? (
            <ProGateBanner title="Unlock Database Schema Explorer" description="Upgrade to Pro to inspect detected ORM tables, models, and schema definitions." />
          ) : data.db_entities.length === 0 ? (
            <p className="py-8 text-center text-sm text-slate-500">No explicit SQL/ORM database models were detected in this snapshot.</p>
          ) : (
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
              {data.db_entities.map((e) => (
                <div key={`${e.name}-${e.file}`} className="rounded-xl border border-slate-200 bg-slate-50 p-4 dark:border-slate-800 dark:bg-slate-950">
                  <div className="flex items-center gap-2 font-semibold text-emerald-700 dark:text-emerald-400">
                    <Database className="h-4 w-4" />
                    <span>{e.name}</span>
                  </div>
                  <p className="mt-1 font-mono text-xs text-slate-500 dark:text-slate-400">{e.file}</p>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {activeTab === "deps" && (
        <div className="mt-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
          {data.is_locked ? (
            <ProGateBanner title="Unlock Dependency Map" description="Upgrade to Pro to inspect every package and runtime dependency detected in this repo." />
          ) : data.dependencies.length === 0 ? (
            <p className="py-8 text-center text-sm text-slate-500">No dependency manifests were found in this repository snapshot.</p>
          ) : (
            <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-3">
              {data.dependencies.map((d, i) => (
                <div key={`${d.name}-${i}`} className="flex items-center justify-between rounded-lg border border-slate-200 px-3.5 py-2.5 dark:border-slate-800">
                  <div>
                    <p className="text-sm font-semibold text-slate-900 dark:text-white">{d.name}</p>
                    <p className="text-xs text-slate-500">{d.ecosystem} · {d.kind}</p>
                  </div>
                  <span className="rounded bg-slate-100 px-2 py-0.5 font-mono text-xs text-slate-700 dark:bg-slate-800 dark:text-slate-300">
                    {d.version}
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
