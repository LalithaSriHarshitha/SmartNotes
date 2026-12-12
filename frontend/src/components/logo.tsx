import { NotebookPen } from "lucide-react";
import { Link } from "react-router-dom";

import { cn } from "@/lib/utils";

export function Logo({ className, to = "/" }: { className?: string; to?: string }) {
  return (
    <Link to={to} className={cn("flex items-center gap-2.5 group", className)}>
      <span className="flex size-8 items-center justify-center rounded-lg bg-zinc-950 text-white dark:bg-white dark:text-zinc-950">
        <NotebookPen className="size-4" />
      </span>
      <span className="text-[15px] font-semibold tracking-[-0.01em] text-zinc-950 dark:text-white">Smart Notes</span>
    </Link>
  );
}
