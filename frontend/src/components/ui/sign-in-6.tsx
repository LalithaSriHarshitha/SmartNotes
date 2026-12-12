// Based on the "sign-in-6" card, adapted to Smart Notes. One card serves both
// "Sign in" and "Create account". The Google button and the "Forgot?" link were
// left out because the app has neither; the stock-photo avatars became the four
// categories, and the made-up "40,000+ teams" line became a true sentence.
import { useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Check, Eye, EyeOff, NotebookPen, X } from "lucide-react";

import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ApiError, api, PASSWORD_RULES, USERNAME_RULES } from "@/lib/api";
import { cn } from "@/lib/utils";

const proof = [
  { initials: "St", title: "Study", className: "bg-violet-200 text-violet-800" },
  { initials: "Mo", title: "Money", className: "bg-emerald-200 text-emerald-800" },
  { initials: "Tr", title: "Travel", className: "bg-sky-200 text-sky-800" },
  { initials: "Sh", title: "Shopping", className: "bg-orange-200 text-orange-800" },
];

function PasswordInput({
  id,
  value,
  onChange,
  autoComplete,
  placeholder = "••••••••",
}: {
  id: string;
  value: string;
  onChange: (v: string) => void;
  autoComplete: string;
  placeholder?: string;
}) {
  const [shown, setShown] = useState(false);
  return (
    <div className="relative">
      <Input
        id={id}
        type={shown ? "text" : "password"}
        placeholder={placeholder}
        autoComplete={autoComplete}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="pr-10"
      />
      <button
        type="button"
        onClick={() => setShown((s) => !s)}
        className="text-muted-foreground hover:text-foreground absolute inset-y-0 right-0 flex w-10 items-center justify-center"
        aria-label={shown ? "Hide password" : "Show password"}
        title={shown ? "Hide password" : "Show password"}
      >
        {shown ? <EyeOff className="size-4" /> : <Eye className="size-4" />}
      </button>
    </div>
  );
}

function Checklist({ rules, value }: { rules: { label: string; test: (v: string) => boolean }[]; value: string }) {
  return (
    <ul className="mt-1 grid gap-0.5">
      {rules.map((r) => {
        const ok = r.test(value);
        return (
          <li
            key={r.label}
            className={cn(
              "flex items-center gap-1.5 text-[11px]",
              ok ? "text-emerald-600 dark:text-emerald-400" : "text-muted-foreground",
            )}
          >
            {ok ? <Check className="size-3" /> : <X className="size-3" />}
            {r.label}
          </li>
        );
      })}
    </ul>
  );
}

export function SignIn6({ mode }: { mode: "login" | "register" }) {
  const navigate = useNavigate();
  const isRegister = mode === "register";

  const [displayName, setDisplayName] = useState("");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const usernameOk = USERNAME_RULES.every((r) => r.test(username));
  const passwordOk = PASSWORD_RULES.every((r) => r.test(password));
  const matches = password.length > 0 && password === confirm;
  const canSubmit = isRegister ? usernameOk && passwordOk && matches : username.trim() !== "" && password !== "";

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (!canSubmit || busy) return;
    setBusy(true);
    setError(null);
    try {
      if (isRegister) await api.register(username.trim(), password, displayName.trim());
      await api.login(username.trim(), password);
      navigate("/app");
    } catch (err) {
      if (err instanceof ApiError && err.status === 429) {
        setError(err.message || "Too many wrong passwords. Please wait a few minutes and try again.");
      } else {
        setError(err instanceof Error ? err.message : "Something went wrong.");
      }
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card className="grid w-full gap-0 overflow-hidden p-0 md:grid-cols-2">
      <div className="from-primary to-primary/80 text-primary-foreground relative hidden flex-col justify-between overflow-hidden bg-gradient-to-b p-10 md:flex">
        <div className="bg-primary-foreground/10 pointer-events-none absolute -top-24 -right-24 size-64 rounded-full blur-3xl" />

        <Link to="/" className="relative flex items-center gap-2.5">
          <div className="bg-primary-foreground/15 ring-primary-foreground/25 flex size-8 items-center justify-center rounded-lg ring-1">
            <NotebookPen className="size-4" />
          </div>
          <span className="text-sm font-semibold tracking-tight">Smart Notes</span>
        </Link>

        <h2 className="relative mt-auto max-w-[15ch] text-[26px] leading-[1.15] font-semibold tracking-tight text-balance">
          {isRegister ? "Your notes, sorted for you." : "Pick up where you left off."}
        </h2>

        <div className="relative mt-8 flex items-center gap-3">
          <div className="flex -space-x-1.5">
            {proof.map((p) => (
              <Avatar key={p.initials} className="ring-primary/60 size-8 ring-2" title={p.title}>
                <AvatarFallback className={cn("text-[10px] font-medium", p.className)}>{p.initials}</AvatarFallback>
              </Avatar>
            ))}
          </div>
          <span className="text-primary-foreground/85 text-xs">Study, Money, Travel and Shopping, filed for you</span>
        </div>
      </div>

      <form onSubmit={submit} className="flex flex-col justify-center gap-5 p-8" noValidate>
        <div className="flex flex-col gap-1">
          <span className="text-lg font-semibold">{isRegister ? "Create your account" : "Welcome back"}</span>
          <span className="text-muted-foreground text-xs">
            {isRegister
              ? "Your notes are private to your account."
              : "Sign in to your Smart Notes account."}
          </span>
        </div>

        <div className="flex flex-col gap-3">
          {isRegister && (
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="ss-name" className="text-xs">
                Your name <span className="text-muted-foreground font-normal">(optional)</span>
              </Label>
              <Input
                id="ss-name"
                placeholder="Asha"
                autoComplete="name"
                value={displayName}
                maxLength={60}
                onChange={(e) => setDisplayName(e.target.value)}
              />
            </div>
          )}

          <div className="flex flex-col gap-1.5">
            <Label htmlFor="ss-username" className="text-xs">
              Username
            </Label>
            <Input
              id="ss-username"
              placeholder="asha_k"
              autoComplete="username"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              autoFocus
            />
            {isRegister && username !== "" && <Checklist rules={USERNAME_RULES} value={username} />}
          </div>

          <div className="flex flex-col gap-1.5">
            <Label htmlFor="ss-password" className="text-xs">
              Password
            </Label>
            <PasswordInput
              id="ss-password"
              value={password}
              onChange={setPassword}
              autoComplete={isRegister ? "new-password" : "current-password"}
            />
            {isRegister && <Checklist rules={PASSWORD_RULES} value={password} />}
          </div>

          {isRegister && (
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="ss-confirm" className="text-xs">
                Confirm password
              </Label>
              <PasswordInput id="ss-confirm" value={confirm} onChange={setConfirm} autoComplete="new-password" />
              {confirm !== "" && (
                <p
                  className={cn(
                    "text-[11px]",
                    matches ? "text-emerald-600 dark:text-emerald-400" : "text-destructive",
                  )}
                >
                  {matches ? "Passwords match" : "Passwords do not match"}
                </p>
              )}
            </div>
          )}
        </div>

        {error && (
          <p role="alert" className="border-destructive/30 bg-destructive/10 text-destructive rounded-md border px-3 py-2 text-xs">
            {error}
          </p>
        )}

        <Button type="submit" className="w-full" disabled={!canSubmit || busy}>
          {busy ? "Please wait…" : isRegister ? "Create account" : "Sign in"}
        </Button>

        <p className="text-muted-foreground text-center text-xs">
          {isRegister ? "Already have an account? " : "No account? "}
          <Link to={isRegister ? "/login" : "/register"} className="text-foreground font-medium hover:underline">
            {isRegister ? "Sign in" : "Create one"}
          </Link>
        </p>
      </form>
    </Card>
  );
}

export default SignIn6;
