# Map mode: the code map

(Part of the jvm-compass skill. `$SKILL` is the skill folder, the one containing `SKILL.md`.)

Turns a Spring Boot or Quarkus codebase (Java, Kotlin or both) into **one offline HTML page** that someone who does not know the code can click through:

**Whole system → module → class → single function → everything it calls (and who calls it) → full flow trace**, with a short plain-English description on every box, plus pages for all APIs/jobs, guided business flows and "what changed since last time".

Running the skill again **updates** the same page: only changed files are re-parsed and only new or changed functions get new descriptions.

## Ground rules

- **Local only.** The scripts use the Python standard library, make no network calls and write only to `<project>/.project-map/`. Besides the project they only read, never change, the local Maven repository (`~/.m2/repository`, or the one set in `~/.m2/settings.xml`) for service-contract jars the user pointed to. The HTML page loads nothing from the internet.
- **Never modify the project's source code.** Read it, never edit, format or "fix" it.
- Descriptions are written by you (Claude) from the code. They are stored in `.project-map/descriptions.json` on the user's machine.
- Scripts live in `$SKILL/scripts/`. Run them with the interpreter chosen in step 0 (`$PY`). Python 3.8+ is required.

## Files it keeps in `<project>/.project-map/`

| File | What it is |
|---|---|
| `data.json` | Scan result: classes, functions, calls, APIs, triggers, changes |
| `cache.json` | Per-file parse cache (makes re-runs fast) |
| `config.json` | Project settings the team may commit, e.g. where the service contracts are (step 1b) |
| `descriptions.json` | Plain-English descriptions + the code hash each was written for |
| `flows.json` | Guided business flows (written by you) |
| `history.json` | One line per scan that found changes |
| `project-map.html` | **The page the user opens** |

## Workflow (first run and every update are the same steps)

### 0. Check Python (always, before anything else)
Pick the interpreter, then verify it:
1. If `mise` is on the PATH, run `mise -C $SKILL which python`. If that prints a path, use that path as `$PY`. It is the Python pinned in `$SKILL/mise.toml`.
2. Otherwise use `python3` as `$PY` (on Windows: `python`, or `py -3`).
3. Run `$PY $SKILL/scripts/check_python.py`.

If the check exits with a non-zero code, or no interpreter is found at all: **stop. Do not run any other step.** Show the user the message the check printed, which says the version it found and how to fix it. If `mise` is installed but its Python is missing, suggest `mise install` in `$SKILL`. If mise says the config file is not trusted, ask the user to run `mise trust $SKILL/mise.toml`. Do not install Python yourself unless the user asks you to.

Use `$PY` in every command below.

### 1. Find the project root
The folder containing the root `pom.xml` / `build.gradle` (or the repo root holding several services). If the user's folder holds several unrelated repos, ask which one. Multi-module builds and several microservices in one repo are handled automatically.

### 1b. Service contracts (first run, or when the user asks)
Many projects define their APIs in OpenAPI / Swagger files and let a generator write the Java interfaces and REST clients. Then the URLs, verbs and the API designers' descriptions are only in those contracts, and controllers just `implements XxxApi`. Reading the contracts gives the map its endpoints and names the outside APIs the code calls.

Check what is recorded:
```bash
$PY $SKILL/scripts/contracts.py status <root>
```
- Shows recorded sources (or "this project has no service contracts"): continue with step 2. Mention any `!` problems to the user (e.g. a jar version missing from the local Maven repository: suggest building once).
- "Not asked yet": **ask the user**, but look first so the question is concrete:
  ```bash
  $PY $SKILL/scripts/contracts.py discover <root>
  ```
  It lists spec files in the repo (`files`), specs a build unpacked (`unpacked`), the generator's `<inputSpec>` entries in pom.xml, contract-like artifacts in the local Maven repository (`maven`) and version properties from pom.xml (`versionProperties`). Use it to propose sources: an `inputSpec` like `${project.build.directory}/service-contracts/${artifactId}/${version}/contracts/x/y.yaml` usually means "this artifact, this file inside it", and a property such as `x-contracts.version` is the version to use as `${x-contracts.version}`.

  Ask one question (with AskUserQuestion if available): *Does this project use OpenAPI service contracts?* Options: use the ones found (list them briefly), add others (a folder or file in the repo, a Maven artifact `group:artifact:version`, a jar file), "no contracts", or "not now". If the controllers implement interfaces that don't exist in the source code (`implements OrdersApi`), say so: that is the typical sign of generated contracts.

  Then record the answer, one source per call. `add` reads the source first and refuses it, with the reason, if nothing can be read:
  ```bash
  $PY $SKILL/scripts/contracts.py add <root> --path src/main/resources/openapi
  $PY $SKILL/scripts/contracts.py add <root> --maven 'com.acme:api-contracts:${api-contracts.version}' --spec '*/orders-service.yaml'
  $PY $SKILL/scripts/contracts.py add <root> --jar libs/partner-api.jar
  $PY $SKILL/scripts/contracts.py none <root>      # "no contracts": recorded, not asked again
  ```
  Use `--spec` (a glob inside the folder or jar) when a jar holds many APIs, so only the project's ones are read. Prefer `${property}` versions from `versionProperties` over fixed versions, so the map follows version updates. "Not now": record nothing; ask again on the next run.

Never ask again once something is recorded, unless the user asks (`/jvm-compass map contracts`, "add a contract", "the endpoints are missing"). The file is `.project-map/config.json`; suggest that the team commits it so nobody is asked again.

### 2. Scan
```bash
$PY $SKILL/scripts/scan.py <root>
```
Options: `--framework auto|spring|quarkus` (auto-detected from the build file and imports; only changes the page's wording, both frameworks' annotations are always understood), `--exclude generated,legacy-batch` (skip path parts, e.g. generated code), `--group-by package|name` (override how modules are formed), `--base-package com.acme`, `--no-snippets` (don't embed code in the page), `--include-tests`.

Read the printed summary to the user in one or two lines (classes, functions, APIs, modules, Spring Boot or Quarkus version, Java version, and on re-runs what changed). If a large share of classes is generated code (MyBatis generator, OpenAPI, protobuf), suggest re-running with `--exclude`.

### 3. Write descriptions (the batch loop)
```bash
$PY $SKILL/scripts/describe.py status <root>
```
`status` shows what is left, split into two **tiers**:
- **simple:** all classes, and functions of normal length, whatever their layer (controllers, services and listeners included). A small, fast model describes these well: in a blind test on a Spring Boot project, Haiku described service, listener and client functions as accurately as Sonnet, naming the same side effects.
- **complex:** long functions (30+ lines) and functions with several outside calls, then at the end the modules and the app overview. Those need a model that keeps much code, or many class descriptions, in view at once. Usually well under 10% of the items.

**Scope.** Default `--scope core` = every class, plus functions of controllers, services, listeners, jobs, clients, filters, error handlers and components (skipping tiny private helpers and plain getters/setters). Everything else gets an automatic summary in the page from its name and Javadoc. `--scope all` also covers repositories' custom queries, mappers, config and all private helpers.

**Big codebases.** If more than ~600 items are pending on a first run, tell the user the number and ask: describe everything now, or only `--scope core` now and the rest later ("continue the code map descriptions")? Whichever they choose, build the page (step 5) as soon as the first batches are saved so they can start using it, and rebuild at the end.

**Who writes the descriptions.** The workers follow [describing.md](describing.md), which has the loop and the writing rules.
- **If you can start subagents with a model of your choice** (Claude Code's Agent tool, `model` parameter), don't describe in this conversation. Start the workers **at the same time**, each with a self-contained prompt that gives `$PY`, `$SKILL`, `<root>`, the tier, the shard, a worker name, the batch size, the maximum number of batches, the scope, the language the user writes in, and says: "Read `$SKILL/references/describing.md` and follow it."

  | Worker | Model | Arguments | Max batches |
  |---|---|---|---|
  | simple-1 | `haiku` | `--tier simple --shard 1/2 --name simple-1 --limit 60` | 4 |
  | simple-2 | `haiku` | `--tier simple --shard 2/2 --name simple-2 --limit 60` | 4 |
  | complex | `sonnet` (`opus` in deep mode) | `--tier complex --name complex --limit 20` | 4 |

  With fewer than ~300 simple items pending, start one simple worker without `--shard`. All can run at once: each uses its own batch files, the shards never pick the same items, and `apply` locks `descriptions.json` while it saves.

  **Keep each worker short.** A worker stops after its maximum number of batches and says whether items are left. Then start a **new** worker with the same arguments; never send more work to the old one. Its whole conversation is re-read on every step, so a long-lived worker costs more with each batch (in a real run this was ~80% of the total cost), and Haiku is billed at a higher rate once a prompt passes 100K tokens. Four batches keep a worker well below that.

  The complex worker stops early with "Nothing for tier 'complex' right now" while simple items are still pending; modules and the app overview come only after both tiers are done. So when the simple tier is empty, start the complex worker once more (same arguments) to write the modules and the overview. Skip a worker whose tier has nothing to do.
- **Otherwise** (other tools, or subagents not available): run the loop from [describing.md](describing.md) yourself with `--tier all` and the default file names (drop `--name`).

Workers reply with one line each. Report progress to the user from `describe.py status`, not from the workers' text.

### 4. Business flows (first run, and when asked)
Flows are guided walkthroughs (Next/Back) of the journeys that matter most.
```bash
$PY $SKILL/scripts/describe.py endpoints <root>            # all APIs, jobs, listeners
$PY $SKILL/scripts/describe.py trace <root> "OrderController#placeOrder" --depth 5
```
Pick the 3–8 most important journeys (main create/submit APIs, key jobs and listeners, anything crossing services). For each, follow the trace and keep the 5–12 steps a newcomer needs, skipping trivial ones. Write `.project-map/flows.json`:
```json
[{"id": "place-order", "title": "Customer places an order", "summary": "From 'Place order' to confirmation email",
  "steps": [{"m": "<exact function id>", "text": "What happens at this step, in plain words."}]}]
```
On update runs, `build.py` reports flows whose steps disappeared. Fix those flows, and add a flow if an important new API or job appeared. Keep existing flows otherwise.

### 5. Build the page
```bash
$PY $SKILL/scripts/build.py <root> [--title "Readable app name"]
```
Tell the user where `project-map.html` is and that they can open it by double-clicking (any browser, works offline). On the first run, suggest adding `.project-map/` to `.gitignore` (ask before editing it). The team may also choose to commit `descriptions.json` and `flows.json` so everyone shares them.

### 6. Finish
Report briefly: what was scanned, how many descriptions were written or updated, flows added, anything left pending, and the path to the page. On updates, lead with what changed (new / changed / removed functions).

## Updating later
Same commands. `scan.py` re-parses only changed files and records the change set, `describe.py pending` returns only new or changed items, and `build.py` regenerates the page. Descriptions whose code changed are flagged "may be out of date" in the page until they are rewritten.

## Helping with a user story
When the user describes a story or asks "where would I change X", use the map data instead of reading the whole repo:
1. Search `descriptions.json` and `describe.py endpoints` output for the business words in the story.
2. `describe.py trace` the matching APIs, jobs or listeners.
3. Answer with the flow in plain words, then the functions likely to change (`Class.function()`, file:line), similar existing features to copy, and risks (transactions, Kafka consumers, other services calling it). Point to the page location, e.g. `project-map.html#/t/<url-encoded function id>` or `#/c/<class id>/<function id>`.

## What the scanner understands (and its limits)
- **Service contracts:** OpenAPI 3 / Swagger 2 in YAML or JSON, from folders, files, jars or Maven artifacts. A controller method gets its endpoint, and the contract's summary, from the operation whose generated name matches: tag `order-items` → interface `OrderItemsApi`, `operationId` → method name (or the generator's path+verb name when there is no `operationId`); controllers that don't implement the interface directly are matched by a unique method name. Calls on a field whose type is a generated client (`OrdersApi`) are shown as calls to that outside API. Summaries are shown as descriptions until you write better ones.
- **Spring:** stereotypes and naming: controllers, services (interface → single implementation is followed automatically), JPA/Mongo/MyBatis repositories (Spring Data queries like `findByStatusAndCreatedAtBefore` are explained automatically), Feign clients (linked to the matching API in another service of the same repo), `@Scheduled`, `@KafkaListener`/JMS/Rabbit/`@EventListener`, filters, `@ControllerAdvice`, entities, DTOs, Lombok classes.
- Outside calls via `KafkaTemplate`, `RestTemplate`, `WebClient`, `JdbcTemplate`, `JavaMailSender`, Redis, Mongo, AWS SDK, etc. Topic or URL literals are captured when written inline.
- **Quarkus:** JAX-RS resources (`@Path` + `@GET`/`@POST`/…, class- and method-level paths), reactive routes (`@Route`/`@RouteBase`), CDI beans (`@ApplicationScoped`, `@Singleton`, `@RequestScoped`, `@Inject`), Panache repositories (`PanacheRepository`, `PanacheRepositoryBase`, Mongo variants) and active-record entities (`PanacheEntity`; `Order.findById`, `order.persist()` are shown as built-in queries), MicroProfile REST clients (`@RegisterRestClient`, linked like Feign clients), `@Scheduled(every=…/cron=…)`, SmallRye Reactive Messaging (`@Incoming`, `Emitter` with its `@Channel` name), Vert.x `@ConsumeEvent`, CDI observers (`@Observes StartupEvent` etc.), `ExceptionMapper`/`@ServerExceptionMapper`, `ContainerRequestFilter`/`@ServerRequestFilter`, `@ConfigMapping`, `@QuarkusMain`. Outside calls via `Mailer`, `EventBus`, reactive SQL pools, Redis/Mongo clients.
- **Kotlin:** `.kt` files are parsed alongside `.java` (mixed projects work, calls are linked across both languages). Constructor injection (`class X(private val repo: Repo)`), properties, data classes, `object`/`companion object` (`Order.findPending()` is found in the companion), expression bodies, top-level functions (shown as a `FileNameKt` class, like the Kotlin compiler names them), `?.`/`!!` calls, `@field:` annotation targets, Panache Kotlin (`PanacheCompanion`). Types the code leaves to inference are only known when written (`val x: Order = …`) or for constructor calls (`val x = Order(…)`), so calls on inferred locals, extension functions and scope functions (`let`, `apply`) are linked less often than in Java.
- Not supported: Groovy, Scala, Kotlin script files (`.kts`). Calls made through reflection, AOP aspects / CDI interceptors, Spring events picked up by type, lambdas stored in variables, or interfaces with several implementations may not be linked. Say so if the user asks why a call is missing. Line numbers come from the scanned version of each file.
