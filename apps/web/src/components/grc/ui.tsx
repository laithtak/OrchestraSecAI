import { useId, type LabelHTMLAttributes, type SelectHTMLAttributes, type TextareaHTMLAttributes } from "react";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import type { GrcMessages } from "@/lib/grc-messages";

const fieldClass = "w-full rounded-md border border-slate-300 bg-white px-3 py-2 text-sm";

export function Label({ className, ...props }: LabelHTMLAttributes<HTMLLabelElement>) {
  return <label className={cn("block space-y-1.5 text-sm font-medium", className)} {...props} />;
}

export function LabeledSelect({
  label, ...props
}: SelectHTMLAttributes<HTMLSelectElement> & { label: string }) {
  const labelId = useId();
  return (
    <Label>
      <span id={labelId}>{label}</span>
      <select {...props} aria-labelledby={labelId} className={cn(fieldClass, props.className)} />
    </Label>
  );
}

export function Textarea(props: TextareaHTMLAttributes<HTMLTextAreaElement>) {
  return <textarea rows={3} {...props} className={cn(fieldClass, props.className)} />;
}

export function Pagination({
  offset,
  limit,
  hasMore,
  onChange,
  text,
}: {
  offset: number;
  limit: number;
  hasMore: boolean;
  onChange: (offset: number) => void;
  text: GrcMessages;
}) {
  if (!offset && !hasMore) return null;
  return (
    <div className="mt-4 flex flex-wrap gap-2">
      <Button
        type="button"
        size="sm"
        variant="outline"
        disabled={offset === 0}
        onClick={() => onChange(Math.max(0, offset - limit))}
      >
        {text.previous}
      </Button>
      <Button
        type="button"
        size="sm"
        variant="outline"
        disabled={!hasMore}
        onClick={() => onChange(offset + limit)}
      >
        {text.next}
      </Button>
    </div>
  );
}

export function Notice({ error = false, children }: { error?: boolean; children: React.ReactNode }) {
  return (
    <p
      role={error ? "alert" : "status"}
      className={cn(
        "rounded-md border px-3 py-2 text-sm",
        error ? "border-red-200 bg-red-50 text-red-800" : "border-slate-200 bg-slate-50 text-slate-700",
      )}
    >
      {children}
    </p>
  );
}
