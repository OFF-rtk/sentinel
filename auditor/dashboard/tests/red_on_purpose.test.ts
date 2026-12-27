import { expect, test } from "vitest";

test("red_on_purpose", () => {
  console.log("this must not be in the public log");
  expect("the dashboard").toBe("broken");
});
