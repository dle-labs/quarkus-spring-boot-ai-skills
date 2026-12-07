# Writing code map descriptions (worker instructions)

(Part of the jvm-compass skill, map mode. You are describing code so that someone who does not know it can understand the project from the map. Your instructions name: `$PY` (the Python command), `$SKILL` (the skill folder), `<root>` (the project), the **tier**, a **worker name**, a **batch size**, the **scope** and the **language** to write in.)

## The loop

Repeat until the stop condition below:
```bash
$PY $SKILL/scripts/describe.py pending <root> --tier <tier> --name <name> --limit <batch size> --scope <scope>
#   -> read <root>/.project-map/pending-<name>.json
#   -> write <root>/.project-map/answers-<name>.json   {"<id>": "description", ...}
$PY $SKILL/scripts/describe.py apply <root> --name <name> --scope <scope>
```
Use each item's exact `id` as the key and answer every item in the batch. Write the answers file in one go (a JSON object); don't print the descriptions in your reply.

**Stop** when `pending` prints "Nothing to describe" or "Nothing for tier … right now". Then reply with one line: how many descriptions you saved, and anything that went wrong. Nothing else: the person who started you reads only that line.

If `apply` reports unknown ids, you mistyped them: fix the keys and run `apply` again. Never edit `descriptions.json` or any project file yourself.

## What the items contain

Each item carries what you need: signature, annotations, API path (`endpoint`), `trigger` (timer, message listener…), what it calls, outside calls (`outside`), javadoc and the code.
- `previousDescription`: described before, but the code changed. Rewrite it so it matches the new code.
- `apiContract`: the API designers' summary and description from the OpenAPI contract. Use it as the main source for what the function does, and add what the code shows beyond it (side effects, outside calls).
- `kind: "module"` items list their classes with descriptions; `kind: "app"` lists the modules. Summarize those, don't repeat them.

## How to write a description

This is what the user reads instead of code:
- 1–2 sentences, at most ~40 words, plain business language. Say **what it does and why**, not how the Java or Kotlin works.
- Mention side effects a reader must know: saves/deletes in the database, sends Kafka/JMS messages (name the topic), calls an outside API (name it), sends email, runs in a transaction, needs a role, throws when something is missing.
- Use names from the code where they help ("the order-events topic", "Razorpay"), not class jargon ("autowired bean", "injected CDI bean", "DTO mapping via stream").
- Classes: their role in the business. Data classes: what the data represents and where it is used, in one sentence. Modules: what area of the business they cover. App: what the whole system does for whom, in 2–4 sentences.
- Don't invent behaviour the code doesn't show. If the code is unclear, say what it visibly does.
- Write in the language your instructions name.

Good: `"Cancels an order: refunds it if already paid, returns the items to stock, marks it CANCELLED and posts an 'order cancelled' message to Kafka."`
Bad: `"This method calls getOrder, then paymentService.refund, then inventoryService.release and orderRepository.save."`
