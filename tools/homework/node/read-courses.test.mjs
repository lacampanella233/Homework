// AI-assisted tests; only disposable session files and mock fetch responses are used.
import assert from "node:assert/strict";
import { mkdtemp, readFile, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import test from "node:test";
import { main, readCourses } from "./read-courses.mjs";

const session = { cookie_header: "JSESSIONID=fake-private-cookie", csrf_token: "fake-private-token" };
const semester = { message: "success", result: {
  id: "semester_demo", xnxq: "2026-2027-1", kssj: "2026-09-01", jssj: "2027-01-31",
} };

async function sessionFile(t) {
  const directory = await mkdtemp(join(tmpdir(), "homework-courses-"));
  t.after(() => rm(directory, { recursive: true, force: true }));
  const path = join(directory, "会话 cache.json");
  await writeFile(path, JSON.stringify(session), { mode: 0o600 });
  return path;
}

function server(t, courses = []) {
  const requests = [];
  t.mock.method(globalThis, "fetch", async (input, init) => {
    const url = new URL(input);
    requests.push(url);
    assert.equal(url.origin, "https://learn.tsinghua.edu.cn");
    assert.equal(init.method ?? "GET", "GET");
    assert.equal(url.searchParams.get("_csrf"), session.csrf_token);
    assert.equal(new Headers(init.headers).get("cookie"), session.cookie_header);
    if (url.pathname.endsWith("/getCurrentAndNextSemester")) return Response.json(semester);
    assert.ok(url.pathname.includes("/student/loadCourseBySemesterId/semester_demo/"));
    return Response.json({ message: "success", resultList: courses });
  });
  return requests;
}

test("two SDK requests produce the agreed English course result without changing the file", async (t) => {
  const path = await sessionFile(t);
  const original = await readFile(path);
  const requests = server(t, [
    { wlkcid: "course_a", zywkcm: "代数-1", kcm: "代数-1", ywkcm: "Algebra I", kxh: 1 },
    { wlkcid: "course_b", zywkcm: "另一班", kcm: "另一班", ywkcm: "Algebra I", kxh: 2 },
    { wlkcid: "course_c", zywkcm: "无英文名", kcm: "无英文名", ywkcm: "", kxh: 3 },
  ]);
  assert.deepEqual(await readCourses(path), {
    semester_id: "semester_demo",
    courses: [
      { course_id: "course_a", english_name: "Algebra I" },
      { course_id: "course_b", english_name: "Algebra I" },
      { course_id: "course_c", english_name: "" },
    ],
  });
  assert.equal(requests.length, 2);
  assert.deepEqual(await readFile(path), original);
});

test("a successful empty course list keeps the semester", async (t) => {
  const path = await sessionFile(t);
  const requests = server(t);
  assert.deepEqual(await readCourses(path), { semester_id: "semester_demo", courses: [] });
  assert.equal(requests.length, 2);
});

test("the process entry writes a single JSON result to stdout", async (t) => {
  const path = await sessionFile(t);
  const requests = server(t);
  const output = [], errors = [];
  t.mock.method(console, "log", (value) => output.push(value));
  t.mock.method(console, "error", (value) => errors.push(value));
  assert.equal(await main([path]), 0);
  assert.equal(output.length, 1);
  assert.deepEqual(JSON.parse(output[0]), { semester_id: "semester_demo", courses: [] });
  assert.deepEqual(errors, []);
  assert.equal(requests.length, 2);
});

test("a course request failure writes no partial result or SDK diagnostic", async (t) => {
  const path = await sessionFile(t);
  let calls = 0;
  t.mock.method(globalThis, "fetch", async () => {
    calls += 1;
    return Response.json(calls === 1 ? semester : { message: "fake-private-server-body" });
  });
  const output = [], errors = [];
  t.mock.method(console, "log", (value) => output.push(value));
  t.mock.method(console, "error", (value) => errors.push(value));
  assert.equal(await main([path]), 1);
  assert.equal(calls, 2);
  assert.deepEqual(output, []);
  assert.equal(errors.length, 1);
  assert.ok(!errors[0].includes("fake-private"));
  assert.ok(!errors[0].includes("_csrf"));
});

test("an expired session stops after one request without password login", async (t) => {
  const path = await sessionFile(t);
  let calls = 0;
  t.mock.method(globalThis, "fetch", async () => {
    calls += 1;
    return new Response(null, { status: 403 });
  });
  await assert.rejects(readCourses(path), (error) => {
    assert.match(error.message, /Session expired/);
    assert.equal(error.cause, undefined);
    assert.ok(!error.stack.includes("fake-private"));
    return true;
  });
  assert.equal(calls, 1);
});

test("a missing semester identity stops before querying courses", async (t) => {
  const path = await sessionFile(t);
  let calls = 0;
  t.mock.method(globalThis, "fetch", async () => {
    calls += 1;
    return Response.json({ ...semester, result: { ...semester.result, id: "" } });
  });
  await assert.rejects(readCourses(path), /Cannot read courses/);
  assert.equal(calls, 1);
});

test("the configured SDK request timeout aborts a stalled mock request", async (t) => {
  const path = await sessionFile(t);
  let calls = 0;
  t.mock.method(globalThis, "fetch", (input, init) => {
    calls += 1;
    return new Promise((resolve, reject) => {
      init.signal.addEventListener("abort", () => reject(init.signal.reason), { once: true });
    });
  });
  // Five milliseconds exercises the actual SDK timeout without a ten-second wait.
  await assert.rejects(readCourses(path, { requestTimeout: 5 }), { message: "Course request timed out." });
  assert.equal(calls, 1);
});

test("the real Node entry returns exit codes for arguments and a missing file", async (t) => {
  const path = await sessionFile(t);
  const entry = fileURLToPath(new URL("./read-courses.mjs", import.meta.url));
  for (const [args, code, message] of [
    [[], 2, "Usage:"],
    [[path, "extra"], 2, "Usage:"],
    [[`${path}.missing`], 1, "Cannot read courses"],
  ]) {
    const result = spawnSync(process.execPath, [entry, ...args], {
      encoding: "utf8", timeout: 5000, stdio: ["ignore", "pipe", "pipe"],
    });
    assert.equal(result.error, undefined);
    assert.equal(result.status, code);
    assert.equal(result.stdout, "");
    assert.ok(result.stderr.includes(message));
    assert.ok(!result.stderr.includes("fake-private"));
  }
});
