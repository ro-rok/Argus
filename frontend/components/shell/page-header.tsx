import type { ReactNode } from "react";
import { MetaLabel, PageTitle, Body } from "@/components/primitives/typography";
import { cn } from "@/lib/utils";

type PageHeaderProps = {
  eyebrow?: string;
  title: string;
  description?: string;
  actions?: ReactNode;
  className?: string;
};

export function PageHeader({ eyebrow, title, description, actions, className }: PageHeaderProps) {
  return (
    <div className={cn("argus-page-header flex flex-col gap-5 border-b border-rule-standard py-10 sm:py-14", className)}>
      <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div className="flex flex-col gap-3">
          {eyebrow ? <MetaLabel>{eyebrow}</MetaLabel> : null}
          <PageTitle>{title}</PageTitle>
        </div>
        {actions}
      </div>
      {description ? <Body className="max-w-3xl text-base">{description}</Body> : null}
    </div>
  );
}
