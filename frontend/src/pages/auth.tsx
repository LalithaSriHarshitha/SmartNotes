import { Link } from "react-router-dom";
import { ArrowLeft, Moon, Sun } from "lucide-react";

import { SignIn6 } from "@/components/ui/sign-in-6";
import { useTheme } from "@/lib/theme";

/** /login and /register: the sign-in card centred on the page, as in its demo. */
export default function AuthPage({ mode }: { mode: "login" | "register" }) {
  const { dark, toggle } = useTheme();
  return (
    <div className="bg-muted/40 relative flex min-h-svh w-full items-center justify-center p-6">
      <div className="absolute inset-x-0 top-0 flex items-center justify-between p-4 sm:p-6">
        <Link to="/" className="text-muted-foreground hover:text-foreground inline-flex items-center gap-1.5 text-sm">
          <ArrowLeft className="size-4" /> Home
        </Link>
        <button
          onClick={toggle}
          className="text-muted-foreground hover:bg-accent rounded-md p-2"
          aria-label="Toggle theme"
        >
          {dark ? <Sun className="size-4" /> : <Moon className="size-4" />}
        </button>
      </div>
      <div className="w-full max-w-3xl">
        <SignIn6 key={mode} mode={mode} />
      </div>
    </div>
  );
}
