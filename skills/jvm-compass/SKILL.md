---
name: jvm-compass
description: Manual-only skill - run it only when the user types /jvm-compass. Understand and learn a Spring Boot or Quarkus codebase (Java or Kotlin). "map" mode builds or updates a clickable offline HTML code map (modules, classes, every function, who calls what, APIs, jobs, Kafka/messaging, plain-English descriptions) and finds the code a user story touches. "mentor" mode teaches the framework with the project's own code - explains annotations and errors, lessons, practice tasks, quizzes, learning log.
argument-hint: "[map|mentor] [deep] [what you want]"
disable-model-invocation: true
model: sonnet
effort: medium
---

# JVM Compass

Two tools for developers who must find their way in a Spring Boot or Quarkus codebase (Java, Kotlin or both) that they don't know yet:

| Mode | What it does | Instructions |
|---|---|---|
| **map** | Scans the code and builds one offline HTML page: system → module → class → function → calls → full flow, with plain-English descriptions, an API/jobs index, guided flows and "what changed". Also answers "which code does this user story touch?" | [references/code-map.md](references/code-map.md) |
| **mentor** | A patient senior teammate that teaches Spring Boot / Quarkus / Kotlin with the project's own code: explanations, learning notes, lessons, practice, code review, error explanations, quizzes, learning log | [references/mentor.md](references/mentor.md) |

`$SKILL` below means the folder that contains this SKILL.md.

## 0. Only run when the user started it

This skill runs **only** when the user started it explicitly: by typing `/jvm-compass`, or (in tools without slash commands) by naming the skill, e.g. "use jvm-compass to …".

If you loaded this file on your own because a request looked related (a Spring or Quarkus question, a request about a code map, a stack trace…), **stop here**. Do not follow these instructions, do not run the scripts, and do not create `.project-map/` or a learning log. Answer the request normally. You may mention once that `/jvm-compass` exists.

The skill is active only for the request it was started with. Don't keep using its modes (for example the mentor's learning notes) in later requests unless the user starts it again.

## 1. Pick the mode

Arguments given to the skill: `$ARGUMENTS`

(If the line above still shows a literal `$ARGUMENTS` placeholder, your tool did not fill it in. Treat it as empty and use the user's message instead.)

Read the **first word** of the arguments:

| First word | Mode |
|---|---|
| `map`, `code-map`, `scan`, `update`, `story`, `contracts` | **map** (`contracts`: go to step 1b of the map instructions and review or add service contracts) |
| `mentor`, `learn`, `teach`, `lesson`, `explain`, `quiz`, `practice`, `review`, `error` | **mentor** |

The rest of the arguments is the request, e.g. `map update` or `mentor what is @Transactional?`.

**Models.** The skill runs on Sonnet at medium effort (frontmatter), whatever model the session uses: that is enough for nearly everything it does, at about half the cost of Opus. Map mode hands the bulk description work to cheaper subagents (Haiku for the simple tier, which is nearly all items). If the arguments contain the word **`deep`** (e.g. `/jvm-compass story deep …`), the user wants the strongest analysis: start a subagent with model `opus` for the hard part of the request (the story analysis, the business flows, the complex description tier, or a stubborn error in mentor mode), and say that deep mode costs noticeably more. Tools that don't support these settings simply use their current model.

If there are no arguments, or the first word is none of the above, decide from the request the user started the skill with:
- **map:** create, update or continue the code map; add a flow; "where is X implemented", "what calls X", "which code does this story touch", "give me an overview of this project".
- **mentor:** "what is / why / how does …" about the framework, an annotation, a concept or a stack trace; "teach me", "quiz me", "give me an exercise", "review my code so I learn".
- Both apply (e.g. "help me with this story, I'm new to Quarkus"): do the work in **map** mode and add the mentor's short learning notes (mentor mode 2).
- Still unclear: ask one short question, map or mentor?

## 2. Follow that mode's instructions

Read the instruction file for the chosen mode **in full** (from the table above, relative to `$SKILL`) and follow it. Only read the other file if the task needs both modes.

## Rules for both modes

- **Never modify the project's source code** unless the user explicitly asks for a change.
- **Local only.** The scripts use the Python standard library, make no network calls and write only to `<project>/.project-map/`. They may read contract jars from the local Maven repository, never download anything. The learning log lives in the user's home folder, never in the company repo unless the user asks.
- **Detect the stack first** (build files and imports): Spring Boot or Quarkus, Java or Kotlin or both, the framework version, and `javax.*` or `jakarta.*`. Use the right words and examples for that stack.
- The two modes share data: if `.project-map/data.json` and `descriptions.json` exist, mentor mode uses them to find examples, callers and flows quickly.
- Write in the language the user writes to you in.
