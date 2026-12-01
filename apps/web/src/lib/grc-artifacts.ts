import { api, downloadFile } from "@/lib/api";
import { listPath } from "@/lib/grc";

export const artifactClassifications = ["internal", "confidential", "restricted"] as const;
export type ArtifactClassification = (typeof artifactClassifications)[number];
export type ArtifactStatus = "quarantined" | "processing" | "ready" | "rejected" | "failed" | "purging" | "purged";

export interface EvidenceArtifact {
  id: string;
  evidence_id: string;
  evidence_revision_id: string;
  filename: string;
  media_type: string;
  size_bytes: number;
  sha256: string;
  classification: ArtifactClassification;
  status: ArtifactStatus;
  created_at: string;
}

export interface ArtifactPreview {
  text: string;
  truncated: boolean;
}

export function listArtifactsPath(assessment: string, evidenceId: string, offset: number) {
  return listPath(`${assessment}/evidence/${evidenceId}/artifacts`, offset);
}

export async function uploadArtifact(
  assessment: string,
  evidenceId: string,
  file: File,
  classification: ArtifactClassification,
) {
  const query = new URLSearchParams({ filename: file.name, classification });
  return api<EvidenceArtifact>(`/grc${assessment}/evidence/${evidenceId}/artifacts?${query}`, {
    method: "POST",
    headers: { "Content-Type": file.type || "application/octet-stream" },
    body: file,
  });
}

export function downloadArtifact(assessment: string, artifact: EvidenceArtifact) {
  return downloadFile(`/grc${assessment}/artifacts/${artifact.id}/download`, artifact.filename);
}
