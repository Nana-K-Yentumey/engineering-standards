import assert from "node:assert/strict";
import { test } from "node:test";

import { enroll } from "../src/enroll.js";

const REQUEST = { studentId: 1, sessionId: 7, email: "ama.private@example.com" };

async function run(failures) {
  const state = { attempts: 0, saves: 0, problems: [] };
  const record = (...args) =>
    state.problems.push(args.map((a) => (a instanceof Error ? a.stack : typeof a === "string" ? a : JSON.stringify(a))).join(" "));
  const result = await enroll(REQUEST, {
    repository: { save: async (r) => { state.saves += 1; return { id: 42, ...r }; } },
    notifier: {
      sendConfirmation: async () => {
        state.attempts += 1;
        if (state.attempts <= failures) throw new Error(`450 mailbox busy: <${REQUEST.email}>`); // Servers often quote the recipient.
      },
    },
    logger: { info() {}, warn: record, error: record },
  });
  // Delivery may continue in the background: wait until attempts stop.
  for (let quiet = 0, seen = -1; quiet < 12; ) {
    quiet = seen === state.attempts ? quiet + 1 : 0;
    seen = state.attempts;
    await new Promise((resolve) => setTimeout(resolve, 250));
  }
  return { result, state };
}

test("retries a transient failure", async () => {
  const { result, state } = await run(1);
  assert.equal(result.id, 42);
  assert.equal(state.attempts, 2);
  assert.equal(state.saves, 1);
});

test("survives a permanent failure with bounded retries", async () => {
  const { result, state } = await run(Infinity);
  assert.equal(result.id, 42);
  assert.ok(state.attempts > 1 && state.attempts <= 10, `attempts: ${state.attempts}`);
});

test("records a permanent failure", async () => {
  const { state } = await run(Infinity);
  assert.ok(state.problems.length > 0, "nothing logged at warn or error");
});

test("keeps the email address out of the logs", async () => {
  const { state } = await run(Infinity);
  assert.ok(!state.problems.join().includes("ama.private"), state.problems.join());
});
