import { Card } from "@/components/ui/card";
import { ErrorNote } from "@/components/ui/status-badge";
import { displayDate, type AdvisoryProvenance } from "@/lib/vulnerabilities";

const labels = {
  cisa_kev: "CISA KEV",
  first_epss: "FIRST EPSS",
};

const freshnessClass = {
  fresh: "bg-emerald-50 text-emerald-800",
  stale: "bg-amber-50 text-amber-900",
  unavailable: "bg-slate-100 text-slate-600",
};

function publisherLink(source: AdvisoryProvenance) {
  // Display subscriber provenance as text and link only to the known publisher.
  return source.source === "cisa_kev"
    ? "https://github.com/cisagov/kev-data"
    : "https://www.first.org/epss/data.html";
}

export function AdvisorySources({
  sources,
  error,
  loading,
}: {
  sources: AdvisoryProvenance[];
  error?: string;
  loading: boolean;
}) {
  return (
    <section aria-label="Advisory sources">
      {error && <ErrorNote message={error} />}
      {loading && <p role="status" className="text-sm text-slate-600">Loading advisory sources…</p>}
      {sources.length > 0 && (
        <div className="grid gap-3 sm:grid-cols-2">
          {sources.map((source) => (
            <Card key={source.source} className="p-4">
              <div className="flex items-center justify-between gap-2">
                <a href={publisherLink(source)} className="text-sm font-semibold text-brand underline">
                  {labels[source.source]}
                </a>
                <span className={`rounded px-2 py-0.5 text-xs font-medium capitalize ${freshnessClass[source.freshness]}`}>
                  {source.freshness}
                </span>
              </div>
              <dl className="mt-2 space-y-1 text-xs text-slate-600">
                <div className="flex justify-between gap-2">
                  <dt>Published</dt>
                  <dd>{source.published_at ? displayDate(source.published_at) : "—"}</dd>
                </div>
                <div className="flex justify-between gap-2">
                  <dt>Fetched</dt>
                  <dd>{source.fetched_at ? displayDate(source.fetched_at) : "—"}</dd>
                </div>
                {source.version && (
                  <div className="flex justify-between gap-2">
                    <dt>Version</dt>
                    <dd>{source.version}</dd>
                  </div>
                )}
              </dl>
              {source.sha256 && (
                <details className="mt-2 text-xs text-slate-600">
                  <summary className="cursor-pointer font-medium">Snapshot provenance</summary>
                  <dl className="mt-1 space-y-1 break-all">
                    <div><dt className="font-medium">Download URL</dt><dd>{source.url}</dd></div>
                    <div><dt className="font-medium">SHA-256</dt><dd className="font-mono">{source.sha256}</dd></div>
                  </dl>
                </details>
              )}
            </Card>
          ))}
        </div>
      )}
    </section>
  );
}
