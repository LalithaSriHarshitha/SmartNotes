import { useCallback, useEffect, useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { AnimatePresence, motion } from "motion/react";
import { LogOut, Moon, NotebookPen, Pencil, Plus, Search, Sun, Trash2, UserRound, X } from "lucide-react";

import { CategoryBadge } from "@/components/category-badge";
import { Logo } from "@/components/logo";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  ApiError,
  api,
  CATEGORIES,
  clearToken,
  watchServedBy,
  type Category,
  type Note,
  type Profile,
  type SearchResult,
} from "@/lib/api";
import { useTheme } from "@/lib/theme";
import { cn } from "@/lib/utils";

const FILTERS = ["All", ...CATEGORIES, "Uncertain"] as const;
type Filter = (typeof FILTERS)[number];

const pct = (x: number) => `${Math.round(x * 100)}%`;

function NoteRow({
  note,
  onCorrect,
  onEdit,
  onDelete,
  showScore,
}: {
  note: Note;
  onCorrect?: (n: Note, c: Category) => void;
  onEdit?: (n: Note) => void;
  onDelete?: (n: Note) => void;
  showScore?: boolean;
}) {
  return (
    <motion.li
      layout
      initial={{ opacity: 0, y: 6 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, x: -10 }}
      transition={{ duration: 0.2 }}
      className="bg-card flex flex-col gap-2 rounded-xl border p-3.5 sm:flex-row sm:items-center sm:justify-between"
    >
      <div className="flex min-w-0 items-start gap-3">
        <div className="bg-muted mt-0.5 flex size-7 shrink-0 items-center justify-center rounded-lg">
          <NotebookPen className="text-muted-foreground size-3.5" />
        </div>
        <div className="min-w-0">
          <p className="text-sm leading-snug font-medium break-words">{note.text}</p>
          <p className="text-muted-foreground mt-1 text-[11px]">
            {note.corrected ? "category set by you" : `confidence ${pct(note.confidence)}`}
            {showScore && note.score !== undefined && ` · similarity ${note.score.toFixed(2)}`}
            {" · "}
            {new Date(note.created_at).toLocaleDateString()}
          </p>
        </div>
      </div>
      <div className="flex shrink-0 flex-wrap items-center gap-1.5 pl-10 sm:pl-0">
        <CategoryBadge category={note.category} />
        {note.uncertain && (
          <span className="rounded-full bg-amber-100 px-2 py-0.5 text-[11px] font-medium text-amber-800 dark:bg-amber-500/15 dark:text-amber-300">
            Uncertain
          </span>
        )}
        {note.corrected && (
          <span className="rounded-full bg-zinc-100 px-2 py-0.5 text-[11px] font-medium text-zinc-700 dark:bg-zinc-800 dark:text-zinc-300">
            Corrected
          </span>
        )}
        {onCorrect && (
          <select
            aria-label="Fix category"
            className="border-input bg-background h-7 rounded-md border px-1.5 text-[11px]"
            value=""
            onChange={(e) => e.target.value && onCorrect(note, e.target.value as Category)}
          >
            <option value="">Fix category…</option>
            {CATEGORIES.filter((c) => c !== note.category || note.uncertain).map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </select>
        )}
        {onEdit && (
          <button
            onClick={() => onEdit(note)}
            className="text-muted-foreground hover:text-foreground hover:bg-muted rounded-md p-1.5"
            aria-label="Edit note"
            title="Edit note"
          >
            <Pencil className="size-3.5" />
          </button>
        )}
        {onDelete && (
          <button
            onClick={() => onDelete(note)}
            className="text-muted-foreground hover:text-destructive hover:bg-destructive/10 rounded-md p-1.5"
            aria-label="Delete note"
            title="Delete note"
          >
            <Trash2 className="size-3.5" />
          </button>
        )}
      </div>
    </motion.li>
  );
}

function ProfilePanel({ profile, onClose }: { profile: Profile; onClose: () => void }) {
  return (
    <motion.div
      initial={{ opacity: 0, y: -8 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, y: -8 }}
      className="absolute top-14 right-0 z-40 w-72"
    >
      <Card className="p-5 shadow-lg">
        <div className="mb-4 flex items-start justify-between">
          <div className="flex items-center gap-3">
            <Avatar className="size-10">
              <AvatarFallback className="bg-primary text-primary-foreground text-sm font-semibold">
                {(profile.display_name || profile.username).slice(0, 2).toUpperCase()}
              </AvatarFallback>
            </Avatar>
            <div>
              <p className="text-sm font-semibold">{profile.display_name || profile.username}</p>
              <p className="text-muted-foreground text-xs">@{profile.username}</p>
            </div>
          </div>
          <button onClick={onClose} className="text-muted-foreground hover:text-foreground" aria-label="Close profile">
            <X className="size-4" />
          </button>
        </div>
        <dl className="grid grid-cols-2 gap-y-2 text-xs">
          <dt className="text-muted-foreground">Member since</dt>
          <dd className="text-right">{new Date(profile.created_at).toLocaleDateString()}</dd>
          <dt className="text-muted-foreground">Notes</dt>
          <dd className="text-right">{profile.notes}</dd>
          <dt className="text-muted-foreground">Uncertain</dt>
          <dd className="text-right">{profile.uncertain}</dd>
          <dt className="text-muted-foreground">Signed in on</dt>
          <dd className="text-right">
            {profile.active_sessions} {profile.active_sessions === 1 ? "device" : "devices"}
          </dd>
        </dl>
        <div className="mt-4 flex flex-wrap gap-1.5">
          {CATEGORIES.map((c) => (
            <CategoryBadge key={c} category={c} className="px-2.5">
              {c} {profile.by_category[c] ?? 0}
            </CategoryBadge>
          ))}
        </div>
      </Card>
    </motion.div>
  );
}

export default function NotesApp() {
  const navigate = useNavigate();
  const { dark, toggle } = useTheme();

  const [profile, setProfile] = useState<Profile | null>(null);
  const [notes, setNotes] = useState<Note[]>([]);
  const [filter, setFilter] = useState<Filter>("All");
  const [text, setText] = useState("");
  const [query, setQuery] = useState("");
  const [search, setSearch] = useState<SearchResult | null>(null);
  const [message, setMessage] = useState<{ kind: "ok" | "error"; text: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const [showProfile, setShowProfile] = useState(false);
  const [servedBy, setServedBy] = useState("");

  useEffect(() => watchServedBy(setServedBy), []);

  const handle = useCallback(
    (err: unknown) => {
      if (err instanceof ApiError && err.status === 401) {
        clearToken();
        navigate("/login", { replace: true });
        return;
      }
      setMessage({ kind: "error", text: err instanceof Error ? err.message : "Something went wrong." });
    },
    [navigate],
  );

  const refresh = useCallback(async () => {
    try {
      const [p, list] = await Promise.all([api.me(), api.notes(filter === "All" ? undefined : filter)]);
      setProfile(p);
      setNotes(list);
    } catch (err) {
      handle(err);
    }
  }, [filter, handle]);

  useEffect(() => {
    refresh();
  }, [refresh]);

  async function addNote(e: FormEvent) {
    e.preventDefault();
    if (!text.trim() || busy) return;
    setBusy(true);
    try {
      const n = await api.addNote(text.trim());
      setText("");
      setMessage({
        kind: "ok",
        text: n.uncertain
          ? `Saved. The model wasn't sure (best guess ${n.category}, ${pct(n.confidence)}), so it's marked Uncertain.`
          : `Saved as ${n.category} (${pct(n.confidence)} sure).`,
      });
      await refresh();
    } catch (err) {
      handle(err);
    } finally {
      setBusy(false);
    }
  }

  async function runSearch(e: FormEvent) {
    e.preventDefault();
    if (!query.trim()) {
      setSearch(null);
      return;
    }
    try {
      setSearch(await api.search(query.trim()));
    } catch (err) {
      handle(err);
    }
  }

  async function correct(n: Note, c: Category) {
    try {
      await api.correct(n.id, c);
      setMessage({ kind: "ok", text: `Moved to ${c}. Thanks, this correction is saved for retraining.` });
      if (search) setSearch(await api.search(search.query));
      await refresh();
    } catch (err) {
      handle(err);
    }
  }

  async function edit(n: Note) {
    const text = prompt("Edit note", n.text);
    if (text === null || !text.trim() || text.trim() === n.text) return;
    try {
      const e = await api.editNote(n.id, text);
      setMessage({ kind: "ok", text: `Saved. Classified again as ${e.category}${e.uncertain ? " (uncertain)" : ""}.` });
      if (search) setSearch(await api.search(search.query));
      await refresh();
    } catch (err) {
      handle(err);
    }
  }

  async function remove(n: Note) {
    if (!confirm(`Delete this note?\n\n${n.text}`)) return;
    try {
      await api.deleteNote(n.id);
      if (search) setSearch(await api.search(search.query));
      await refresh();
    } catch (err) {
      handle(err);
    }
  }

  async function loadStarter() {
    try {
      const r = await api.loadStarter();
      setMessage({ kind: "ok", text: r.added ? `Added ${r.added} example notes.` : "The example notes are already here." });
      await refresh();
    } catch (err) {
      handle(err);
    }
  }

  async function logout() {
    await api.logout().catch(() => {});
    navigate("/", { replace: true });
  }

  const counts = profile?.by_category;

  return (
    <div className="bg-muted/30 min-h-svh">
      <header className="bg-background/95 sticky top-0 z-30 border-b backdrop-blur-md">
        <div className="relative mx-auto flex h-16 max-w-6xl items-center justify-between px-5 sm:px-8">
          <Logo to="/app" />
          <div className="flex items-center gap-1.5">
            <button onClick={toggle} className="text-muted-foreground hover:bg-accent rounded-md p-2" aria-label="Toggle theme">
              {dark ? <Sun className="size-4" /> : <Moon className="size-4" />}
            </button>
            <Button variant="ghost" size="sm" onClick={() => setShowProfile((s) => !s)} className="gap-2">
              <UserRound className="size-4" />
              <span className="hidden sm:inline">{profile?.display_name || profile?.username || "Profile"}</span>
            </Button>
            <Button variant="outline" size="sm" onClick={logout} className="gap-2">
              <LogOut className="size-4" />
              <span className="hidden sm:inline">Log out</span>
            </Button>
          </div>
          <AnimatePresence>
            {showProfile && profile && <ProfilePanel profile={profile} onClose={() => setShowProfile(false)} />}
          </AnimatePresence>
        </div>
      </header>

      <main className="mx-auto grid max-w-6xl gap-6 px-5 py-8 sm:px-8 lg:grid-cols-[360px_1fr]">
        <div className="flex flex-col gap-6">
          <Card className="p-5">
            <form onSubmit={addNote} className="flex flex-col gap-3">
              <Label htmlFor="note-text" className="text-sm font-semibold">
                New note
              </Label>
              <textarea
                id="note-text"
                rows={3}
                maxLength={500}
                value={text}
                onChange={(e) => setText(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter" && !e.shiftKey) {
                    e.preventDefault();
                    addNote(e);
                  }
                }}
                placeholder="e.g. Book the train to Jaipur for Friday"
                className="border-input bg-background placeholder:text-muted-foreground focus-visible:ring-ring resize-none rounded-md border px-3 py-2 text-sm focus-visible:ring-2 focus-visible:outline-none"
              />
              <Button type="submit" disabled={!text.trim() || busy} className="gap-2">
                <Plus className="size-4" /> {busy ? "Saving…" : "Save note"}
              </Button>
            </form>
            <AnimatePresence>
              {message && (
                <motion.p
                  initial={{ opacity: 0, height: 0 }}
                  animate={{ opacity: 1, height: "auto" }}
                  exit={{ opacity: 0, height: 0 }}
                  className={cn(
                    "mt-3 rounded-md px-3 py-2 text-xs",
                    message.kind === "ok"
                      ? "bg-emerald-50 text-emerald-800 dark:bg-emerald-500/10 dark:text-emerald-300"
                      : "bg-destructive/10 text-destructive",
                  )}
                  role={message.kind === "error" ? "alert" : "status"}
                >
                  {message.text}
                </motion.p>
              )}
            </AnimatePresence>
          </Card>

          <Card className="p-5">
            <form onSubmit={runSearch} className="flex flex-col gap-3">
              <Label htmlFor="search" className="text-sm font-semibold">
                Search by meaning
              </Label>
              <div className="flex gap-2">
                <Input
                  id="search"
                  value={query}
                  maxLength={500}
                  onChange={(e) => setQuery(e.target.value)}
                  placeholder="e.g. travelling"
                />
                <Button type="submit" size="icon" variant="secondary" aria-label="Search">
                  <Search className="size-4" />
                </Button>
              </div>
            </form>
          </Card>

          {counts && (
            <Card className="p-5">
              <p className="mb-3 text-sm font-semibold">Notes per category</p>
              <div className="flex h-24 items-end gap-3">
                {CATEGORIES.map((c) => {
                  const max = Math.max(1, ...CATEGORIES.map((k) => counts[k] ?? 0));
                  const colors: Record<Category, string> = {
                    Study: "bg-violet-400 dark:bg-violet-500",
                    Money: "bg-emerald-400 dark:bg-emerald-500",
                    Travel: "bg-sky-400 dark:bg-sky-500",
                    Shopping: "bg-orange-400 dark:bg-orange-500",
                  };
                  return (
                    <div key={c} className="flex h-full flex-1 flex-col items-center justify-end gap-1">
                      <span className="text-muted-foreground text-[10px]">{counts[c] ?? 0}</span>
                      <motion.div
                        className={cn("w-full rounded-md", colors[c])}
                        initial={{ height: 0 }}
                        animate={{ height: `${((counts[c] ?? 0) / max) * 70}%` }}
                        transition={{ duration: 0.5, ease: [0.16, 1, 0.3, 1] }}
                      />
                      <span className="text-muted-foreground text-[10px]">{c}</span>
                    </div>
                  );
                })}
              </div>
            </Card>
          )}
        </div>

        <div className="flex min-w-0 flex-col gap-6">
          {search && (
            <Card className="p-5">
              <div className="mb-3 flex items-center justify-between">
                <p className="text-sm font-semibold">
                  Results for “{search.query}”
                </p>
                <button
                  onClick={() => {
                    setSearch(null);
                    setQuery("");
                  }}
                  className="text-muted-foreground hover:text-foreground text-xs"
                >
                  Clear
                </button>
              </div>
              {search.message && <p className="text-muted-foreground mb-3 text-xs">{search.message}</p>}
              <ul className="flex flex-col gap-2">
                {search.results.map((n) => (
                  <NoteRow key={n.id} note={n} showScore onCorrect={correct} onEdit={edit} onDelete={remove} />
                ))}
              </ul>
              {search.related.length > 0 && (
                <>
                  <p className="text-muted-foreground mt-4 mb-2 text-xs font-semibold tracking-wide uppercase">
                    Possibly related
                  </p>
                  <ul className="flex flex-col gap-2 opacity-80">
                    {search.related.map((n) => (
                      <NoteRow key={n.id} note={n} showScore onCorrect={correct} onEdit={edit} onDelete={remove} />
                    ))}
                  </ul>
                </>
              )}
            </Card>
          )}

          <Card className="p-5">
            <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
              <p className="text-sm font-semibold">Your notes</p>
              <div className="flex flex-wrap gap-1">
                {FILTERS.map((f) => (
                  <button
                    key={f}
                    onClick={() => setFilter(f)}
                    className={cn(
                      "rounded-full px-3 py-1 text-xs font-medium transition-colors",
                      filter === f ? "bg-primary text-primary-foreground" : "text-muted-foreground hover:bg-accent",
                    )}
                  >
                    {f}
                  </button>
                ))}
              </div>
            </div>

            {notes.length === 0 ? (
              <div className="flex flex-col items-center gap-3 rounded-xl border border-dashed py-12 text-center">
                <NotebookPen className="text-muted-foreground size-6" />
                <p className="text-muted-foreground text-sm">
                  {filter === "All" ? "No notes yet. Write your first one, or add some examples." : `No ${filter} notes.`}
                </p>
                {filter === "All" && (
                  <Button variant="outline" size="sm" onClick={loadStarter}>
                    Add 12 example notes
                  </Button>
                )}
              </div>
            ) : (
              <ul className="flex flex-col gap-2">
                <AnimatePresence initial={false}>
                  {notes.map((n) => (
                    <NoteRow key={n.id} note={n} onCorrect={correct} onEdit={edit} onDelete={remove} />
                  ))}
                </AnimatePresence>
              </ul>
            )}
            {notes.length > 0 && filter === "All" && (
              <div className="mt-4 text-right">
                <button onClick={loadStarter} className="text-muted-foreground hover:text-foreground text-xs">
                  Add the example notes
                </button>
              </div>
            )}
          </Card>

          {servedBy && <p className="text-muted-foreground text-right text-[11px]">Last answer from: {servedBy}</p>}
        </div>
      </main>
    </div>
  );
}
