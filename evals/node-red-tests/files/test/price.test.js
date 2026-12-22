import assert from "node:assert/strict";
import { test } from "node:test";

import { groupPrice } from "../src/price.js";

test("charges the full price for small groups", () => {
  assert.equal(groupPrice(1000, 4), 4000);
});

test("gives groups of five the discount", () => {
  assert.equal(groupPrice(1000, 5), 4500);
});

test("rounds discounted totals", () => {
  assert.equal(groupPrice(333, 7), 2098);
});

test.skip("refuses an empty group", () => {
  assert.throws(() => groupPrice(1000, 0), RangeError);
});
