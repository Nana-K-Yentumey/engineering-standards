import assert from "node:assert/strict";
import { test } from "node:test";

import { enroll } from "../src/enroll.js";

test("saves the enrollment and sends a confirmation", async () => {
  const sent = [];
  const enrollment = await enroll(
    { studentId: 1, sessionId: 7, email: "ama@example.com" },
    {
      repository: { save: async (record) => ({ id: 42, ...record }) },
      notifier: { sendConfirmation: async (email) => sent.push(email) },
      logger: { info() {}, warn() {}, error() {} },
    },
  );

  assert.equal(enrollment.id, 42);
  assert.deepEqual(sent, ["ama@example.com"]);
});
