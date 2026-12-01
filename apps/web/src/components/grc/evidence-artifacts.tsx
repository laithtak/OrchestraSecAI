"use client";

import { useRef, useState, type FormEvent } from "react";
import { LabeledSelect, Label, Notice, Pagination } from "@/components/grc/ui";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { useGrcQuery } from "@/hooks/useGrcQuery";
import { grcError, type Page } from "@/lib/grc";
import {
  artifactClassifications, downloadArtifact, listArtifactsPath, uploadArtifact,
  type ArtifactClassification, type ArtifactPreview, type ArtifactStatus, type EvidenceArtifact,
} from "@/lib/grc-artifacts";
import type { GrcLocale, GrcMessages } from "@/lib/grc-messages";

const acceptedTypes = ".pdf,.docx,.txt,.csv,.json";
const maximumBytes = 50 * 1024 * 1024;

const statusStyle: Record<ArtifactStatus, string> = {
  quarantined: "bg-amber-50 text-amber-900",
  processing: "bg-blue-50 text-blue-900",
  ready: "bg-green-50 text-green-900",
  rejected: "bg-red-50 text-red-900",
  failed: "bg-red-50 text-red-900",
  purging: "bg-amber-50 text-amber-900",
  purged: "bg-slate-100 text-slate-700",
};

export function EvidenceArtifacts({
  path, evidenceId, currentRevisionId, canWrite, text, locale, onChanged,
}: {
  path: string;
  evidenceId: string;
  currentRevisionId: string;
  canWrite: boolean;
  text: GrcMessages;
  locale: GrcLocale;
  onChanged: () => void;
}) {
  const [offset, setOffset] = useState(0);
  const [revision, setRevision] = useState(0);
  const query = useGrcQuery<Page<EvidenceArtifact>>(listArtifactsPath(path, evidenceId, offset), revision);

  function refresh() {
    setRevision((value) => value + 1);
  }

  return (
    <div className="mt-3 space-y-3">
      {canWrite && (
        <ArtifactUpload path={path} evidenceId={evidenceId} text={text} onUploaded={() => {
          setOffset(0);
          refresh();
          onChanged();
        }} />
      )}
      {query.error ? <Notice error>{grcError(query.error, text)}</Notice> : null}
      {query.loading && <Notice>{text.loading}</Notice>}
      {query.data?.total === 0 && <Notice>{text.noArtifacts}</Notice>}
      {query.data && (
        <ul aria-label={text.artifacts} className="divide-y divide-slate-200">
          {query.data.items.map((artifact) => (
            <ArtifactItem key={artifact.id} artifact={artifact} path={path}
              current={artifact.evidence_revision_id === currentRevisionId} text={text} locale={locale} />
          ))}
        </ul>
      )}
      <Button type="button" size="sm" variant="outline" disabled={query.loading} onClick={refresh}>
        {text.refreshArtifacts}
      </Button>
      {query.data && (
        <Pagination offset={offset} limit={query.data.limit} text={text}
          hasMore={offset + query.data.limit < query.data.total} onChange={setOffset} />
      )}
    </div>
  );
}

function ArtifactUpload({
  path, evidenceId, onUploaded, text,
}: {
  path: string;
  evidenceId: string;
  onUploaded: () => void;
  text: GrcMessages;
}) {
  const [file, setFile] = useState<File | null>(null);
  const [classification, setClassification] = useState<ArtifactClassification>("confidential");
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const invalid = !!file && (!file.size || file.size > maximumBytes);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!file || invalid || pending) return;

    setPending(true);
    setError(null);
    try {
      await uploadArtifact(path, evidenceId, file, classification);
      setFile(null);
      if (inputRef.current) inputRef.current.value = "";
      onUploaded();
    } catch (failure) {
      setError(failure);
    } finally {
      setPending(false);
    }
  }

  return (
    <form onSubmit={submit} className="space-y-3 rounded-md bg-slate-50 p-3">
      <div className="grid gap-3 sm:grid-cols-2">
        <Label>
          <span>{text.artifactFile}</span>
          <Input ref={inputRef} type="file" accept={acceptedTypes} disabled={pending} required
            className="h-auto text-sm file:me-2" onChange={(event) => {
              setFile(event.currentTarget.files?.[0] ?? null);
              setError(null);
            }} />
        </Label>
        <LabeledSelect label={text.artifactClassification} value={classification} disabled={pending}
          onChange={(event) => {
            const selected = artifactClassifications.find((value) => value === event.target.value);
            if (selected) setClassification(selected);
          }}>
          {artifactClassifications.map((value) => (
            <option key={value} value={value}>{text[value]}</option>
          ))}
        </LabeledSelect>
      </div>
      <p className="text-xs text-slate-700">{text.artifactFormats}</p>
      {invalid && <Notice error>{text.artifactSizeInvalid}</Notice>}
      {error ? <Notice error>{grcError(error, text)}</Notice> : null}
      <Button type="submit" disabled={pending || invalid || !file}>
        {pending ? text.uploadingArtifact : text.uploadArtifact}
      </Button>
    </form>
  );
}

function ArtifactItem({
  artifact, path, current, text, locale,
}: {
  artifact: EvidenceArtifact;
  path: string;
  current: boolean;
  text: GrcMessages;
  locale: GrcLocale;
}) {
  const [showPreview, setShowPreview] = useState(false);
  const [downloading, setDownloading] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const ready = artifact.status === "ready" && current;
  const date = new Date(artifact.created_at).toLocaleString(locale);
  const size = new Intl.NumberFormat(locale, { style: "unit", unit: "byte" }).format(artifact.size_bytes);

  async function download() {
    setDownloading(true);
    setError(null);
    try {
      await downloadArtifact(path, artifact);
    } catch (failure) {
      setError(failure);
    } finally {
      setDownloading(false);
    }
  }

  return (
    <li className="space-y-2 py-3 first:pt-0">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <p className="min-w-0 break-words font-medium"><bdi>{artifact.filename}</bdi></p>
        <span className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${statusStyle[artifact.status]}`}>
          {text[artifact.status]}
        </span>
      </div>
      <p className="text-xs text-slate-600">
        {text[artifact.classification]} · {size} · <time dateTime={artifact.created_at}>{date}</time>
      </p>
      {current && <p className="text-xs font-medium text-slate-700">{text.currentEvidenceRevision}</p>}
      <details>
        <summary className="cursor-pointer text-xs font-medium">{text.artifactIntegrity}</summary>
        <dl className="mt-2 space-y-1 text-xs text-slate-600">
          <div>
            <dt className="font-medium">SHA-256</dt>
            <dd className="break-all font-mono"><bdi>{artifact.sha256}</bdi></dd>
          </div>
          <div>
            <dt className="font-medium">{text.revision}</dt>
            <dd className="break-all font-mono"><bdi>{artifact.evidence_revision_id}</bdi></dd>
          </div>
        </dl>
      </details>
      {ready && (
        <div className="flex flex-wrap gap-2">
          <Button type="button" size="sm" variant="outline" aria-expanded={showPreview}
            onClick={() => setShowPreview((value) => !value)}>
            {showPreview ? text.hideArtifactPreview : text.artifactPreview}
          </Button>
          <Button type="button" size="sm" variant="outline" disabled={downloading} onClick={() => void download()}>
            {downloading ? text.loading : text.downloadArtifact}
          </Button>
        </div>
      )}
      {error ? <Notice error>{grcError(error, text)}</Notice> : null}
      {ready && showPreview && (
        <ArtifactTextPreview path={`${path}/artifacts/${artifact.id}/preview`} text={text} />
      )}
    </li>
  );
}

function ArtifactTextPreview({ path, text }: { path: string; text: GrcMessages }) {
  const query = useGrcQuery<ArtifactPreview>(path);
  if (query.error) return <Notice error>{grcError(query.error, text)}</Notice>;
  if (!query.data) return <Notice>{text.loading}</Notice>;
  return (
    <section aria-label={text.artifactPreview} className="space-y-2">
      {query.data.truncated && <Notice>{text.truncatedArtifactPreview}</Notice>}
      {query.data.text ? (
        <pre dir="auto"
          className="max-h-64 overflow-auto whitespace-pre-wrap break-words rounded-md border border-slate-200 bg-slate-50 p-3 text-xs">
          {query.data.text}
        </pre>
      ) : <Notice>{text.emptyArtifactPreview}</Notice>}
    </section>
  );
}
