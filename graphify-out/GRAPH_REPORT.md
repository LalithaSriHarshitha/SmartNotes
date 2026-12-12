# Graph Report - smart-notes-assistant  (2026-12-12)

## Corpus Check
- 120 files · ~76,100 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 8 file(s) not represented in the graph (top: .csv 4, (none) 3, .joblib 1)

## Summary
- 868 nodes · 1924 edges · 42 communities (31 shown, 11 thin omitted)
- Extraction: 96% EXTRACTED · 4% INFERRED · 0% AMBIGUOUS · INFERRED: 85 edges (avg confidence: 0.89)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `fb87a580`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- .connect
- asyncio
- benchmark_v2.py
- NoteClassifier
- Database
- app.py
- password_problems
- NoteClassifier
- balancer.py
- benchmark_v4.py
- re
- package.json
- notes-app.tsx
- auth.py
- compilerOptions
- components.json
- test_auth.py
- compilerOptions
- JsonNoteStore
- Smart Notes Assistant (Version 4)
- Version 2: what changed and why
- Requirement: Sign up and its validation
- Version 4: many servers, one database, and learning from users
- RESULTS
- Version 3: semantic search
- Requirement: Search (keyword, meaning, no match, clearing)
- 2️⃣ Requirement Validation Summary
- AI_WORKFLOW
- Requirement: Access control: the workspace needs a login
- Requirement: Profile panel
- tsconfig.json
- Requirement: Add and classify notes
- Requirement: Filter by category
- Requirement: Fix a category and delete notes
- Requirement: Sign in
- CLAUDE.md
- .claude/CLAUDE.md

## God Nodes (most connected - your core abstractions)
1. `NoteClassifier` - 43 edges
2. `NoteStore` - 31 edges
3. `cn()` - 27 edges
4. `Database` - 25 edges
5. `UserStore` - 23 edges
6. `NotesApp()` - 19 edges
7. `compilerOptions` - 18 edges
8. `retrain()` - 16 edges
9. `open_database()` - 16 edges
10. `search()` - 16 edges

## Surprising Connections (you probably didn't know these)
- `2. One delegated task` --references--> `NoteClassifier`  [INFERRED]
  AI_WORKFLOW.md → smart_notes/classifier.py
- `An important property of the data` --references--> `template_key()`  [INFERRED]
  RESULTS.md → smart_notes/data.py
- `Files` --references--> `semantic_scores()`  [INFERRED]
  VERSION3.md → smart_notes/search.py
- `2. User accounts` --references--> `password_problems()`  [INFERRED]
  VERSION2.md → smart_notes/auth.py
- `Files` --references--> `open_database()`  [INFERRED]
  VERSION4.md → smart_notes/db.py

## Import Cycles
- None detected.

## Communities (42 total, 11 thin omitted)

### Community 1 - "asyncio"
Cohesion: 0.07
Nodes (49): run_test(), run_test(), run_test(), run_test(), run_test(), run_test(), run_test(), run_test() (+41 more)

### Community 2 - "benchmark_v2.py"
Cohesion: 0.31
Nodes (5): concurrency_test(), main(), run_writers(), search_speed(), make_note()

### Community 3 - "NoteClassifier"
Cohesion: 0.06
Nodes (29): classify(), main(), main(), Error analysis (final model, all 3 distinct mistakes), clean_corrections(), evaluate(), _key(), main() (+21 more)

### Community 6 - "app.py"
Cohesion: 0.06
Nodes (25): add_note(), classify(), client_address(), correct_note(), Correction, Credentials, current_user(), delete_note() (+17 more)

### Community 10 - "NoteClassifier"
Cohesion: 0.26
Nodes (8): lifespan(), UserStore, NoteClassifier, NoteStore, test_migrate_v1_json_keeps_ids_and_advances_counter(), test_parallel_processes_lose_nothing(), test_parallel_threads_get_unique_ids_and_lose_nothing(), test_saved_note_survives_reload()

### Community 12 - "balancer.py"
Cohesion: 0.07
Nodes (12): Balancer, create_app(), main(), serve(), main(), healthy_servers(), make_client(), test_a_request_that_fails_midway_is_not_sent_twice() (+4 more)

### Community 13 - "benchmark_v4.py"
Cohesion: 0.07
Nodes (28): auth_headers(), cluster_measurements(), failover(), fresh_database(), main(), rate_limit(), start_servers(), wait_up() (+20 more)

### Community 14 - "re"
Cohesion: 0.07
Nodes (19): main(), no_overlap(), run(), Prediction, load_starter_notes(), Embedder, from_blob(), _load_once() (+11 more)

### Community 17 - "package.json"
Cohesion: 0.06
Nodes (41): dependencies, clsx@^2.1.1, @radix-ui/react-avatar@^1.3.4, @radix-ui/react-label@^2.1.20, @radix-ui/react-slot@^1.5.3, react@^19.3.1, react-dom@^19.3.1, tailwind-merge@^3.7.3 (+33 more)

### Community 18 - "notes-app.tsx"
Cohesion: 0.06
Nodes (66): class-variance-authority@^0.7.1, lucide-react@^1.91.0, motion@^15.0.2, react-router-dom@^7.18.7, CATEGORY_STYLE, CategoryBadge(), Logo(), Avatar (+58 more)

### Community 22 - "auth.py"
Cohesion: 0.19
Nodes (8): AuthError, hash_password(), _now(), _token_hash(), TooManyAttempts, UsernameTaken, verify_password(), test_hash_and_verify()

### Community 25 - "compilerOptions"
Cohesion: 0.10
Nodes (19): compilerOptions, allowImportingTsExtensions, jsx, lib, module, moduleDetection, moduleResolution, noEmit (+11 more)

### Community 27 - "components.json"
Cohesion: 0.12
Nodes (16): aliases, components, hooks, lib, ui, utils, iconLibrary, rsc (+8 more)

### Community 30 - "test_auth.py"
Cohesion: 0.05
Nodes (24): auth(), backend(), client(), db(), db_path(), login_headers(), pytest_sessionstart(), _reset_postgres() (+16 more)

### Community 33 - "compilerOptions"
Cohesion: 0.14
Nodes (13): compilerOptions, allowImportingTsExtensions, lib, module, moduleDetection, moduleResolution, noEmit, skipLibCheck (+5 more)

### Community 36 - "Smart Notes Assistant (Version 4)"
Cohesion: 0.15
Nodes (13): 10. Limitations, 11. Scaling plan, 1. Install, 2. Train the model (optional: a trained model is included), 3. Start the app and the API, 4. Load the 12 sample notes (N001–N012), 5. Using the app, 6. The `/classify` API (+5 more)

### Community 39 - "Version 2: what changed and why"
Cohesion: 0.22
Nodes (8): test_search_cache_never_returns_stale_results(), 1. SQLite instead of the JSON file, 3. Several server processes, 4. Search index cache, 5. Tests, Limitations of Version 2, Summary, Version 2: what changed and why

### Community 43 - "Requirement: Sign up and its validation"
Cohesion: 0.18
Nodes (11): Requirement: Sign up and its validation, Test TC003 Signs up and lands in a private workspace with a new note, Test TC004 Create an account and enter the workspace, Test TC005 Sign up and add a classified note, Test TC028 Show password rule feedback while signing up, Test TC032 Reject a duplicate username during sign up, Test TC034 Reject a password confirmation mismatch during sign up, Test TC039 Sign up from the landing page (+3 more)

### Community 44 - "Version 4: many servers, one database, and learning from users"
Cohesion: 0.18
Nodes (11): 1. PostgreSQL, 2. Several servers behind a load balancer, 3. Login rate limiting, 4. Users correct the model, and retraining is gated, 5. New web design, Limitations, Measured: `python benchmark_v4.py`, SQLite vs PostgreSQL with many writers (+3 more)

### Community 45 - "RESULTS"
Cohesion: 0.22
Nodes (9): An important property of the data, Dataset and training, Limitations, Metrics (validation dataset only), Notes that fit no category, RESULTS, Search evaluation, What I tried to fix, and whether it worked (+1 more)

### Community 47 - "Version 3: semantic search"
Cohesion: 0.20
Nodes (10): Cut-off trade-off (development set), Files, How the model and cut-offs were chosen: a separate development set, Model comparison (development set, 12 starter notes), Results, Speed and size, Tests (`tests/test_semantic_search.py`, 9 new, 52 in total), The fix: sentence embeddings (+2 more)

### Community 52 - "Requirement: Search (keyword, meaning, no match, clearing)"
Cohesion: 0.22
Nodes (9): Requirement: Search (keyword, meaning, no match, clearing), Test TC016 Searches notes by keyword and returns relevant matches, Test TC017 Search notes by meaning and clear the search, Test TC018 Searches notes by meaning and shows related results, Test TC020 Clears search to restore the full notes list, Test TC033 Clear a search to restore the full list, Test TC035 Shows a no-match message when search finds nothing, Test TC044 Show a no-match state for search (+1 more)

### Community 57 - "2️⃣ Requirement Validation Summary"
Cohesion: 0.29
Nodes (7): 2️⃣ Requirement Validation Summary, Requirement: Light and dark theme, Requirement: Log out, Test TC012 Log out and return to the public landing page, Test TC013 Log out from the workspace, Test TC037 Toggle theme and keep the workspace usable, Test TC038 Remember the selected theme across the app

### Community 58 - "AI_WORKFLOW"
Cohesion: 0.33
Nodes (5): 1. Tools, 2. One delegated task, 3. Problems caught, and how each fix was checked, AI_WORKFLOW, Time spent

### Community 60 - "Requirement: Access control: the workspace needs a login"
Cohesion: 0.33
Nodes (6): Requirement: Access control: the workspace needs a login, Test TC001 Redirect unauthenticated visitors to sign in, Test TC002 Redirect unauthenticated visitors to sign in before entering the workspace, Test TC009 Redirects unauthenticated visitors away from the workspace, Test TC010 Redirect unauthenticated users to sign in before opening the workspace, Test TC011 Return to sign in after session loss

### Community 61 - "Requirement: Profile panel"
Cohesion: 0.33
Nodes (6): Requirement: Profile panel, Test TC022 Opens the profile panel and can log out back to the public landing page, Test TC027 Open profile details and then log out, Test TC029 Open the profile panel and view account details, Test TC030 Open and close the profile panel, Test TC036 Close the profile panel and return to the workspace

### Community 62 - "tsconfig.json"
Cohesion: 0.40
Nodes (4): compilerOptions, paths, files, references

### Community 65 - "Requirement: Add and classify notes"
Cohesion: 0.40
Nodes (5): Requirement: Add and classify notes, Test TC007 Persist a new note with predicted category, Test TC015 Add a low-confidence note with an uncertain flag, Test TC021 Load the starter example notes, Test TC043 Block empty note submission

### Community 67 - "Requirement: Filter by category"
Cohesion: 0.50
Nodes (4): Requirement: Filter by category, Test TC014 Filter notes by category, Test TC024 Filter notes to uncertain items, Test TC031 Return from a filtered view to the full list

### Community 68 - "Requirement: Fix a category and delete notes"
Cohesion: 0.50
Nodes (4): Requirement: Fix a category and delete notes, Test TC019 Correct a note category, Test TC023 Corrects a note category and marks it as fixed, Test TC025 Deletes a note from the workspace

### Community 69 - "Requirement: Sign in"
Cohesion: 0.50
Nodes (4): Requirement: Sign in, Test TC006 Signs in from the landing page and reaches the private workspace, Test TC008 Sign in and open the notes workspace, Test TC026 Reject invalid sign in credentials

## Knowledge Gaps
- **11 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `TestSprite AI Testing Report (MCP)` connect `asyncio` to `2️⃣ Requirement Validation Summary`?**
  _High betweenness centrality (0.096) - this node is a cross-community bridge._
- **Are the 16 inferred relationships involving `NoteClassifier` (e.g. with `2. One delegated task` and `lifespan()`) actually correct?**
  _`NoteClassifier` has 16 INFERRED edges - model-reasoned connections that need verification._
- **Should `asyncio` be split into smaller, more focused modules?**
  _Cohesion score 0.06720263863121007 - nodes in this community are weakly interconnected._
- **Why does `2️⃣ Requirement Validation Summary` connect `2️⃣ Requirement Validation Summary` to `Requirement: Add and classify notes`, `asyncio`, `Requirement: Filter by category`, `Requirement: Fix a category and delete notes`, `Requirement: Sign in`, `Requirement: Sign up and its validation`, `Requirement: Search (keyword, meaning, no match, clearing)`, `Requirement: Access control: the workspace needs a login`, `Requirement: Profile panel`?**
  _High betweenness centrality (0.093) - this node is a cross-community bridge._
- **Should `NoteClassifier` be split into smaller, more focused modules?**
  _Cohesion score 0.05754475703324808 - nodes in this community are weakly interconnected._
- **Why does `NoteClassifier` connect `NoteClassifier` to `benchmark_v2.py`, `NoteClassifier`, `JsonNoteStore`, `app.py`, `benchmark_v4.py`, `re`, `test_notes.py`, `AI_WORKFLOW`?**
  _High betweenness centrality (0.056) - this node is a cross-community bridge._
- **Should `app.py` be split into smaller, more focused modules?**
  _Cohesion score 0.05587808417997097 - nodes in this community are weakly interconnected._