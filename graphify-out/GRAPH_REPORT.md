# Graph Report - smart-notes-assistant  (2026-12-12)

## Corpus Check
- 124 files · ~80,163 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 10 file(s) not represented in the graph (top: .csv 5, (none) 3, .joblib 2)

## Summary
- 943 nodes · 2064 edges · 51 communities (43 shown, 8 thin omitted)
- Extraction: 96% EXTRACTED · 4% INFERRED · 0% AMBIGUOUS · INFERRED: 84 edges (avg confidence: 0.89)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `faeb2a6e`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- cn
- asyncio
- dependencies
- test_version4.py
- evaluate_api.py
- train.py
- app.py
- services
- classifier.py
- experiment_embeddings.py
- notes-app.tsx
- _Encoder
- balancer.py
- benchmark_v4.py
- numpy
- retrain.py
- TestSprite AI Testing Report (MCP)
- package.json
- hero4.tsx
- conftest.py
- test_semantic_search.py
- embeddings.py
- NoteStore
- NotesApp
- test_classify_api.py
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
- data.py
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
7. `try_load()` - 18 edges
8. `compilerOptions` - 18 edges
9. `retrain()` - 17 edges
10. `open_database()` - 16 edges

## Surprising Connections (you probably didn't know these)
- `An important property of the data` --references--> `template_key()`  [INFERRED]
  RESULTS.md → smart_notes/data.py
- `2. One delegated task` --references--> `NoteClassifier`  [INFERRED]
  AI_WORKFLOW.md → smart_notes/classifier.py
- `Files` --references--> `semantic_scores()`  [INFERRED]
  VERSION3.md → smart_notes/search.py
- `Error analysis: TF-IDF fallback (all 3 distinct mistakes)` --references--> `explain()`  [INFERRED]
  RESULTS.md → train.py
- `2. User accounts` --references--> `password_problems()`  [INFERRED]
  VERSION2.md → smart_notes/auth.py

## Import Cycles
- None detected.

## Communities (51 total, 8 thin omitted)

### Community 0 - "cn"
Cohesion: 0.19
Nodes (19): Avatar, AvatarFallback, AvatarImage, Card, CardContent, CardDescription, CardFooter, CardHeader (+11 more)

### Community 1 - "asyncio"
Cohesion: 0.07
Nodes (45): run_test(), run_test(), run_test(), run_test(), run_test(), run_test(), run_test(), run_test() (+37 more)

### Community 2 - "dependencies"
Cohesion: 0.10
Nodes (21): dependencies, class-variance-authority@^0.7.1, clsx@^2.1.1, lucide-react@^1.91.0, @radix-ui/react-avatar@^1.3.4, @radix-ui/react-label@^2.1.20, @radix-ui/react-slot@^1.5.3, react@^19.3.1 (+13 more)

### Community 3 - "test_version4.py"
Cohesion: 0.18
Nodes (6): _login(), model_copy(), test_a_successful_login_resets_the_count(), test_limit_is_per_address_behind_a_trusted_proxy(), test_page_addresses_serve_the_web_app(), test_repeated_wrong_passwords_are_blocked()

### Community 4 - "evaluate_api.py"
Cohesion: 0.31
Nodes (4): classify(), main(), main(), load_out_of_scope()

### Community 5 - "train.py"
Cohesion: 0.11
Nodes (11): build_pipeline(), normalize(), KeywordBaseline, load_hard_notes(), MajorityBaseline, template_key(), explain(), main() (+3 more)

### Community 6 - "app.py"
Cohesion: 0.06
Nodes (24): add_note(), classify(), client_address(), correct_note(), Correction, Credentials, current_user(), delete_note() (+16 more)

### Community 7 - "services"
Cohesion: 0.10
Nodes (20): databases, databaseName, name, plan, user, fromDatabase, key, value (+12 more)

### Community 8 - "classifier.py"
Cohesion: 0.11
Nodes (6): emb_only(), lr(), tfidf_plus_emb(), EmbeddingFeatures, normalize_for_embedding(), Prediction

### Community 10 - "notes-app.tsx"
Cohesion: 0.15
Nodes (17): CATEGORY_STYLE, api, ApiError, CATEGORIES, Category, clearToken(), errorMessage(), Note (+9 more)

### Community 11 - "_Encoder"
Cohesion: 0.16
Nodes (5): Embedder, _Encoder, _model_file(), OnnxEmbedder, test_onnx_gives_the_same_vectors_as_pytorch()

### Community 12 - "balancer.py"
Cohesion: 0.07
Nodes (12): Balancer, create_app(), main(), serve(), main(), healthy_servers(), make_client(), test_a_request_that_fails_midway_is_not_sent_twice() (+4 more)

### Community 13 - "benchmark_v4.py"
Cohesion: 0.06
Nodes (28): auth_headers(), cluster_measurements(), failover(), fresh_database(), main(), rate_limit(), start_servers(), wait_up() (+20 more)

### Community 14 - "numpy"
Cohesion: 0.15
Nodes (14): main(), no_overlap(), run(), NoteClassifier, category_scores(), content_words(), hybrid_scores(), _index() (+6 more)

### Community 15 - "retrain.py"
Cohesion: 0.16
Nodes (10): clean_corrections(), evaluate(), _key(), main(), retrain(), load_train(), load_validation(), test_a_candidate_that_is_not_worse_is_deployed_with_a_backup() (+2 more)

### Community 16 - "TestSprite AI Testing Report (MCP)"
Cohesion: 0.50
Nodes (4): 1️⃣ Document Metadata, 3️⃣ Coverage & Matching Metrics, 4️⃣ Key Gaps / Risks, TestSprite AI Testing Report (MCP)

### Community 17 - "package.json"
Cohesion: 0.09
Nodes (27): devDependencies, tailwindcss@^4.3.5, @tailwindcss/vite@^4.3.5, tw-animate-css@^1.4.0, @types/node@^26.6.12, @types/react@^19.3.3, @types/react-dom@^19.3.0, typescript@^7.0.2 (+19 more)

### Community 18 - "hero4.tsx"
Cohesion: 0.13
Nodes (22): motion@^15.0.2, Logo(), bars, Hero4(), navLinks, previewNotes, getToken(), fetchStats() (+14 more)

### Community 19 - "conftest.py"
Cohesion: 0.20
Nodes (8): health(), auth(), backend(), client(), db(), db_path(), pytest_sessionstart(), _reset_postgres()

### Community 20 - "test_semantic_search.py"
Cohesion: 0.23
Nodes (8): search(), test_embedding_is_saved_with_each_note(), test_finds_notes_that_share_no_words_with_the_query(), test_notes_without_embeddings_are_filled_in_on_first_search(), test_related_results_are_weaker_than_matches(), test_travelling_finds_the_goa_trip(), test_unrelated_query_returns_no_strong_results(), test_users_cannot_find_each_others_notes()

### Community 21 - "embeddings.py"
Cohesion: 0.22
Nodes (4): _load_once(), to_blob(), _torch_installed(), try_load()

### Community 22 - "NoteStore"
Cohesion: 0.06
Nodes (24): lifespan(), concurrency_test(), main(), run_writers(), search_speed(), writers(), AuthError, hash_password() (+16 more)

### Community 23 - "NotesApp"
Cohesion: 0.22
Nodes (5): CategoryBadge(), NoteRow(), NotesApp(), addNote(), pct()

### Community 25 - "compilerOptions"
Cohesion: 0.10
Nodes (19): compilerOptions, allowImportingTsExtensions, jsx, lib, module, moduleDetection, moduleResolution, noEmit (+11 more)

### Community 27 - "components.json"
Cohesion: 0.12
Nodes (16): aliases, components, hooks, lib, ui, utils, iconLibrary, rsc (+8 more)

### Community 30 - "test_auth.py"
Cohesion: 0.12
Nodes (8): login_headers(), test_notes_require_login(), test_old_database_gets_display_name_column(), test_profile_shows_name_join_date_and_note_counts(), test_users_cannot_see_or_change_each_others_notes(), test_weak_passwords_are_rejected_with_the_reason(), test_falls_back_to_hybrid_search_when_switched_off(), test_correction_rules()

### Community 33 - "compilerOptions"
Cohesion: 0.14
Nodes (13): compilerOptions, allowImportingTsExtensions, lib, module, moduleDetection, moduleResolution, noEmit, skipLibCheck (+5 more)

### Community 36 - "Smart Notes Assistant (Version 4)"
Cohesion: 0.14
Nodes (14): 10. Limitations, 11. Scaling plan, 1. Install, 2. Train the model (optional: a trained model is included), 3. Start the app and the API, 4. Load the 12 sample notes (N001–N012), 5. Using the app, 6. The `/classify` API (+6 more)

### Community 39 - "Version 2: what changed and why"
Cohesion: 0.20
Nodes (8): test_search_cache_never_returns_stale_results(), 1. SQLite instead of the JSON file, 3. Several server processes, 4. Search index cache, 5. Tests, Limitations of Version 2, Summary, Version 2: what changed and why

### Community 43 - "Requirement: Sign up and its validation"
Cohesion: 0.18
Nodes (11): Requirement: Sign up and its validation, Test TC003 Signs up and lands in a private workspace with a new note, Test TC004 Create an account and enter the workspace, Test TC005 Sign up and add a classified note, Test TC028 Show password rule feedback while signing up, Test TC032 Reject a duplicate username during sign up, Test TC034 Reject a password confirmation mismatch during sign up, Test TC039 Sign up from the landing page (+3 more)

### Community 44 - "Version 4: many servers, one database, and learning from users"
Cohesion: 0.18
Nodes (11): 1. PostgreSQL, 2. Several servers behind a load balancer, 3. Login rate limiting, 4. Users correct the model, and retraining is gated, 5. New web design, Limitations, Measured: `python benchmark_v4.py`, SQLite vs PostgreSQL with many writers (+3 more)

### Community 45 - "RESULTS"
Cohesion: 0.15
Nodes (13): An important property of the data, Dataset and training, Error analysis: final model (3 distinct mistakes), Error analysis: TF-IDF fallback (all 3 distinct mistakes), Fix 1: stop words and character n-grams (TF-IDF), Fix 2: sentence-embedding vectors instead of TF-IDF, Limitations, Metrics (validation dataset only) (+5 more)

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
Cohesion: 0.20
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
- **8 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `TestSprite AI Testing Report (MCP)` connect `TestSprite AI Testing Report (MCP)` to `asyncio`, `2️⃣ Requirement Validation Summary`?**
  _High betweenness centrality (0.088) - this node is a cross-community bridge._
- **Are the 16 inferred relationships involving `NoteClassifier` (e.g. with `2. One delegated task` and `search_speed()`) actually correct?**
  _`NoteClassifier` has 16 INFERRED edges - model-reasoned connections that need verification._
- **Should `asyncio` be split into smaller, more focused modules?**
  _Cohesion score 0.07211646136618141 - nodes in this community are weakly interconnected._
- **Why does `2️⃣ Requirement Validation Summary` connect `2️⃣ Requirement Validation Summary` to `Requirement: Add and classify notes`, `Requirement: Filter by category`, `Requirement: Fix a category and delete notes`, `Requirement: Sign in`, `Requirement: Sign up and its validation`, `TestSprite AI Testing Report (MCP)`, `Requirement: Search (keyword, meaning, no match, clearing)`, `Requirement: Access control: the workspace needs a login`, `Requirement: Profile panel`?**
  _High betweenness centrality (0.085) - this node is a cross-community bridge._
- **Should `dependencies` be split into smaller, more focused modules?**
  _Cohesion score 0.09956709956709957 - nodes in this community are weakly interconnected._
- **Why does `NoteClassifier` connect `numpy` to `JsonNoteStore`, `test_version4.py`, `evaluate_api.py`, `train.py`, `app.py`, `classifier.py`, `benchmark_v4.py`, `retrain.py`, `data.py`, `NoteStore`, `AI_WORKFLOW`?**
  _High betweenness centrality (0.049) - this node is a cross-community bridge._
- **Should `train.py` be split into smaller, more focused modules?**
  _Cohesion score 0.10837438423645321 - nodes in this community are weakly interconnected._