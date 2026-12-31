import { test } from "node:test";
import assert from "node:assert/strict";
import { catalogItem } from "../src/pages/toolCatalog.ts";

const upload = (url, fields = {}) => catalogItem({
  id: 42, name: "新项目", category: "自动识别", description: "", icon: "", url, ...fields,
});

test("Manager H5 uploads keep custom subjects and hide generated file descriptions", () => {
  const page = upload("/api/tools/h5/index-23", {
    name: "视频方案", description: "静态H5页面: index", category: "客户提案",
  });
  assert.equal(page.kind, "page");
  assert.equal(page.topic, "客户提案");
  assert.equal(page.description, "");
  assert.ok(page.keywords.includes("客户提案"));
  assert.equal(upload("https://user.github.io/new/").kind, "page");
  assert.equal(upload("/new.html?ref=1").kind, "page");
});

test("Git clone links open in a browser and keep nested paths", () => {
  for (const host of ["github.com", "gitlab.com", "gitee.com"]) {
    for (const prefix of ["git@" + host + ":", "ssh://git@" + host + "/", "https://" + host + "/"]) {
      const repo = upload(prefix + "user/demo.git");
      assert.equal(repo.kind, host === "github.com" ? "repo" : "git");
      assert.equal(repo.url, "https://" + host + "/user/demo");
      assert.equal(repo.source, "user/demo");
    }
  }
  assert.equal(upload("https://gitlab.com/team/sub/demo.git").source, "team/sub/demo");
  assert.equal(upload("https://github.com.example.org/a/b").kind, "link");
});

test("Existing categories and new automatic topics work together", () => {
  assert.equal(upload("/api/tools/h5/new", { category: "network", name: "AE 视觉包装" }).topic, "视觉设计");
  assert.equal(upload("https://github.com/user/tiny_ding_pr_server").topic, "钉钉集成");
  assert.equal(upload("https://github.com/user/demo").topic, "开发工具");
  assert.equal(upload("/api/tools/h5/new", { description: "外包流程" }).topic, "外包协作");
  assert.equal(upload("/api/tools/h5/new", { category: "database" }).topic, "数据库");
});
