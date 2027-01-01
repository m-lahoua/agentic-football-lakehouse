// Type-check actual synthetic JSON literals against the generated public contracts in memory.
const fs = require("node:fs");
const path = require("node:path");
const ts = require(process.env.TYPESCRIPT_PACKAGE_PATH || "typescript");
const root = path.resolve(__dirname, "..");
const entry = path.join(root, "frontend", "src", "types", "examples.ts");
const examples = {
  "api/accepted": "AnalysisAccepted",
  "api/approval_request": "ApprovalRequest",
  "api/baseline": "CreateAnalysisRequest",
  "api/agentic": "CreateAnalysisRequest",
  "api/completed": "AnalysisStatusResponse",
  "api/progress": "ProgressEvent",
  "dashboards/dashboard": "DashboardSpec",
  "dashboards/single": "DashboardSpec",
  "dashboards/no_data": "DashboardSpec",
  "dashboards/result": "QueryResult",
  "monitoring/benchmarks": "BenchmarkRecord[]",
  "catalog/ready": "AvailabilityResponse",
};
const lines = ['import type * as Contracts from "./contracts";'];
Object.entries(examples).forEach(([file, type], index) => {
  const json = fs.readFileSync(path.join(root, "tests/fixtures", file + ".json"), "utf8");
  lines.push(`const example${index}: Contracts.${type} = ${json};`);
});
const options = { strict: true, noEmit: true, target: ts.ScriptTarget.ES2022, types: [] };
const host = ts.createCompilerHost(options);
const read = host.readFile.bind(host);
const exists = host.fileExists.bind(host);
host.readFile = file => path.resolve(file) === entry ? lines.join("\n") : read(file);
host.fileExists = file => path.resolve(file) === entry || exists(file);
const diagnostics = ts.getPreEmitDiagnostics(ts.createProgram([entry], options, host));
if (diagnostics.length) {
  process.stderr.write(ts.formatDiagnostics(diagnostics, host));
  process.exitCode = 1;
} else {
  console.log(`TypeScript ${ts.version}: ${Object.keys(examples).length} fixture files passed strict type checking.`);
}
