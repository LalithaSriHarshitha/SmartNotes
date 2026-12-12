import type { ReactNode } from "react";

import { cn } from "@/lib/utils";
import type { Category } from "@/lib/api";

export const CATEGORY_STYLE: Record<Category, string> = {
  Study: "bg-violet-100 text-violet-700 dark:bg-violet-500/15 dark:text-violet-300",
  Money: "bg-emerald-100 text-emerald-700 dark:bg-emerald-500/15 dark:text-emerald-300",
  Travel: "bg-sky-100 text-sky-700 dark:bg-sky-500/15 dark:text-sky-300",
  Shopping: "bg-orange-100 text-orange-700 dark:bg-orange-500/15 dark:text-orange-300",
};

export function CategoryBadge({
  category,
  className,
  children,
}: {
  category: Category;
  className?: string;
  children?: ReactNode;
}) {
  return (
    <span className={cn("rounded-full px-2 py-0.5 text-[11px] font-medium", CATEGORY_STYLE[category], className)}>
      {children ?? category}
    </span>
  );
}
