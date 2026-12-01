import { api } from "@/lib/api";

export type Role = "owner" | "admin" | "analyst" | "viewer";

export interface VulnerabilityAsset {
  id: string;
  base_url: string;
  verification_status: string;
}

export interface ImportReceipt {
  id: string;
  target_id: string;
  source: string;
  format: "csv" | "json";
  sha256: string;
  uploaded_by: string;
  finding_count: number;
  new_finding_count: number;
  created_at: string;
}

export type Severity = "critical" | "high" | "medium" | "low" | "info" | "unknown";

export interface ImportedObservation {
  finding_id: string;
  external_id: string;
  title: string;
  severity: Severity;
  cve: string | null;
  description: string;
  cvss_score?: number | null;
}

export interface AdvisoryProvenance {
  source: "cisa_kev" | "first_epss";
  freshness: "fresh" | "stale" | "unavailable";
  url: string;
  version: string | null;
  published_at: string | null;
  fetched_at: string | null;
  sha256: string | null;
}

export interface FindingAdvisory {
  finding_id: string;
  kev_listed: boolean | null;
  epss_score: number | null;
  epss_percentile: number | null;
  next_action:
    | "prioritize_remediation"
    | "review_exploitation_likelihood"
    | "assess_with_local_context";
}

export interface AdvisoryReport {
  sources: AdvisoryProvenance[];
  findings: FindingAdvisory[];
}

export const pageSize = 20;
export const maxReportBytes = 256 * 1024;

export function assetImportPath(targetId: string) {
  return `/vulnerability-imports/targets/${targetId}`;
}

export function importedReportPath(importId: string) {
  return `/vulnerability-imports/${importId}`;
}

export function importPage(path: string, offset: number) {
  return `${path}?offset=${offset}&limit=${pageSize + 1}`;
}

export function uploadReport(targetId: string, source: string, report: File) {
  const mediaType = report.name.toLowerCase().endsWith(".csv") ? "text/csv" : "application/json";
  const params = new URLSearchParams({ source });
  return api<ImportReceipt>(`${assetImportPath(targetId)}?${params}`, {
    method: "POST",
    headers: { "Content-Type": mediaType },
    body: report,
  });
}

export function displayDate(value: string) {
  return new Date(value).toLocaleString();
}
