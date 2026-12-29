import { api, ApiError } from "@/lib/api";
import type { GrcMessages } from "@/lib/grc-messages";

export type Permission =
  | "grc:risks:read"
  | "grc:risks:write"
  | "grc:frameworks:read"
  | "grc:assessments:read"
  | "grc:assessments:create"
  | "grc:evidence:write"
  | "grc:conclusions:write"
  | "grc:reviews:write"
  | "grc:conclusions:approve"
  | "grc:remediation:write"
  | "grc:audit:read";

export const proposedStatuses = [
  "compliant",
  "partially_compliant",
  "non_compliant",
  "not_applicable",
] as const;
export type ProposedStatus = (typeof proposedStatuses)[number];
export type EffectiveStatus = ProposedStatus | "not_assessed" | "insufficient_evidence";

export interface Page<T> {
  items: T[];
  offset: number;
  limit: number;
  total: number;
}

export interface Framework {
  id: string;
  key: string;
  name: string;
  synthetic: boolean;
}

export interface FrameworkVersion {
  id: string;
  framework_id: string;
  version: string;
  source: string;
  published_at: string;
}

export interface Control {
  id: string;
  version_id: string;
  code: string;
  title: string;
  description: string;
}

export interface Assessment {
  id: string;
  version_id: string;
  title: string;
  created_by: string;
  created_at: string;
  framework_name: string;
  framework_version: string;
  synthetic: boolean;
}

export interface Readiness {
  applicable: number;
  excluded: number;
  validated: number;
  readiness_percent: number | null;
  coverage_percent: number | null;
  synthetic: boolean;
}

export interface Review {
  id: string;
  decision: "approve" | "reject";
  rationale: string;
  reviewed_by: string;
  reviewed_at: string;
}

export interface Conclusion {
  id: string;
  control_id: string;
  revision: number;
  status: ProposedStatus;
  rationale: string;
  submitted_by: string;
  submitted_at: string;
  evidence_revision_ids: string[];
  review: Review | null;
}

export interface AssessedControl extends Control {
  effective_status: EffectiveStatus;
  conclusion: Conclusion | null;
}

export interface EvidenceRevision {
  id: string;
  revision: number;
  source: string;
  description: string;
  registered_at: string;
  expires_at: string;
}

export interface Evidence {
  id: string;
  title: string;
  created_by: string;
  created_at: string;
  current_revision: EvidenceRevision;
}

export interface Remediation {
  id: string;
  control_id: string;
  title: string;
  status: "open" | "done";
  created_by: string;
  created_at: string;
}

export function listPath(path: string, offset: number, limit = 10) {
  return `${path}?offset=${offset}&limit=${limit}`;
}

export function assessmentPath(id: string) {
  return `/assessments/${id}`;
}

export function grc<T>(path: string) {
  return api<T>(`/grc${path}`);
}

export function writeGrc<T>(path: string, body: object, method: "POST" | "PATCH" = "POST") {
  return api<T>(`/grc${path}`, { method, body: JSON.stringify(body) });
}

export function grcError(error: unknown, text: GrcMessages) {
  if (error instanceof ApiError) {
    if (error.status === 0) return text.disconnected;
    if (error.status === 403) return text.accessDenied;
    if (error.status === 404) return text.notFound;
    return error.message;
  }
  return text.unexpectedError;
}
