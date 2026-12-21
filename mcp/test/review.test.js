import test from "node:test";
import assert from "node:assert/strict";
import worker from "../src/worker.js";
import { tools, codes } from "../src/review.js";

const env = { REQUESTS: { limit: async () => ({ success: true }) } };
const args = {
  access: "camera",
  target: "app",
  evidence: "reachable_release_call",
  sourceKey: "present",
  builtKey: "absent",
};
const perm = (patch) =>
  tools.check_permission_evidence.run({ ...args, ...patch });
const reason = (category, reasons, owner = "app") =>
  tools.check_privacy_reasons.run({ owner, category, reasons });
test("A dependency is not a reachable access and the archive takes precedence", () => {
  assert.equal(perm({}).result, "blocker");
  assert.equal(perm({}).mismatch, true);
  assert.equal(
    perm({ builtKey: "present", sourceKey: "absent" }).result,
    "key_present",
  );
  assert.equal(perm({ evidence: "dependency_only" }).result, "warning");
  assert.equal(perm({ builtKey: "unknown" }).result, "manual_check");
  assert.equal(perm({ target: "extension" }).result, "warning");
  assert.equal(
    perm({ access: "microphone", builtKey: "empty" }).result,
    "blocker",
  );
});
test("Check all 17 reasons and distinguish owner, category and actual use", () => {
  assert.equal(new Set(codes).size, 17);
  for (const code of codes) {
    const row = reason("UserDefaults", [code], "sdk").checks[0];
    assert.equal(
      reason(row.category, [code], "sdk").result,
      "verify_actual_use",
    );
  }
  assert.equal(
    reason("UserDefaults", ["CA92.1", "E174.1"]).checks[1].category,
    "DiskSpace",
  );
  assert.equal(
    reason("FileTimestamp", ["0A2A.1"]).checks[0].status,
    "sdk_wrapper_only",
  );
  assert.equal(reason("DiskSpace", []).result, "no_reason_supplied");
});
test("Reject undeclared inputs including message bodies and unsupported codes", () => {
  for (const [name, valid] of Object.entries({
    check_privacy_reasons: {
      category: "UserDefaults",
      owner: "app",
      reasons: ["CA92.1"],
    },
    check_permission_evidence: args,
    plan_rejection_response: {
      issue: "reviewer_access",
      evidence: "ambiguous",
    },
  })) {
    const schema = tools[name].inputSchema;
    assert.ok(schema.safeParse(valid).success);
    assert.ok(!schema.safeParse({ ...valid, message: "private" }).success);
    for (const k of Object.keys(valid))
      assert.ok(!schema.safeParse({ ...valid, [k]: "arbitrary" }).success);
  }
  assert.equal(
    tools.check_privacy_reasons.inputSchema.safeParse({
      category: "UserDefaults",
      owner: "app",
      reasons: ["ZZZZ.9"],
    }).success,
    false,
  );
});
test("No appeal by default, no speculative fix", () => {
  const plan = tools.plan_rejection_response.run;
  assert.equal(
    plan({ issue: "similarity", evidence: "insufficient" }).path,
    "collect_evidence",
  );
  assert.equal(
    plan({ issue: "pricing_in_metadata", evidence: "confirmed_defect" }).path,
    "fix",
  );
  assert.equal(
    plan({ issue: "reviewer_access", evidence: "verified_behavior" }).path,
    "clarify",
  );
});
const call = (body, headers = {}, bindings = env) =>
  worker.fetch(
    new Request("https://example.com/mcp", {
      method: "POST",
      headers: {
        Accept: "application/json, text/event-stream",
        "Content-Type": "application/json",
        ...headers,
      },
      body,
    }),
    bindings,
  );
const rpc = (method, params = {}) =>
  JSON.stringify({ jsonrpc: "2.0", id: 2, method, params });
test("Origin, body, throttling and verification response", async () => {
  assert.equal(
    (await call("{}", { Origin: "https://bad.invalid" })).status,
    403,
  );
  assert.equal((await call(" ".repeat(33000))).status, 413);
  assert.equal(
    (
      await call(
        "{}",
        {},
        { REQUESTS: { limit: async () => ({ success: false }) } },
      )
    ).status,
    429,
  );
  const challenge = new Request(
    "https://example.com/.well-known/openai-apps-challenge",
  );
  assert.equal((await worker.fetch(challenge, env)).status, 404);
  assert.equal(
    await (
      await worker.fetch(challenge, { ...env, OPENAI_CHALLENGE: "sample" })
    ).text(),
    "sample",
  );
});
test("Discover and call through MCP without a session", async () => {
  const list = await (await call(rpc("tools/list"))).json();
  assert.equal(list.result.tools.length, 3);
  for (const t of list.result.tools) {
    assert.equal(t.annotations.readOnlyHint, true);
    assert.equal(t.annotations.openWorldHint, false);
    assert.equal(t.annotations.destructiveHint, false);
    assert.equal(t.inputSchema.additionalProperties, false);
  }
  const invoke = async (input) =>
    (
      await (
        await call(
          rpc("tools/call", {
            name: "check_permission_evidence",
            arguments: input,
          }),
        )
      ).json()
    ).result;
  assert.equal((await invoke(args)).structuredContent.result, "blocker");
  const bad = await invoke({ ...args, file: "SHOULD_NEVER_BE_ECHOED" });
  assert.equal(bad.isError, true);
  assert.ok(!JSON.stringify(bad).includes("SHOULD_NEVER_BE_ECHOED"));
});
