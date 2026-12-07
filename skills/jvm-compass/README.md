# jvm-compass

Find your way in a Spring Boot or Quarkus codebase (Java, Kotlin or both), and learn the framework while you work. One skill, two modes:

- **map:** builds a clickable, offline HTML map of the codebase: modules → classes → functions → calls → full flows, with plain-English descriptions, an API/jobs index, guided flows and "what changed" tracking. Also finds the code a user story touches.
- **mentor:** teaches Spring Boot / Quarkus / Kotlin with your own project's code: explanations, learning notes, lessons, hint-based practice, error explanations, quizzes and a personal learning log (`~/jvm-compass/learning-log.md`).

It only runs when you start it yourself: `/jvm-compass map …` or `/jvm-compass mentor …` (with no mode word, it picks the mode from the rest of your request). The assistant never starts it on its own (`disable-model-invocation: true`).

- `SKILL.md`: entry point; picks the mode from the argument or the request
- `references/code-map.md`: instructions for map mode
- `references/describing.md`: the description loop and writing rules (also given to the worker subagents)
- `references/mentor.md`: instructions for mentor mode
- `scripts/check_python.py`: verifies Python 3.8+ is available (map mode stops if not)
- `scripts/scan.py`: parses the Java code (incremental, stdlib only, offline)
- `scripts/scan_kotlin.py`: the Kotlin parser used by `scan.py` for `.kt` files
- `scripts/contracts.py`: finds, records and reads OpenAPI service contracts (files, jars, local Maven repo)
- `scripts/describe.py`: manages descriptions in batches; also `endpoints` and `trace` helpers
- `scripts/build.py`: writes `.project-map/project-map.html`
- `assets/viewer.html`: the page template
- `mise.toml`: pins the Python version when you use [mise](https://mise.jdx.dev)

See the [main README](../../README.md) for screenshots, install and usage.
