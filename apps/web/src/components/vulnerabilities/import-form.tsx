"use client";

import { useRef, useState, type FormEvent } from "react";
import { Upload } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { ErrorNote } from "@/components/ui/status-badge";
import { describeError } from "@/lib/api";
import { maxReportBytes, uploadReport, type ImportReceipt } from "@/lib/vulnerabilities";

export function ImportForm({
  targetId,
  onUploaded,
}: {
  targetId: string;
  onUploaded: (receipt: ImportReceipt) => void;
}) {
  const fileInput = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState<File | null>(null);
  const [source, setSource] = useState("");
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!file || pending) return;
    if (!/\.(csv|json)$/i.test(file.name)) {
      setError("Choose a CSV or JSON report.");
      return;
    }
    if (file.size > maxReportBytes || file.size === 0) {
      setError("Choose a report between 1 byte and 256 KiB.");
      return;
    }

    setPending(true);
    setError("");
    try {
      const receipt = await uploadReport(targetId, source, file);
      if (fileInput.current) fileInput.current.value = "";
      setFile(null);
      onUploaded(receipt);
    } catch (failure) {
      setError(describeError(failure));
    } finally {
      setPending(false);
    }
  }

  return (
    <Card className="p-4 sm:p-5">
      <h2 className="font-semibold">Import report</h2>
      <form onSubmit={submit} className="mt-3 space-y-3">
        <label className="block text-sm font-medium">
          Report source
          <Input
            className="mt-1"
            autoComplete="off"
            spellCheck={false}
            name="source"
            placeholder="scanner-name"
            value={source}
            onChange={(event) => setSource(event.target.value)}
            pattern="[a-z0-9][a-z0-9_.\-]*"
            maxLength={64}
            required
          />
        </label>
        <label className="block text-sm font-medium">
          CSV or JSON file
          <input
            className="mt-1 block w-full min-w-0 rounded-md border border-slate-300 bg-white p-1.5 text-sm file:me-2 file:rounded file:border-0 file:bg-slate-100 file:px-2 file:py-1 file:text-slate-800"
            ref={fileInput}
            type="file"
            accept=".csv,.json,text/csv,application/json"
            onChange={(event) => {
              setFile(event.target.files?.[0] ?? null);
              setError("");
            }}
            required
          />
        </label>
        <ErrorNote message={error} />
        <Button type="submit" disabled={pending || !file || !source} className="w-full gap-2">
          <Upload size={16} aria-hidden="true" />
          {pending ? "Importing…" : "Import report"}
        </Button>
      </form>
      <details className="mt-3 text-xs text-slate-600">
        <summary className="cursor-pointer font-medium">File requirements</summary>
        <p className="mt-1.5">
          Use UTF-8 with up to 500 rows and 256 KiB. Include <code>external_id</code>,{" "}
          <code>title</code>, and <code>severity</code> for each finding. CVE and description are optional.
        </p>
        <p className="mt-1.5">Use a lowercase source identifier and remove secrets before uploading.</p>
      </details>
    </Card>
  );
}
