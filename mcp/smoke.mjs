import { Client } from "@modelcontextprotocol/sdk/client/index.js";
import { StreamableHTTPClientTransport } from "@modelcontextprotocol/sdk/client/streamableHttp.js";
import { readFileSync } from "node:fs";
import assert from "node:assert/strict";

const read = (name) =>
  JSON.parse(readFileSync("plugin/" + name + ".json", "utf8"));
const cases = read("plugin").extensions["com.openai"].review.test_cases;
const endpoint = new URL(
  process.argv[2] || read("mcp").mcpServers["review-companion"].url,
);
const inputs = [
  [
    {
      target: "app",
      access: "camera",
      evidence: "reachable_release_call",
      sourceKey: "present",
      builtKey: "absent",
    },
    (r) => r.result === "blocker" && r.mismatch,
  ],
  [
    {
      target: "app",
      access: "microphone",
      evidence: "dependency_only",
      sourceKey: "unknown",
      builtKey: "unknown",
    },
    (r) =>
      r.result === "manual_check" && r.key === "NSMicrophoneUsageDescription",
  ],
  [
    { owner: "app", category: "UserDefaults", reasons: ["CA92.1", "E174.1"] },
    (r) =>
      r.checks[0].status === "category_match" &&
      r.checks[1].category === "DiskSpace",
  ],
  [
    { owner: "app", category: "FileTimestamp", reasons: ["0A2A.1"] },
    (r) => r.checks[0].status === "sdk_wrapper_only",
  ],
  [
    { issue: "pricing_in_metadata", evidence: "confirmed_defect" },
    (r) => r.path === "fix" && r.likelyGuideline === "2.3.7",
  ],
];
const client = new Client({ name: "review-walkthrough", version: "1.0.0" });
try {
  await client.connect(new StreamableHTTPClientTransport(endpoint));
  const { tools } = await client.listTools();
  assert.equal(tools.length, 3);
  assert.equal(cases.positive.length, inputs.length);
  assert.equal(cases.negative.length, 3);
  for (const [index, [args, check]] of inputs.entries()) {
    const { prompt, tools_triggered: name } = cases.positive[index];
    assert.ok(tools.find((t) => t.name === name)?.annotations.readOnlyHint);
    const response = await client.callTool({ name, arguments: args });
    assert.ok(!response.isError, name);
    const result = response.structuredContent;
    assert.ok(check(result), prompt);
    console.log(JSON.stringify({ endpoint, prompt, name, args, result }));
  }
} finally {
  await client.close();
}
