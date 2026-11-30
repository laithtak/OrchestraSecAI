"use client";

import { useState, type FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label, Notice, Pagination, Select } from "@/components/grc/ui";
import { useGrcQuery } from "@/hooks/useGrcQuery";
import {
  grcError, listPath, writeGrc,
  type Assessment, type Control, type Framework, type FrameworkVersion, type Page,
} from "@/lib/grc";
import type { GrcMessages } from "@/lib/grc-messages";

export function FrameworkLibrary({
  canCreate,
  text,
  onCreated,
}: {
  canCreate: boolean;
  text: GrcMessages;
  onCreated: (assessment: Assessment) => void;
}) {
  const [offset, setOffset] = useState(0);
  const [framework, setFramework] = useState<Framework | null>(null);
  const query = useGrcQuery<Page<Framework>>(listPath("/frameworks", offset));
  const frameworks = query.data?.items ?? [];
  const options = framework && !frameworks.some((item) => item.id === framework.id)
    ? [framework, ...frameworks] : frameworks;

  return (
    <Card className="space-y-4">
      <h2 className="text-lg font-semibold">{text.frameworks}</h2>
      {query.error ? <Notice error>{grcError(query.error, text)}</Notice> : null}
      {query.loading && <Notice>{text.loading}</Notice>}
      {query.data && options.length === 0 && <Notice>{text.noFrameworks}</Notice>}
      {options.length > 0 && (
        <Label>
          <span>{text.framework}</span>
          <Select
            value={framework?.id ?? ""}
            onChange={(event) => {
              setFramework(options.find((item) => item.id === event.target.value) ?? null);
            }}
          >
            <option value="">{text.selectFramework}</option>
            {options.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
          </Select>
        </Label>
      )}
      {query.data && (
        <Pagination offset={offset} limit={query.data.limit} text={text}
          hasMore={offset + query.data.limit < query.data.total} onChange={setOffset} />
      )}
      {framework && (
        <FrameworkVersions key={framework.id} framework={framework} canCreate={canCreate}
          text={text} onCreated={onCreated} />
      )}
    </Card>
  );
}

function FrameworkVersions({
  framework,
  canCreate,
  text,
  onCreated,
}: {
  framework: Framework;
  canCreate: boolean;
  text: GrcMessages;
  onCreated: (assessment: Assessment) => void;
}) {
  const [offset, setOffset] = useState(0);
  const [version, setVersion] = useState<FrameworkVersion | null>(null);
  const query = useGrcQuery<Page<FrameworkVersion>>(listPath(`/frameworks/${framework.id}/versions`, offset));
  const versions = query.data?.items ?? [];
  const options = version && !versions.some((item) => item.id === version.id)
    ? [version, ...versions] : versions;

  return (
    <div className="space-y-4">
      {framework.synthetic && <Notice>{text.syntheticNotice}</Notice>}
      {query.error ? <Notice error>{grcError(query.error, text)}</Notice> : null}
      {query.loading && <Notice>{text.loading}</Notice>}
      {query.data && options.length === 0 && <Notice>{text.noVersions}</Notice>}
      {options.length > 0 && (
        <Label>
          <span>{text.frameworkVersion}</span>
          <Select value={version?.id ?? ""} onChange={(event) => {
            setVersion(options.find((item) => item.id === event.target.value) ?? null);
          }}>
            <option value="">{text.selectVersion}</option>
            {options.map((item) => <option key={item.id} value={item.id}>{item.version}</option>)}
          </Select>
        </Label>
      )}
      {query.data && (
        <Pagination offset={offset} limit={query.data.limit} text={text}
          hasMore={offset + query.data.limit < query.data.total} onChange={setOffset} />
      )}
      {version && (
        <div key={version.id} className="space-y-4">
          <p className="break-words text-sm text-slate-600">{text.frameworkSource} · {version.source}</p>
          <FrameworkControls versionId={version.id} text={text} />
          {canCreate && <AssessmentForm versionId={version.id} text={text} onCreated={onCreated} />}
        </div>
      )}
    </div>
  );
}

function FrameworkControls({ versionId, text }: { versionId: string; text: GrcMessages }) {
  const [offset, setOffset] = useState(0);
  const query = useGrcQuery<Page<Control>>(listPath(`/versions/${versionId}/controls`, offset));

  return (
    <details className="rounded-md border px-3 py-2">
      <summary className="cursor-pointer text-sm font-medium">
        {text.controls}{query.data ? ` (${query.data.total})` : ""}
      </summary>
      <div className="mt-3 space-y-2">
        {query.loading && <Notice>{text.loading}</Notice>}
        {query.error ? <Notice error>{grcError(query.error, text)}</Notice> : null}
        {query.data?.total === 0 && <Notice>{text.controlsEmpty}</Notice>}
        {query.data && (
          <>
            <ul className="space-y-3">
              {query.data.items.map((control) => (
                <li key={control.id} className="break-words">
                  <p className="text-sm font-medium"><bdi>{control.code}</bdi> · {control.title}</p>
                  <p className="text-sm text-slate-600">{control.description}</p>
                </li>
              ))}
            </ul>
            <Pagination offset={offset} limit={query.data.limit} text={text}
              hasMore={offset + query.data.limit < query.data.total} onChange={setOffset} />
          </>
        )}
      </div>
    </details>
  );
}

function AssessmentForm({
  versionId,
  text,
  onCreated,
}: {
  versionId: string;
  text: GrcMessages;
  onCreated: (assessment: Assessment) => void;
}) {
  const [title, setTitle] = useState("");
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<unknown>(null);

  async function create(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setPending(true);
    setError(null);
    try {
      const assessment = await writeGrc<Assessment>("/assessments", {
        version_id: versionId, title: title.trim(),
      });
      setTitle("");
      onCreated(assessment);
    } catch (failure) {
      setError(failure);
    } finally {
      setPending(false);
    }
  }

  return (
    <form onSubmit={create} className="space-y-3">
      <Label>
        <span>{text.assessmentTitle}</span>
        <Input required maxLength={200} value={title} onChange={(event) => setTitle(event.target.value)} />
      </Label>
      {error ? <Notice error>{grcError(error, text)}</Notice> : null}
      <Button type="submit" disabled={pending || !title.trim()}>
        {pending ? text.saving : text.createAssessment}
      </Button>
    </form>
  );
}
