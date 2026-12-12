import { useRef } from "react";
import { Link } from "react-router-dom";
import { motion, useInView } from "motion/react";
import { ArrowRight, Brain, Pencil, Search, Server, ShieldCheck, Tags } from "lucide-react";

import Hero4 from "@/components/ui/hero4";
import { Logo } from "@/components/logo";

const features = [
  {
    icon: Tags,
    title: "Sorted as you type",
    body: "Every note goes to Study, Money, Travel or Shopping. A small model trained for this sorted 88% of notes it had never seen correctly.",
  },
  {
    icon: Brain,
    title: "Honest when unsure",
    body: "If no category is likely enough, the note is marked Uncertain instead of quietly filed in the wrong place.",
  },
  {
    icon: Search,
    title: "Search by meaning",
    body: "Search “travelling” and find “Reach the railway station for our trip”. Notes that are only close show up as Possibly related.",
  },
  {
    icon: Pencil,
    title: "Fix a category",
    body: "One click to correct a wrong category. Corrections are kept and can teach the next version of the model.",
  },
  {
    icon: ShieldCheck,
    title: "Private accounts",
    body: "Your notes belong to your account. Passwords are hashed, and repeated wrong passwords are slowed down.",
  },
  {
    icon: Server,
    title: "Built to share the load",
    body: "Several servers can run behind a load balancer with one PostgreSQL database, so one server going down doesn't stop you.",
  },
];

const steps = [
  { n: "1", title: "Create an account", body: "Pick a username and a strong password. It takes ten seconds." },
  { n: "2", title: "Write a note", body: "Type it the way you'd say it. It's filed straight away, with how sure the model was." },
  { n: "3", title: "Find it later", body: "Filter by category, or search in your own words." },
];

function Section({ id, eyebrow, title, children }: { id: string; eyebrow: string; title: string; children: React.ReactNode }) {
  const ref = useRef<HTMLDivElement>(null);
  const inView = useInView(ref, { once: true, margin: "-80px 0px" });
  return (
    <section id={id} className="scroll-mt-20 py-20 md:py-24" ref={ref}>
      <div className="mx-auto max-w-7xl px-5 sm:px-8">
        <motion.div
          initial={{ opacity: 0, y: 16 }}
          animate={inView ? { opacity: 1, y: 0 } : {}}
          transition={{ duration: 0.5, ease: [0.16, 1, 0.3, 1] }}
          className="mb-12 max-w-2xl"
        >
          <p className="mb-3 text-xs font-semibold tracking-wide text-zinc-400 uppercase dark:text-zinc-500">{eyebrow}</p>
          <h2 className="text-3xl font-semibold tracking-[-0.02em] text-zinc-950 md:text-4xl dark:text-white">{title}</h2>
        </motion.div>
        <motion.div
          initial={{ opacity: 0, y: 16 }}
          animate={inView ? { opacity: 1, y: 0 } : {}}
          transition={{ duration: 0.5, delay: 0.15, ease: [0.16, 1, 0.3, 1] }}
        >
          {children}
        </motion.div>
      </div>
    </section>
  );
}

const card =
  "rounded-2xl border border-zinc-200 bg-white p-6 dark:border-zinc-800 dark:bg-zinc-900";

export default function Landing() {
  return (
    <div className="min-h-svh bg-white dark:bg-zinc-950">
      <Hero4 />

      <div className="border-t border-zinc-100 dark:border-zinc-900">
        <Section id="features" eyebrow="Features" title="Everything a notebook should do for you">
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {features.map((f) => (
              <div key={f.title} className={card}>
                <div className="mb-4 flex size-9 items-center justify-center rounded-lg bg-zinc-100 dark:bg-zinc-800">
                  <f.icon className="size-4 text-zinc-700 dark:text-zinc-300" />
                </div>
                <h3 className="mb-1.5 font-semibold tracking-tight text-zinc-950 dark:text-white">{f.title}</h3>
                <p className="text-sm leading-relaxed text-zinc-500 dark:text-zinc-400">{f.body}</p>
              </div>
            ))}
          </div>
        </Section>
      </div>

      <div className="bg-zinc-50 dark:bg-zinc-900/40">
        <Section id="how-it-works" eyebrow="How it works" title="Three steps, no setup">
          <div className="grid gap-4 md:grid-cols-3">
            {steps.map((s) => (
              <div key={s.n} className={card}>
                <span className="mb-4 flex size-8 items-center justify-center rounded-full bg-zinc-950 text-sm font-semibold text-white dark:bg-white dark:text-zinc-950">
                  {s.n}
                </span>
                <h3 className="mb-1.5 font-semibold tracking-tight text-zinc-950 dark:text-white">{s.title}</h3>
                <p className="text-sm leading-relaxed text-zinc-500 dark:text-zinc-400">{s.body}</p>
              </div>
            ))}
          </div>
        </Section>
      </div>

      <Section id="search" eyebrow="Search" title="Find notes by what they mean">
        <div className="grid gap-4 lg:grid-cols-2">
          <div className={card}>
            <div className="mb-4 flex items-center gap-2 rounded-lg border border-zinc-200 px-3 py-2 text-sm dark:border-zinc-800">
              <Search className="size-4 text-zinc-400" />
              <span className="text-zinc-950 dark:text-white">travelling</span>
            </div>
            <div className="space-y-2">
              <div className="flex items-center justify-between gap-3 rounded-xl bg-zinc-50 p-3 text-sm dark:bg-zinc-950">
                <span className="text-zinc-900 dark:text-white">Reach the railway station at 7 AM for our trip.</span>
                <span className="shrink-0 text-xs text-emerald-600 dark:text-emerald-400">match · 0.39</span>
              </div>
              <p className="pt-2 text-[11px] font-semibold tracking-wide text-zinc-400 uppercase">Possibly related</p>
              <div className="flex items-center justify-between gap-3 rounded-xl bg-zinc-50 p-3 text-sm opacity-80 dark:bg-zinc-950">
                <span className="text-zinc-900 dark:text-white">Next week trip to Goa</span>
                <span className="shrink-0 text-xs text-zinc-500">0.28</span>
              </div>
            </div>
            <p className="mt-3 text-xs text-zinc-400 dark:text-zinc-500">Neither note contains the word “travelling”. Real results from the app.</p>
          </div>
          <div className="space-y-4 text-zinc-500 dark:text-zinc-400">
            <p className="leading-relaxed">
              Plain word search only finds notes that share your words. Smart Notes turns every note into a list of
              numbers that captures its meaning, so “travelling” finds trips, trains and hotels.
            </p>
            <p className="leading-relaxed">
              Strong matches are listed first. Notes that are only somewhat close are shown separately as{" "}
              <span className="font-medium text-zinc-900 dark:text-white">Possibly related</span>, so a weak match is
              never passed off as a sure one.
            </p>
          </div>
        </div>
      </Section>

      <div className="bg-zinc-50 dark:bg-zinc-900/40">
        <Section id="api" eyebrow="API" title="Also usable from code">
          <div className="grid gap-4 lg:grid-cols-2">
            <pre className="overflow-x-auto rounded-2xl bg-zinc-950 p-6 text-[13px] leading-relaxed text-zinc-100 dark:border dark:border-zinc-800">
{`POST /classify
{"text": "Pay the electricity bill"}

→ {"category": "Money",
   "uncertain": false,
   "confidence": 0.96, ...}`}
            </pre>
            <div className="space-y-4 text-zinc-500 dark:text-zinc-400">
              <p className="leading-relaxed">
                The same model is available as a small JSON API. <code className="text-zinc-900 dark:text-white">/classify</code>{" "}
                needs no account; the notes API uses a login token.
              </p>
              <p className="leading-relaxed">
                Every endpoint is described at{" "}
                <a href="/docs" className="font-medium text-zinc-900 underline-offset-4 hover:underline dark:text-white">
                  /docs
                </a>
                , and <code className="text-zinc-900 dark:text-white">/health</code> reports the model, the database and
                which server answered.
              </p>
            </div>
          </div>
        </Section>
      </div>

      <section className="py-20 md:py-24">
        <div className="mx-auto max-w-3xl px-5 text-center sm:px-8">
          <h2 className="mb-4 text-3xl font-semibold tracking-[-0.02em] text-zinc-950 md:text-4xl dark:text-white">
            Start writing. We'll do the filing.
          </h2>
          <p className="mb-8 text-zinc-500 dark:text-zinc-400">Free, private to your account, and ready in seconds.</p>
          <div className="flex flex-col justify-center gap-3 sm:flex-row">
            <Link
              to="/register"
              className="inline-flex items-center justify-center gap-2 rounded-xl bg-zinc-950 px-5 py-2.5 text-sm font-medium text-white transition-colors hover:bg-zinc-800 dark:bg-white dark:text-zinc-950 dark:hover:bg-zinc-100"
            >
              Create account <ArrowRight className="size-4" />
            </Link>
            <Link
              to="/login"
              className="inline-flex items-center justify-center rounded-xl border border-zinc-200 px-5 py-2.5 text-sm font-medium text-zinc-700 transition-colors hover:bg-zinc-50 dark:border-zinc-800 dark:text-zinc-300 dark:hover:bg-zinc-900"
            >
              Sign in
            </Link>
          </div>
        </div>
      </section>

      <footer className="border-t border-zinc-100 py-8 dark:border-zinc-900">
        <div className="mx-auto flex max-w-7xl flex-col items-center justify-between gap-4 px-5 text-sm text-zinc-500 sm:flex-row sm:px-8 dark:text-zinc-400">
          <Logo />
          <div className="flex gap-5">
            <a href="/docs" className="hover:text-zinc-950 dark:hover:text-white">API docs</a>
            <a href="/health" className="hover:text-zinc-950 dark:hover:text-white">Health</a>
          </div>
          <span>Smart Notes Assistant</span>
        </div>
      </footer>
    </div>
  );
}
