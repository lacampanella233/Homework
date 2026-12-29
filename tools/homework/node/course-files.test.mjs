// AI-assisted offline tests using the installed SDK and fake sessions.
import assert from "node:assert/strict";
import test from "node:test";
import { downloadCourseFile, readCourseFiles } from "./course-files.mjs";
import { createLearnClient } from "./session.mjs";
import { savedClient } from "./saved-reader.mjs";

const course = "代数 1";
const row = {
  kjxxid: "entry", wjid: "stored", bt: "作业 &amp; 练习", kjflid: "cat",
  scsj: "2026-12-10 12:30", wjdx: "512", wjlx: "pdf", ms: "private",
};
const categories = [{ kjflid: "cat", bt: "习题", czsj: row.scsj }];

function server(t, object, rows = categories) {
  const paths = [];
  t.mock.method(globalThis, "fetch", async input => {
    const url = new URL(input);
    paths.push(url.pathname);
    assert.equal(url.searchParams.get("wlkcid"), course);
    if (url.pathname.endsWith("/student/pageList")) {
      if (!rows) return new Response(null, { status: 403 });
      return Response.json({ result: "success", object: { rows } });
    }
    assert.ok(url.pathname.endsWith("/student/kjxxbByWlkcidAndSizeForStudent"));
    return Response.json({ result: "success", object });
  });
  return paths;
}

function client() {
  return createLearnClient({ cookie_header: "JSESSIONID=fake", csrf_token: "fake" });
}

test("only list and category requests, only selection metadata returned", async t => {
  const paths = server(t, [row]);
  assert.deepEqual(await readCourseFiles(client(), course), [{
    entry_id: "entry", file_id: "stored", title: "作业 & 练习", category: "习题",
    uploaded_at: "2026-12-10T12:30:00+08:00", size_bytes: 512, file_type: "pdf",
  }]);
  assert.equal(paths.length, 2);
});

test("an actual empty array is valid", async t => {
  server(t, []);
  assert.deepEqual(await readCourseFiles(client(), course), []);
});

test("missing categories and timestamps preserve manual selection of distinct entries", async t => {
  server(t, [row, { ...row, kjxxid: "other", scsj: "" }], null);
  const files = await readCourseFiles(client(), course);
  assert.deepEqual(files.map(f => f.entry_id), ["entry", "other"]);
  assert.equal(files[0].category, null);
  assert.equal(files[1].uploaded_at, "");
});

test("reject a repeated entry even when its stored file changed", async t => {
  server(t, [row, { ...row, wjid: "replacement" }]);
  await assert.rejects(readCourseFiles(client(), course), /Duplicate/);
});

test("reject missing stored ID", async t => {
  server(t, [{ ...row, wjid: "" }]);
  await assert.rejects(readCourseFiles(client(), course), /Invalid course file metadata/);
});

test("missing student list fails before SDK fallback in manual mode", async t => {
  server(t, undefined);
  await assert.rejects(readCourseFiles(client(), course), { reason: "INVALID_COURSE_FILE_LIST" });
});

test("wrong student list shape fails in saved mode", async t => {
  server(t, { resultsList: [] });
  const { helper } = savedClient({
    credential: { username: "fake", password: "fake", fingerPrint: "fake" },
    session: { csrf_token: "fake" },
  });
  await assert.rejects(readCourseFiles(helper, course), { reason: "INVALID_COURSE_FILE_LIST" });
});

test("a replaced file fails before any download", async t => {
  const paths = server(t, [{ ...row, wjid: "changed" }]);
  await assert.rejects(downloadCourseFile(client(), course, "entry", "stored", "unused"), {
    reason: "COURSE_FILE_CHANGED",
  });
  assert.equal(paths.length, 2);
});
