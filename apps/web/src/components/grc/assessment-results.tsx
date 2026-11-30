"use client";

import { useState } from "react";
import { Card } from "@/components/ui/card";
import { Notice, Pagination } from "@/components/grc/ui";
import { useGrcQuery } from "@/hooks/useGrcQuery";
import { grcError, listPath, type AssessedControl, type Page, type Readiness } from "@/lib/grc";
import type { GrcLocale, GrcMessages } from "@/lib/grc-messages";

export function AssessmentResults({
  path, revision, locale, text,
}: {
  path: string;
  revision: number;
  locale: GrcLocale;
  text: GrcMessages;
}) {
  const query = useGrcQuery<Readiness>(`${path}/readiness`, revision);
  const metric = new Intl.NumberFormat(locale, { style: "percent", maximumFractionDigits: 1 });
  const score = (percent: number | null) => percent === null ? text.noScore : metric.format(percent / 100);
  const counts = new Intl.NumberFormat(locale);

  return (
    <>
      <div aria-label={text.readiness} className="space-y-3">
        {query.loading && <Notice>{text.loading}</Notice>}
        {query.error ? <Notice error>{grcError(query.error, text)}</Notice> : null}
        {query.data && (
          <dl className="grid gap-3 sm:grid-cols-2">
            <Card className="p-4 sm:p-5">
              <dt className="text-sm font-medium text-slate-600">{text.readiness}</dt>
              <dd className="mt-2 text-2xl font-semibold">{score(query.data.readiness_percent)}</dd>
              <dd className="mt-2 text-xs text-slate-600">
                {text.applicable} · {counts.format(query.data.applicable)}
                {" / "}{text.excluded} · {counts.format(query.data.excluded)}
              </dd>
            </Card>
            <Card className="p-4 sm:p-5">
              <dt className="text-sm font-medium text-slate-600">{text.coverage}</dt>
              <dd className="mt-2 text-2xl font-semibold">{score(query.data.coverage_percent)}</dd>
              <dd className="mt-2 text-xs text-slate-600">{text.validated} · {counts.format(query.data.validated)}</dd>
            </Card>
          </dl>
        )}
      </div>
      <ComplianceGaps path={path} revision={revision} text={text} />
    </>
  );
}

function ComplianceGaps({ path, revision, text }: { path: string; revision: number; text: GrcMessages }) {
  const [offset, setOffset] = useState(0);
  const query = useGrcQuery<Page<AssessedControl>>(listPath(`${path}/gaps`, offset), revision);

  return (
    <Card className="space-y-4">
      <h3 className="text-lg font-semibold">{text.gaps}</h3>
      {query.loading && <Notice>{text.loading}</Notice>}
      {query.error ? <Notice error>{grcError(query.error, text)}</Notice> : null}
      {query.data?.total === 0 && <Notice>{text.noGaps}</Notice>}
      {query.data && (
        <>
          {query.data.items.length > 0 && (
            <div className="overflow-x-auto">
              <table className="w-full border-collapse text-start text-sm">
                <thead className="text-slate-600">
                  <tr>
                    <th scope="col" className="pb-2 pe-4 text-start">{text.control}</th>
                    <th scope="col" className="pb-2 text-start">{text.effectiveConclusion}</th>
                  </tr>
                </thead>
                <tbody>
                  {query.data.items.map((control) => (
                    <tr key={control.id} className="border-t border-slate-200">
                      <th scope="row" className="break-words py-2 pe-4 text-start font-medium">
                        <bdi>{control.code}</bdi> · {control.title}
                      </th>
                      <td className="py-2">{text[control.effective_status]}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          <Pagination offset={offset} limit={query.data.limit} text={text}
            hasMore={offset + query.data.limit < query.data.total} onChange={setOffset} />
        </>
      )}
    </Card>
  );
}
