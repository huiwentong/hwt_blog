import { test } from "node:test";
import assert from "node:assert/strict";
import { matchPath, paths, listPath } from "../src/routes.ts";

test("public channel links and pagination", () => {
  for (const [page, path] of Object.entries(paths)) {
    assert.equal(matchPath(path).page, page);
  }
  assert.equal(listPath(1), "/articles");
  assert.deepEqual(matchPath(listPath(2)), { page: "articles", number: 2 });
  assert.deepEqual(matchPath("/articles/34"), { page: "article", id: 34 });
  assert.deepEqual(matchPath("/focus/archive"), { page: "focus" });
});

test("standalone reports, API and invalid links stay native", () => {
  for (const path of ["/focus/7", "/api/focus/7", "/articles/0", "/articles/abc", "/missing"]) {
    assert.equal(matchPath(path), undefined);
  }
});
