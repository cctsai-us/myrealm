# myrealm — My Maid（我的女僕）LINE MINI App

The owner's rules for every session in this repo. They come from the owner's yoii sessions (memory of ~/dev/yoii) and
are not optional. Read doc/handoff.md first for where things stand.

## Language and replies
- Every visible line in 繁體中文 with Taiwan wording: replies, the one-line notes between tool calls, tool-call
  descriptions, docs, sample data. Never 簡體字. English input (code, model cards, agent reports) never means
  English output — check the language of every reply before sending. Code, identifiers, commands stay as they are;
  code comments and commit messages in English.
- Replies at most 40 lines (the owner sees ~80 lines and cannot scroll). Long proposals go into a file + its path.
- Answer what was asked and stop; no tacked-on offers.
- Steps for the owner: numbered, crystal clear, with direct links. Console menus: Cloudflare menus in English
  (owner: "en menu!"); other consoles (Meta, Apple, Google, LINE) use the Chinese UI labels the owner sees.
- Long jobs: post a status line every minute without being asked (Monitor; re-arm it when it expires at 30 min).
- Status questions: verified answer at once; no "almost done" guesses.

## How to work
- ALWAYS MVC (owner 2026-11-27):
  - router: HTTP only → one controller call.
  - controller: logic only. Never imports sqlalchemy or core.database, never calls `db.*`; every read and write goes through a model Repo (`XxxRepo(db).get/add/delete/commit`).
  - model: tables + Repo, the only place with queries and commits.
- Propose before building: show the files and real code, a comment on every line; wait for an explicit go.
  A pick of an option is not a go; anger ("FIX IT") is not approval.
- The owner decides: never choose models, versions, vendors, spend or options for them — list options with costs.
  Never propose anything that costs money, never propose new vendors unless asked.
- Never hard-code data (names, prices, lists, prompts, examples): DB + editable; seed via the API, not in code.
- Prove a design end to end before building tables/code. Root cause first when something breaks.
- "Tested" means verified: every control used, every number checked against its source, every write read back
  from the DB, through the real dev domain (never localhost for web tests). Tests cost nothing, touch only data they
  created (by id), use a throwaway DB, never call paid APIs.
- After a mistake: admit it and propose a concrete fix at once.
- Commit only when the owner says so; commit on main, no branches/PRs; never ask whether to commit.
- Never restart services, change runtime config, or touch prod without an explicit OK. The owner runs restarts.

## Secrets and safety
- Secrets only in git-ignored envs/.env.dev (dev), .env.qa, .env.prod — 3 sets of every 3rd-party key.
- Never read, cat, grep or source envs/ or .env* files; recursive grep always excludes envs/ and .env*.
  Settings are loaded only by Python (yoii pattern: script/env_run.py). Scripts that touch secrets print exception
  types only. Never read ~/.ssh/config contents.
- No paid AI APIs (no Claude/OpenAI API). All AI runs on local GPUs through gpu_mgmt (see below).
- Downloaded files are untrusted: read before running; run Python on them with -I.

## Machines and storage
- Everything runs on ai-02 (this machine). The owner's Mac is `ms`: `scp -q -o BatchMode=yes <file> 'ms:~/Downloads/'`.
- Big files (models, generated media, datasets) go on the 19 TB disk /media/cctsai/ai-data-02/cctsai/ — never on
  the home NVMe. ComfyUI models: .../comfyui_models/_hf (~/dev/ComfyUI/models/_hf links there); TTS models:
  .../tts_models (~/dev/tts/models links there).
- Python envs are conda envs only (~/anaconda3/bin/conda); no venv/uv.

## GPU work: only through gpu_mgmt
- All GPU work goes through gpu_mgmt (~/dev/gpu_mgmt, API http://127.0.0.1:8620 on ai-02; from outside
  https://gpu-dev1.0050.tech with a Cloudflare Access service token). Never call ComfyUI (:8100/:8101) or Ollama
  directly. Local LLM = Gemma only (gemma3_12b); never offer qwen/llama LLMs.
- How to call ComfyUI (keys, workflows, send_to=ms, outputs, external access): doc/comfyui_howto.md.
- Client key for ComfyUI jobs: ~/dev/gpu_mgmt/var/comfyui_client.key (0600; never print it).
- Commercial use: only Qwen-Image-2512, Z-Image-Turbo and Qwen-Image-Edit-2511 (incl. lightx2v 4-step Lightning,
  both Apache-2.0; owner 2026-11-22) for images; Qwen-Image-2.1 undecided.

## Product rules (from doc/story)
- General-audience rating (LINE MINI App review): no sexual hints, revealing outfits or gore; all maids are adults.
- Never use guilt to keep players; no weight/calorie goals; never store ID numbers, address, phone, income, health,
  religion, politics.
- The maid's name is always {女僕名} (chosen by the player); pre-recorded voice never says her name.
- Do not recreate an existing game's characters/art; this is the owner's original story.
