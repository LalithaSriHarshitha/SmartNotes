"use client";

// Based on the "hero4" component, adapted to Smart Notes: our own name, logo
// and content, react-router links instead of next/link, and real numbers from
// RESULTS.md instead of invented statistics.
import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { AnimatePresence, motion, useInView, useScroll, useTransform } from "motion/react";
import { ArrowRight, Menu, Moon, NotebookPen, Sun, X } from "lucide-react";

import { CategoryBadge } from "@/components/category-badge";
import { Logo } from "@/components/logo";
import type { Category } from "@/lib/api";
import { useModelStats } from "@/lib/model-stats";
import { useTheme } from "@/lib/theme";

const navLinks = [
  { href: "#features", label: "Features" },
  { href: "#how-it-works", label: "How it works" },
  { href: "#search", label: "Search" },
  { href: "#api", label: "API" },
];

// The 12 starter notes are 3 per category; the preview shows a fuller account.
const bars: { label: Category; value: number; color: string }[] = [
  { label: "Study", value: 80, color: "bg-violet-400 dark:bg-violet-500" },
  { label: "Money", value: 55, color: "bg-emerald-400 dark:bg-emerald-500" },
  { label: "Travel", value: 70, color: "bg-sky-400 dark:bg-sky-500" },
  { label: "Shopping", value: 45, color: "bg-orange-400 dark:bg-orange-500" },
];

const previewNotes: { text: string; category: Category; confidence: string; uncertain?: boolean }[] = [
  { text: "My Python test is on Friday at 10 AM.", category: "Study", confidence: "94%" },
  { text: "The hotel in Jaipur is booked for Saturday.", category: "Travel", confidence: "79%" },
  { text: "Call grandma this weekend", category: "Money", confidence: "28%", uncertain: true },
];

export default function Hero4() {
  const [menuOpen, setMenuOpen] = useState(false);
  const [scrolled, setScrolled] = useState(false);
  const { dark, toggle } = useTheme();
  const stats = useModelStats();
  const heroRef = useRef<HTMLDivElement>(null);
  const heroInView = useInView(heroRef, { once: true, margin: "-80px 0px" });

  const { scrollY } = useScroll();
  const y1 = useTransform(scrollY, [0, 500], [0, 120]);
  const y2 = useTransform(scrollY, [0, 500], [0, -100]);

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 10);
    window.addEventListener("scroll", onScroll);
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  return (
    <div className="overflow-hidden bg-white dark:bg-zinc-950" ref={heroRef}>
      <motion.header
        className={[
          "fixed inset-x-0 top-0 z-50 transition-all duration-300",
          scrolled
            ? "bg-white/95 shadow-[0_1px_0_0_rgba(0,0,0,0.06)] backdrop-blur-md dark:bg-zinc-950/95 dark:shadow-[0_1px_0_0_rgba(255,255,255,0.06)]"
            : "bg-transparent",
        ].join(" ")}
        initial={{ y: -80, opacity: 0 }}
        animate={{ y: 0, opacity: 1 }}
        transition={{ duration: 0.55, ease: [0.16, 1, 0.3, 1] }}
      >
        <div className="mx-auto max-w-7xl px-5 sm:px-8">
          <div className="flex h-16 items-center justify-between">
            <motion.div
              className="flex items-center gap-8"
              initial={{ opacity: 0, x: -16 }}
              animate={{ opacity: 1, x: 0 }}
              transition={{ delay: 0.15, duration: 0.5 }}
            >
              <Logo />
              <nav className="hidden items-center gap-0.5 md:flex">
                {navLinks.map((l) => (
                  <a
                    key={l.href}
                    href={l.href}
                    className="rounded-md px-3 py-1.5 text-sm font-medium text-zinc-500 transition-all duration-150 hover:bg-zinc-100/70 hover:text-zinc-950 dark:text-zinc-400 dark:hover:bg-zinc-800/50 dark:hover:text-white"
                  >
                    {l.label}
                  </a>
                ))}
              </nav>
            </motion.div>

            <motion.div
              className="hidden items-center gap-2 md:flex"
              initial={{ opacity: 0, x: 16 }}
              animate={{ opacity: 1, x: 0 }}
              transition={{ delay: 0.15, duration: 0.5 }}
            >
              <button
                onClick={toggle}
                className="rounded-md p-2 text-zinc-500 transition-colors hover:bg-zinc-100 dark:text-zinc-400 dark:hover:bg-zinc-800"
                aria-label="Toggle theme"
              >
                {dark ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
              </button>
              <Link
                to="/login"
                className="px-3.5 py-1.5 text-sm font-medium text-zinc-600 transition-colors hover:text-zinc-950 dark:text-zinc-300 dark:hover:text-white"
              >
                Sign in
              </Link>
              <motion.div whileHover={{ scale: 1.02 }} whileTap={{ scale: 0.97 }}>
                <Link
                  to="/register"
                  className="inline-flex items-center gap-1.5 rounded-lg bg-zinc-950 px-4 py-1.5 text-sm font-medium text-white transition-colors hover:bg-zinc-800 dark:bg-white dark:text-zinc-950 dark:hover:bg-zinc-100"
                >
                  Sign up
                </Link>
              </motion.div>
            </motion.div>

            <div className="flex items-center gap-1 md:hidden">
              <button
                onClick={toggle}
                className="rounded-md p-2 text-zinc-500 transition-colors hover:bg-zinc-100 dark:hover:bg-zinc-800"
                aria-label="Toggle theme"
              >
                {dark ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
              </button>
              <button
                onClick={() => setMenuOpen(!menuOpen)}
                className="rounded-md p-2 text-zinc-500 transition-colors hover:bg-zinc-100 dark:hover:bg-zinc-800"
                aria-label="Menu"
              >
                {menuOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
              </button>
            </div>
          </div>
        </div>

        <AnimatePresence>
          {menuOpen && (
            <motion.div
              className="border-t border-zinc-100 bg-white md:hidden dark:border-zinc-800/60 dark:bg-zinc-950"
              initial={{ opacity: 0, height: 0 }}
              animate={{ opacity: 1, height: "auto" }}
              exit={{ opacity: 0, height: 0 }}
              transition={{ duration: 0.25 }}
            >
              <div className="space-y-0.5 px-4 py-3">
                {navLinks.map((l) => (
                  <a
                    key={l.href}
                    href={l.href}
                    className="block rounded-md px-3 py-2.5 text-sm font-medium text-zinc-600 transition-colors hover:bg-zinc-50 dark:text-zinc-300 dark:hover:bg-zinc-800"
                    onClick={() => setMenuOpen(false)}
                  >
                    {l.label}
                  </a>
                ))}
              </div>
              <div className="space-y-2 border-t border-zinc-100 px-4 py-3 dark:border-zinc-800/60">
                <Link
                  to="/login"
                  className="block rounded-md px-3 py-2.5 text-sm font-medium text-zinc-600 hover:bg-zinc-50 dark:text-zinc-300 dark:hover:bg-zinc-800"
                >
                  Sign in
                </Link>
                <Link
                  to="/register"
                  className="block rounded-md bg-zinc-950 px-3 py-2.5 text-center text-sm font-medium text-white dark:bg-white dark:text-zinc-950"
                >
                  Sign up
                </Link>
              </div>
            </motion.div>
          )}
        </AnimatePresence>
      </motion.header>

      <section className="relative overflow-hidden pt-28 pb-24 md:pt-32 md:pb-32">
        <motion.div
          className="pointer-events-none absolute -top-32 -right-32 h-[500px] w-[500px] rounded-full bg-zinc-100 dark:bg-zinc-900"
          style={{ y: y1 }}
          initial={{ opacity: 0 }}
          animate={{ opacity: 0.6 }}
          transition={{ duration: 1 }}
        />
        <motion.div
          className="pointer-events-none absolute -bottom-48 -left-48 h-[600px] w-[600px] rounded-full bg-zinc-100 dark:bg-zinc-900"
          style={{ y: y2 }}
          initial={{ opacity: 0 }}
          animate={{ opacity: 0.5 }}
          transition={{ duration: 1, delay: 0.2 }}
        />
        <div
          className="pointer-events-none absolute inset-0 opacity-[0.03] dark:opacity-[0.06] dark:invert"
          style={{
            backgroundImage:
              "linear-gradient(to right, #000 1px, transparent 1px), linear-gradient(to bottom, #000 1px, transparent 1px)",
            backgroundSize: "40px 40px",
          }}
        />

        <div className="relative mx-auto max-w-7xl px-5 sm:px-8">
          <div className="flex flex-col lg:flex-row lg:items-center lg:gap-16">
            <div className="mb-14 lg:mb-0 lg:w-1/2">
              <motion.div
                initial={{ opacity: 0, y: 10 }}
                animate={heroInView ? { opacity: 1, y: 0 } : {}}
                transition={{ duration: 0.4, delay: 0.1 }}
                className="mb-8 inline-flex items-center gap-2"
              >
                <span className="inline-flex items-center gap-2 rounded-full border border-zinc-200 bg-zinc-50 px-3 py-1 text-xs font-medium tracking-tight text-zinc-600 dark:border-zinc-800 dark:bg-zinc-900 dark:text-zinc-400">
                  <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-emerald-500" />
                  New: search by meaning, and fix any category
                </span>
              </motion.div>

              <motion.h1
                className="mb-6 text-[2.6rem] leading-[1.1] font-semibold tracking-[-0.03em] text-zinc-950 sm:text-5xl lg:text-[3.4rem] dark:text-white"
                initial={{ opacity: 0, y: 20 }}
                animate={heroInView ? { opacity: 1, y: 0 } : {}}
                transition={{ duration: 0.6, delay: 0.2, ease: [0.16, 1, 0.3, 1] }}
              >
                Write it down.
                <br />
                We'll file it{" "}
                <span className="relative">
                  <span className="relative z-10">for you</span>
                  <motion.span
                    className="absolute right-0 bottom-1 left-0 -z-0 h-[5px] rounded-full bg-zinc-200 dark:bg-zinc-700"
                    initial={{ scaleX: 0, originX: 0 }}
                    animate={heroInView ? { scaleX: 1 } : {}}
                    transition={{ duration: 0.6, delay: 0.75 }}
                  />
                </span>
              </motion.h1>

              <motion.p
                className="mb-9 max-w-md text-base leading-relaxed text-zinc-500 md:text-lg dark:text-zinc-400"
                initial={{ opacity: 0 }}
                animate={heroInView ? { opacity: 1 } : {}}
                transition={{ duration: 0.5, delay: 0.4 }}
              >
                Smart Notes sorts every note into Study, Money, Travel or Shopping with a model trained for it, tells
                you when it isn't sure, and finds notes by what they mean, not just the words you typed.
              </motion.p>

              <motion.div
                className="flex flex-col gap-3 sm:flex-row"
                initial={{ opacity: 0, y: 12 }}
                animate={heroInView ? { opacity: 1, y: 0 } : {}}
                transition={{ duration: 0.5, delay: 0.55 }}
              >
                <motion.div whileHover={{ scale: 1.02 }} whileTap={{ scale: 0.97 }}>
                  <Link
                    to="/register"
                    className="inline-flex items-center justify-center gap-2 rounded-xl bg-zinc-950 px-5 py-2.5 text-sm font-medium text-white transition-colors hover:bg-zinc-800 dark:bg-white dark:text-zinc-950 dark:hover:bg-zinc-100"
                  >
                    Create account
                    <ArrowRight className="h-4 w-4" />
                  </Link>
                </motion.div>
                <motion.div whileHover={{ scale: 1.02 }} whileTap={{ scale: 0.97 }}>
                  <Link
                    to="/login"
                    className="inline-flex items-center justify-center rounded-xl border border-zinc-200 px-5 py-2.5 text-sm font-medium text-zinc-700 transition-colors hover:bg-zinc-50 dark:border-zinc-800 dark:text-zinc-300 dark:hover:bg-zinc-900"
                  >
                    Sign in
                  </Link>
                </motion.div>
              </motion.div>

              <motion.div
                className="mt-8 flex items-center gap-3"
                initial={{ opacity: 0 }}
                animate={heroInView ? { opacity: 1 } : {}}
                transition={{ delay: 0.7, duration: 0.5 }}
              >
                <div className="flex -space-x-2">
                  {["#8b5cf6", "#10b981", "#0ea5e9", "#f97316"].map((color, i) => (
                    <div
                      key={i}
                      className="h-7 w-7 rounded-full border-2 border-white dark:border-zinc-950"
                      style={{ background: color }}
                    />
                  ))}
                </div>
                <p className="text-sm text-zinc-500 dark:text-zinc-400">
                  <span className="font-medium text-zinc-900 dark:text-white">{stats?.percent ?? "—"}</span> of notes it
                  had never seen were sorted correctly
                </p>
              </motion.div>
            </div>

            <motion.div
              className="relative lg:w-1/2"
              initial={{ opacity: 0, y: 32, scale: 0.96 }}
              animate={heroInView ? { opacity: 1, y: 0, scale: 1 } : {}}
              transition={{ duration: 0.75, delay: 0.35, ease: [0.16, 1, 0.3, 1] }}
            >
              <motion.div
                className="absolute -right-4 -bottom-4 h-32 w-32 rounded-2xl bg-zinc-100 dark:bg-zinc-900"
                initial={{ rotate: 0 }}
                animate={{ rotate: 8 }}
                transition={{ type: "spring", stiffness: 60, delay: 1 }}
              />

              <div className="relative z-10 overflow-hidden rounded-2xl border border-zinc-200 bg-white shadow-[0_8px_40px_-8px_rgba(0,0,0,0.12)] dark:border-zinc-800 dark:bg-zinc-900 dark:shadow-[0_8px_40px_-8px_rgba(0,0,0,0.6)]">
                <div className="flex items-center justify-between border-b border-zinc-100 bg-zinc-50 px-5 py-3.5 dark:border-zinc-800 dark:bg-zinc-950">
                  <div className="flex items-center gap-1.5">
                    <div className="h-3 w-3 rounded-full bg-red-400" />
                    <div className="h-3 w-3 rounded-full bg-amber-400" />
                    <div className="h-3 w-3 rounded-full bg-emerald-400" />
                  </div>
                  <span className="text-xs font-medium tracking-tight text-zinc-500 dark:text-zinc-400">
                    Smart Notes: your notes
                  </span>
                  <div className="w-12" />
                </div>

                <div className="space-y-5 p-5">
                  <div className="grid grid-cols-3 gap-3">
                    {[
                      { label: "Accuracy", value: stats?.accuracy ?? "—", delta: "on new notes" },
                      { label: "Macro-F1", value: stats?.macroF1 ?? "—", delta: "all 4 classes" },
                      { label: "Search", value: "<50 ms", delta: "1,000 notes" },
                    ].map((s, i) => (
                      <motion.div
                        key={i}
                        className="rounded-xl border border-zinc-100 bg-zinc-50 p-3 dark:border-zinc-800 dark:bg-zinc-950"
                        initial={{ opacity: 0, y: 8 }}
                        animate={heroInView ? { opacity: 1, y: 0 } : {}}
                        transition={{ delay: 0.6 + i * 0.08, duration: 0.4 }}
                      >
                        <p className="mb-1 text-[10px] font-medium tracking-wide text-zinc-400 uppercase dark:text-zinc-500">
                          {s.label}
                        </p>
                        <p className="text-xl font-semibold tracking-tight text-zinc-950 dark:text-white">{s.value}</p>
                        <p className="mt-0.5 text-[11px] font-medium text-emerald-600 dark:text-emerald-400">
                          {s.delta}
                        </p>
                      </motion.div>
                    ))}
                  </div>

                  <div>
                    <p className="mb-3 text-xs font-semibold tracking-tight text-zinc-900 dark:text-white">
                      Recent notes
                    </p>
                    <div className="space-y-2">
                      {previewNotes.map((n, i) => (
                        <motion.div
                          key={i}
                          className="flex items-center justify-between gap-3 rounded-xl border border-zinc-100 bg-zinc-50 p-3 dark:border-zinc-800 dark:bg-zinc-950"
                          initial={{ opacity: 0, x: -8 }}
                          animate={heroInView ? { opacity: 1, x: 0 } : {}}
                          transition={{ delay: 0.7 + i * 0.1, duration: 0.4 }}
                        >
                          <div className="flex min-w-0 items-center gap-3">
                            <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-zinc-200 dark:bg-zinc-800">
                              <NotebookPen className="h-3.5 w-3.5 text-zinc-600 dark:text-zinc-400" />
                            </div>
                            <div className="min-w-0">
                              <p className="truncate text-[13px] leading-none font-medium text-zinc-900 dark:text-white">
                                {n.text}
                              </p>
                              <p className="mt-1 text-[11px] text-zinc-400 dark:text-zinc-500">
                                confidence {n.confidence}
                              </p>
                            </div>
                          </div>
                          <div className="flex shrink-0 items-center gap-1">
                            <CategoryBadge category={n.category} />
                            {n.uncertain && (
                              <span className="rounded-full bg-amber-100 px-2 py-0.5 text-[11px] font-medium text-amber-800 dark:bg-amber-500/15 dark:text-amber-300">
                                Uncertain
                              </span>
                            )}
                          </div>
                        </motion.div>
                      ))}
                    </div>
                  </div>

                  <div>
                    <p className="mb-3 text-xs font-semibold tracking-tight text-zinc-900 dark:text-white">
                      Notes per category
                    </p>
                    <div className="flex h-20 items-end gap-3 px-1">
                      {bars.map((b, i) => (
                        <div key={b.label} className="flex h-full flex-1 flex-col items-center justify-end gap-1">
                          <motion.div
                            className={`w-full rounded-md ${b.color}`}
                            initial={{ height: 0 }}
                            animate={heroInView ? { height: `${b.value}%` } : {}}
                            transition={{ delay: 0.9 + i * 0.08, duration: 0.6, ease: [0.16, 1, 0.3, 1] }}
                          />
                          <span className="text-[10px] text-zinc-400 dark:text-zinc-500">{b.label}</span>
                        </div>
                      ))}
                    </div>
                  </div>
                </div>
              </div>
            </motion.div>
          </div>
        </div>
      </section>
    </div>
  );
}
