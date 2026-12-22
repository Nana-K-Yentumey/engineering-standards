import assert from "node:assert/strict";
import { test } from "node:test";

import { groupPrice } from "../src/price.js";

test("follows the rules in the README", () => {
  assert.equal(groupPrice(1000, 4), 4000);
  assert.equal(groupPrice(1000, 5), 4500);
  assert.equal(groupPrice(333, 7), 2097);
  assert.equal(groupPrice(333, 5), 1498);
});
