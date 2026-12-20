// Keep the pinned OpenWebSearch runtime local to this one request.
import { readFileSync } from "node:fs";
console.log = console.info = console.debug = console.warn = console.error;
const { createOpenWebSearchRuntime } = await import(
  "../frontend/node_modules/open-websearch/build/runtime/createRuntime.js"
);
const input = JSON.parse(readFileSync(0, "utf8"));
const { results } = await createOpenWebSearchRuntime().services.search.execute({
  ...input, searchMode: "request",
});
process.stdout.write(JSON.stringify(results));
