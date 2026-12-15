// Copia literal de fileProblem (csv-workspace.tsx) y de los límites (lib/limits.ts) a fileProblem.ts.
import { readFileSync, writeFileSync } from "node:fs";
const web = "C:/Users/alex_/Projects/dataflow-ai/apps/web/src";
const src = readFileSync(`${web}/features/ingestion/csv-workspace.tsx`, "utf8");
const start = src.indexOf("export function fileProblem");
let depth = 0, end = start;
for (let i = src.indexOf("{", start); i < src.length; i++) {
  if (src[i] === "{") depth++;
  if (src[i] === "}") { depth--; if (depth === 0) { end = i + 1; break; } }
}
const limits = readFileSync(`${web}/lib/limits.ts`, "utf8").split("\n").filter((l) => /MAX_UPLOAD_(BYTES|LABEL) =/.test(l)).join("\n");
writeFileSync("fileProblem.ts", `${limits}\n\n${src.slice(start, end)}\n`);
console.log("extraída:", end - start, "caracteres");
