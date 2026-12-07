# JVM Compass

**Understand a big Spring Boot or Quarkus codebase (Java or Kotlin) in minutes, and learn the framework while you work.**

One [Agent Skill](https://agentskills.io), **[`jvm-compass`](skills/jvm-compass)**, for AI coding assistants (Claude Code, GitHub Copilot agent mode, and other tools that support `SKILL.md` skills). It has two modes:

| Mode | What it does |
|---|---|
| 🗺️ **map** (`/jvm-compass map`) | Scans your Spring Boot **or Quarkus** project (Java, Kotlin or both) and builds **one offline, clickable HTML map**: modules → classes → every function → who calls it → what it calls → full flow, with a plain-English description on every box. Run it again and it updates only what changed and shows you what's new. |
| 🎓 **mentor** (`/jvm-compass mentor`) | A patient "senior teammate" that teaches Spring Boot, Quarkus and Kotlin **using your own project's code**: explains annotations and errors, gives short lessons and practice tasks, quizzes you, and keeps a learning log. |

Built for developers who join an old enterprise project, don't know Spring Boot or Quarkus (yet), and still have to pick up user stories next week.

Forked from [Prakashchandra-007/spring-boot-ai-skills](https://github.com/Prakashchandra-007/spring-boot-ai-skills), which had the map and the mentor as two separate Spring Boot skills.

![System map](docs/screenshots/01-system-map.png)

> 🟣 **Quarkus too:** the code map understands JAX-RS resources, CDI beans, Panache, MicroProfile REST clients, SmallRye messaging and the Quarkus scheduler. The framework is detected automatically. Try it on [`examples/demo-quarkus-shop`](examples/demo-quarkus-shop).

> 🟪 **Kotlin too:** `.kt` files are parsed next to `.java` files, and mixed projects work. Try it on [`examples/demo-kotlin-shop`](examples/demo-kotlin-shop).

> 👉 **Try it without installing anything:** download [`examples/demo-shop-code-map.html`](examples/demo-shop-code-map.html) and open it in your browser. It's the map generated for the small demo project in [`examples/demo-shop`](examples/demo-shop).

---

## Contents
- [What the code map looks like](#what-the-code-map-looks-like)
- [Install](#install)
- [How to use](#how-to-use)
- [Privacy: what stays on your machine](#privacy-what-stays-on-your-machine)
- [Run the scripts without AI](#run-the-scripts-without-ai)
- [What it understands and its limits](#what-it-understands-and-its-limits)
- [FAQ](#faq)

---

## What the code map looks like

### 1. The whole system at a glance
Each box is a business area (module). Arrows mean "uses". Hover to see dependencies, click to open. Orange **changed** labels show what changed since the last scan.

![System map](docs/screenshots/01-system-map.png)

### 2. Inside a module
Classes laid out by role: **entry points** (APIs, timer jobs, message listeners) → **business logic** → **data & connectors** → **data shapes**. Dashed boxes are classes from other modules this one talks to.

![Module view](docs/screenshots/02-module-view.png)

### 3. Function level: follow every call
Pick a function and see **who calls it** (left), **what it calls in code order** (right), and what *those* call. Everything is clickable, so you can walk through the code without opening files. The side panel explains the function, its API URL or schedule, special annotations like `@Transactional`, and lets you open it in VS Code / IntelliJ.

![Function view](docs/screenshots/03-function-view.png)

### 4. Trace a full flow
"Trace the full flow" shows everything a function sets in motion as an expandable tree: database calls, Kafka messages, outside APIs and, in microservices, **calls into other services** through Feign clients.

![Flow trace](docs/screenshots/04-flow-trace.png)

### 5. Every API, job and outside connection
One page with every endpoint, every `@Scheduled` job and message listener (with "every day at 02:00" style schedules), and every call to an outside system.

![APIs and jobs](docs/screenshots/05-apis-and-jobs.png)

### 6. Guided business flows
Step-by-step walkthroughs of the most important journeys ("Customer places an order"). Each step jumps to the real function on the map.

![Guided flow](docs/screenshots/06-guided-flow.png)

### 7. What changed since last time
Run the skill again after pulling new code: new, changed and removed classes and functions are listed and highlighted on the map.

| What changed page | A changed function, with its code |
|---|---|
| ![What changed](docs/screenshots/07-what-changed.png) | ![Changed function](docs/screenshots/08-changed-function-with-code.png) |

### 8. Search everything
Search class names, function names, API paths and descriptions (press `/`).

![Search](docs/screenshots/09-search.png)

---

## Install

Requirements: **Python 3.8+** for map mode (standard library only, no `pip install`; mentor mode needs no Python), and an AI coding assistant that supports Agent Skills.

**Upgrading from the old skills?** Delete `spring-boot-code-map` and `spring-boot-mentor` from your skills folder, so the assistant doesn't see two versions. Existing `.project-map/` folders keep working; the first scan re-parses all files once.

The skill checks the Python version first (`scripts/check_python.py`). If no suitable Python is found, it stops and tells you how to fix it instead of failing halfway.

### Python with mise (optional)
If you use [mise](https://mise.jdx.dev), the skill uses the Python pinned in `skills/jvm-compass/mise.toml` (3.12). Install it once, in the installed skill folder:
```bash
cd ~/.claude/skills/jvm-compass    # or wherever you copied the skill
mise trust && mise install
mise -C ~/.claude/skills/jvm-compass which python   # what the skill will use
```
Without mise, the skill uses `python3` from your PATH.

Working on this repository? The root `mise.toml` pins the same Python and has tasks:
```bash
mise install
mise run check-python   # verify the Python version
mise run demos          # scan + build the maps of all three demo projects
```

### Claude Code
```bash
git clone https://github.com/dle-labs/quarkus-spring-boot-boot-ai-skills.git

# for all your projects
mkdir -p ~/.claude/skills
cp -r quarkus-spring-boot-boot-ai-skills/skills/* ~/.claude/skills/

# ...or only for one project (run inside that project)
mkdir -p .claude/skills
cp -r /path/to/quarkus-spring-boot-boot-ai-skills/skills/* .claude/skills/
```

### GitHub Copilot (VS Code agent mode, Visual Studio, Copilot CLI)
```bash
# for all your projects
mkdir -p ~/.copilot/skills
cp -r quarkus-spring-boot-boot-ai-skills/skills/* ~/.copilot/skills/

# ...or only for one project
mkdir -p .github/skills
cp -r /path/to/quarkus-spring-boot-boot-ai-skills/skills/* .github/skills/
```
Then open Copilot Chat in **Agent** mode. (Copilot also picks up skills in `.claude/skills`.) Allow it to run the Python commands when it asks.

### Claude app / other tools
Zip the skill folder `skills/jvm-compass` and upload it wherever your tool accepts skills, or copy it into the skills folder your agent reads. Any agent that supports the [Agent Skills standard](https://agentskills.io) can use the folder as-is.

> **Windows:** use `python` or `py` instead of `python3`, and `%USERPROFILE%\.claude\skills` (or `.copilot\skills`) instead of `~/...`.

---

## How to use

Open your assistant **inside your Spring Boot or Quarkus project** and start the skill yourself:

```
/jvm-compass map <what you want>
/jvm-compass mentor <what you want>
/jvm-compass <what you want>        # no mode word: the skill picks the mode from your request
```

**It never starts on its own.** The skill is marked `disable-model-invocation: true`, so in Claude Code the assistant can't load it by itself, even if your question is about Spring, Quarkus or a code map. It only runs when you type `/jvm-compass`, and only for that request. Tools without slash commands may ignore that setting; there, name the skill ("use jvm-compass in map mode to …"). As a second safeguard, the skill's instructions tell the assistant to stop if it loaded the skill without being asked.

### Code map (map mode)
| You type | What happens |
|---|---|
| `/jvm-compass map create the code map` | Scans the code, writes descriptions, adds guided flows, builds `.project-map/project-map.html` |
| `/jvm-compass map update` | Re-scans only changed files, describes only new/changed functions, rebuilds the page, tells you what changed |
| `/jvm-compass map continue the descriptions` | For big projects: describes the next batch of functions |
| `/jvm-compass map add a flow for refunds` | Adds a guided walkthrough |
| `/jvm-compass story <paste the user story>` | Uses the map to show the flow, the functions you'll likely change, similar code to copy, and risks |

Then open **`.project-map/project-map.html`** in any browser (double-click it, no server needed).

**Tip:** add `.project-map/` to your `.gitignore`. Teams that want to share the descriptions can commit `.project-map/descriptions.json`, `.project-map/flows.json` and `.project-map/config.json`.

### Service contracts (OpenAPI)
Many projects define their APIs in OpenAPI files and let a generator write the Java interfaces and REST clients. The controllers then only `implements OrdersApi`, and the URLs and verbs exist only in the contract. Without the contracts, such endpoints are missing from the map.

On the first map run the skill looks for contracts: spec files in the repo, `<inputSpec>` entries of the generator in `pom.xml`, and contract artifacts in your local Maven repository. It shows what it found and **asks you** which ones to use, or where else to look. Answers can be a folder or file, a Maven artifact `group:artifact:version` (versions like `${my-contracts.version}` come from your pom.xml), or a jar. They are saved in `.project-map/config.json`, so nobody is asked again. Commit the file to share it.

With contracts, controller methods get their endpoints and the API designers' summaries, and calls through generated clients show up as calls to the named outside API. Run `/jvm-compass map contracts` to review or change the setup later.

```json
{"contracts": [
  {"path": "src/main/resources/openapi"},
  {"maven": "com.acme:api-contracts:${api-contracts.version}", "spec": "*/orders-service.yaml"}
]}
```
Only local files are read; nothing is downloaded. If a contract version isn't in your local Maven repository yet, build the project once (`mvn generate-sources`).

### Mentor (mentor mode)
| You type | What happens |
|---|---|
| `/jvm-compass mentor what is @Transactional and why is it used here?` | Explanation in simple words, with where *your* project uses it, what the framework does behind the scenes, and common mistakes |
| `/jvm-compass mentor teach me something` | A short lesson from the roadmap + a small practice task in your codebase |
| `/jvm-compass practice` | A real task with hints (not the answer), then a friendly review of your code |
| `/jvm-compass error <paste the stack trace>` | The line that matters, what it means, the likely cause in your code, the fix |
| `/jvm-compass quiz` | 5 questions built from your own project |

When you start the skill for a story (e.g. `/jvm-compass help me with this story, I'm new to Quarkus: …`), it also adds 2-3 short "Learning notes" about the framework or Kotlin concepts you're touching. It teaches whatever your project uses (Spring Boot or Quarkus, Java or Kotlin). Your progress goes in `~/jvm-compass/learning-log.md` (outside the company repo; an existing `~/spring-boot-learning/learning-log.md` keeps being used).

### Models and cost
The skill doesn't need the most expensive model. In Claude Code it is set up like this:

| Work | Model |
|---|---|
| The skill itself (map steps, flows, user stories, mentor) | **Sonnet**, medium effort, set in the skill's frontmatter for the `/jvm-compass` turn, whatever your session uses |
| Descriptions of classes and ordinary functions, whatever their layer (nearly all items) | Two **Haiku** worker subagents, each taking half |
| Descriptions of long functions (30+ lines) or functions with several outside calls, modules, the app overview | **Sonnet** worker subagent |
| `deep` in the request, e.g. `/jvm-compass story deep …` | **Opus** subagent for the hard part (story analysis, flows, complex descriptions, a stubborn error) |

The description workers run at the same time, and each stops after four batches so a fresh one takes over: a long-lived worker re-reads its growing conversation on every step, which made up most of the cost before. Want a different default? Change `model:` in `skills/jvm-compass/SKILL.md` (e.g. `opus`, or `inherit` to use your session's model). Other tools ignore these settings and use their current model.

What it costs is mostly the first description run; updates later only describe new or changed code. A rough estimate for a project with ~1,500 Java files (≈3,800 items in the default scope), at API list prices: about **$2–4** with these defaults, compared with $20–35 if everything runs on Opus. Check `describe.py status` for your own numbers. On a Claude Pro/Max/Team plan you pay no per-token price; the run counts against your usage limits instead.

### A good daily workflow
1. Pick a user story.
2. Search the map for the feature, then **trace** the related API or job.
3. Check **who calls** anything you plan to change.
4. Implement with your assistant, using small steps. Use `/jvm-compass mentor …` for anything you don't understand.
5. Run **`/jvm-compass map update`** so the map reflects your changes.

---

## Privacy: what stays on your machine

- The scripts (`scan.py`, `contracts.py`, `describe.py`, `build.py`) use only the Python standard library, **make no network calls**, and write only to `<your project>/.project-map/`. Apart from your project they only read service-contract jars from your local Maven repository, and only the ones you pointed to.
- The generated HTML page is fully self-contained: **no CDN, no tracking, works offline**.
- **Descriptions are written by your AI assistant**, which reads your code to do so, the same way it reads code when you ask it anything else. Check that your company allows that assistant on your codebase. If it doesn't, you can still [run the scripts without AI](#run-the-scripts-without-ai).
- The skill **never modifies your source code**.

---

## Run the scripts without AI

The map works without any AI. Functions then show automatic summaries built from names, Javadoc and Spring Data query names.

```bash
S=/path/to/quarkus-spring-boot-boot-ai-skills/skills/jvm-compass/scripts
python3 $S/scan.py  /path/to/your-project            # add --exclude generated,legacy to skip folders
python3 $S/build.py /path/to/your-project --title "My App"
# open /path/to/your-project/.project-map/project-map.html
```

Useful helpers:
```bash
python3 $S/describe.py status    <project>            # how many descriptions are missing / out of date
python3 $S/describe.py endpoints <project>            # all APIs, jobs and listeners
python3 $S/describe.py trace     <project> "OrderController#placeOrder" --depth 5
python3 $S/contracts.py discover <project>            # find OpenAPI contracts (files, pom.xml, local Maven repo)
python3 $S/contracts.py add      <project> --path src/main/resources/openapi   # or --maven G:A:V / --jar J
python3 $S/contracts.py list     <project>            # operations read from the recorded contracts
```

**Try it on the demos:**
```bash
python3 $S/scan.py examples/demo-shop && python3 $S/build.py examples/demo-shop --title "Demo Shop"
python3 $S/scan.py examples/demo-quarkus-shop && python3 $S/build.py examples/demo-quarkus-shop --title "Demo Quarkus Shop"
python3 $S/scan.py examples/demo-kotlin-shop && python3 $S/build.py examples/demo-kotlin-shop --title "Demo Kotlin Shop"
python3 $S/scan.py examples/demo-contract-shop && python3 $S/build.py examples/demo-contract-shop --title "Demo Contract Shop"
```
The framework is detected from the build file and imports. Pass `--framework spring|quarkus` to `scan.py` to override it (this changes only the page's wording; both frameworks' annotations are always understood).

---

## What it understands and its limits

**Understands:**
- Controllers and endpoints (`@GetMapping`, `@RequestMapping(method=…)`, class-level paths)
- Services, including interface → single implementation (followed automatically)
- JPA / Mongo / MyBatis repositories, with Spring Data query names explained in plain English
- `@Scheduled`, `@KafkaListener`, JMS/Rabbit/`@EventListener`
- Feign clients, linked to the matching API in another service of the same repo
- `KafkaTemplate`, `RestTemplate`, `WebClient`, `JdbcTemplate`, `JavaMailSender`, Redis, Mongo and AWS SDK calls
- Entities, DTOs, Lombok classes, filters, `@ControllerAdvice`
- Multi-module Maven/Gradle builds and several microservices in one repo
- Apps organised by feature *or* by layer (`controller/`, `service/`…)

**Service contracts (OpenAPI 3 / Swagger 2, YAML or JSON):**
- Controllers implementing generated interfaces get their endpoints and summaries from the contract (tag → `XxxApi`, `operationId` → method name, or the generator's name when there is no `operationId`)
- Calls through generated REST clients are shown as calls to the named outside API
- Contracts from repo folders, jars, or Maven artifacts in your local Maven repository

**Kotlin:**
- `.kt` files next to `.java` files; calls are linked across both languages
- Constructor injection, properties, data classes, `object` / `companion object`, expression bodies, top-level functions
- The same Spring and Quarkus annotations as in Java, plus `@field:` use-site targets and Panache Kotlin (`PanacheCompanion`)

**Quarkus:**
- JAX-RS resources (`@Path` + `@GET`/`@POST`/…) and reactive routes (`@Route`, `@RouteBase`)
- CDI beans (`@ApplicationScoped`, `@Singleton`, `@RequestScoped`) wired with `@Inject`
- Panache repositories and active-record entities (`Order.findById(…)`, `order.persist()` shown as built-in queries)
- MicroProfile REST clients (`@RegisterRestClient`), linked to the matching API in another service of the same repo
- `@Scheduled(every = "5m")` / Quartz cron, `@Incoming` channels, `Emitter` + `@Channel`, Vert.x `@ConsumeEvent`, `@Observes StartupEvent`
- `ExceptionMapper` / `@ServerExceptionMapper`, `ContainerRequestFilter` / `@ServerRequestFilter`, `@ConfigMapping`
- `Mailer`, Vert.x `EventBus`, reactive SQL pools, Redis and Mongo clients

**Tested on:** the included Spring (Java), Quarkus (Java) and Spring (Kotlin) demos; [macrozheng/mall](https://github.com/macrozheng/mall) (750 classes, 14k functions, 7 build modules: scan ≈2 s, page opens in <1 s); [sqshq/piggymetrics](https://github.com/sqshq/piggymetrics) (9 microservices, cross-service Feign tracing); [spring-petclinic](https://github.com/spring-projects/spring-petclinic).

**Limits:**
- Java and Kotlin only (not Groovy or Scala).
- In Kotlin, types the code leaves to inference (`val x = repo.load(id)`) are unknown to the parser, so calls on such variables, extension functions and scope functions (`let`, `apply`) are linked less often than in Java.
- It's a fast text-based parser, not a compiler. Calls made via reflection, AOP aspects, events matched by type, lambdas stored in variables, or interfaces with several implementations may not be linked.
- The code shown in the page is capped at 80 lines per function (`--snippet-lines` to change, `--no-snippets` to leave code out).

---

## FAQ

**Does it work with old Spring Boot 1.x/2.x projects?**
Yes. It reads source code, not the runtime, and it flags `javax.*` vs `jakarta.*` so you know which era you're in.

**Does it work with Kotlin?**
Yes. Kotlin and mixed Java/Kotlin projects are scanned the same way. See the limits above for what a text-based parser can't infer.

**Does it work with Quarkus?**
Yes. The code map detects Quarkus from your `pom.xml` / Gradle files and uses Quarkus wording in the page, and the mentor teaches the Quarkus way (CDI, JAX-RS, Panache, Dev Services…).

**How long does the first run take on a big project?**
Scanning takes seconds. Writing descriptions takes longer because the AI reads the code. It does entry points and services first, so the page is useful early, and asks you before describing thousands of functions. Updates afterwards only touch what changed.

**Can my whole team use one map?**
Yes. Commit `descriptions.json` and `flows.json`, and anyone can run `scan.py` + `build.py` to get the same page.

**Does it change my code?**
No. Both modes are read-only for your project. Your assistant only changes code when you ask it to.

---

## Repository layout
```
skills/
  jvm-compass/            SKILL.md (picks the mode), references/ (code-map.md, mentor.md), mise.toml,
                          scripts/ (check_python, scan, scan_kotlin, contracts, describe, build), assets/viewer.html
examples/
  demo-shop/              small fictional Spring Boot shop to try it on
  demo-shop-code-map.html the generated map (open in a browser)
  demo-quarkus-shop/      small fictional Quarkus shop (Panache, REST client, messaging, scheduler)
  demo-kotlin-shop/       small fictional Spring Boot shop written in Kotlin
  demo-contract-shop/     contract-first shop: controllers implement interfaces generated from OpenAPI
docs/screenshots/
mise.toml                 Python + dev tasks for this repo (optional)
```

## Contributing
Issues and pull requests are welcome, especially parser edge cases from real codebases. Please include a small Java snippet that reproduces the problem.

## License
[MIT](LICENSE) © 2026 Prakash ([@Prakashchandra-007](https://github.com/Prakashchandra-007))
