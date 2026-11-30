"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Notice, Pagination } from "@/components/grc/ui";
import { useGrcQuery } from "@/hooks/useGrcQuery";
import { grcError, listPath, type Assessment, type Page } from "@/lib/grc";
import type { GrcLocale, GrcMessages } from "@/lib/grc-messages";

export function AssessmentList({
  activeId, onSelect, revision, text, locale,
}: {
  activeId: string;
  onSelect: (assessmentId: string) => void;
  revision: number;
  text: GrcMessages;
  locale: GrcLocale;
}) {
  const [offset, setOffset] = useState(0);
  const query = useGrcQuery<Page<Assessment>>(listPath("/assessments", offset), revision);

  return (
    <Card className="space-y-4">
      <h2 className="text-lg font-semibold">{text.assessments}</h2>
      {query.error ? <Notice error>{grcError(query.error, text)}</Notice> : null}
      {query.loading && <Notice>{text.loading}</Notice>}
      {query.data?.total === 0 && <Notice>{text.noAssessments}</Notice>}
      {query.data && (
        <>
          <ul className="divide-y divide-slate-200">
            {query.data.items.map((item) => (
              <li key={item.id} className="py-3 first:pt-0 last:pb-0">
                <p className="break-words font-medium">{item.title}</p>
                <p className="break-words text-sm text-slate-600">
                  {item.framework_name} · <bdi>{item.framework_version}</bdi>
                </p>
                <time dateTime={item.created_at} className="block text-xs text-slate-600">
                  {new Date(item.created_at).toLocaleDateString(locale)}
                </time>
                <Button
                  className="mt-2"
                  type="button"
                  size="sm"
                  variant={activeId === item.id ? "default" : "outline"}
                  aria-pressed={activeId === item.id}
                  aria-label={`${text.selectAssessment}: ${item.title}`}
                  onClick={() => onSelect(item.id)}
                >
                  {text.selectAssessment}
                </Button>
              </li>
            ))}
          </ul>
          <Pagination offset={offset} limit={query.data.limit} text={text}
            hasMore={offset + query.data.limit < query.data.total} onChange={setOffset} />
        </>
      )}
    </Card>
  );
}
