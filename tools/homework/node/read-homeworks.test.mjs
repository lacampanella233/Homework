// AI-assisted tests; all sessions and network responses are disposable fakes.
import assert from "node:assert/strict";
import { mkdtemp, readFile, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import test from "node:test";
import { main, readHomeworks } from "./read-homeworks.mjs";

const session = { cookie_header: "JSESSIONID=fake-private-cookie", csrf_token: "fake-private-token" };
const courseId = "course_代数 with spaces";
const statuses = ["zyListWj", "zyListYjwg", "zyListYpg"];
const endpoints = [...statuses, "yxzylist"];

async function sessionFile(t) {
  const directory = await mkdtemp(join(tmpdir(), "homework-list-"));
  t.after(() => rm(directory, { recursive: true, force: true }));
  const path = join(directory, "会话 cache.json");
  await writeFile(path, JSON.stringify(session), { mode: 0o600 });
  return path;
}

function homework(id, fields = {}) {
  return { zyid: id, xszyid: `student_${id}`, bt: "代数 &amp; 几何", wlkcid: courseId,
    jzsj: "2026-12-08 23:59:00", ...fields };
}

function listResponse(rows) {
  return { result: "success", object: {
    aaData: rows, iTotalDisplayRecords: String(rows.length),
  } };
}

function server(t, lists = {}, respond) {
  const requests = [];
  t.mock.method(globalThis, "fetch", async (input, init) => {
    const url = new URL(input);
    const endpoint = url.pathname.split("/").at(-1);
    requests.push(endpoint);
    assert.equal(url.origin, "https://learn.tsinghua.edu.cn");
    assert.equal(url.pathname, `/b/wlxt/kczy/zy/student/${endpoint}`);
    assert.ok(endpoints.includes(endpoint), "must not request details, downloads or login");
    assert.equal(init.method, "POST");
    assert.equal(url.searchParams.get("_csrf"), session.csrf_token);
    assert.equal(new Headers(init.headers).get("cookie"), session.cookie_header);
    assert.deepEqual(JSON.parse(init.body.get("aoData")), [{ name: "wlkcid", value: courseId }]);
    if (respond) return respond(endpoint, init);
    return Response.json(listResponse(lists[endpoint] ?? []));
  });
  return requests;
}

function captureOutput(t) {
  const output = [], errors = [];
  t.mock.method(console, "log", (value) => output.push(value));
  t.mock.method(console, "error", (value) => errors.push(value));
  return { output, errors };
}

test("all three submission states use baseId and SDK time conversion, preserving the session", async (t) => {
  const path = await sessionFile(t);
  const original = await readFile(path);
  const requests = server(t, {
    zyListWj: [homework("hw_new")],
    zyListYjwg: [homework("hw_submitted", { bt: "Submitted", jzsj: "2026-12-09 12:30" })],
    zyListYpg: [homework("hw_graded", { bt: "Graded", jzsj: "" })],
    // Excellent homework is metadata, not an additional ordinary assignment.
    yxzylist: [homework("excellent_only", { cy: "fake_author Name" })],
  });
  assert.deepEqual(await readHomeworks(path, courseId), [
    { baseId: "hw_new", title: "代数 & 几何", deadline: "2026-12-08T23:59:00+08:00" },
    { baseId: "hw_submitted", title: "Submitted", deadline: "2026-12-09T12:30:00+08:00" },
    { baseId: "hw_graded", title: "Graded", deadline: "" },
  ]);
  assert.deepEqual(requests.toSorted(), endpoints.toSorted());
  assert.deepEqual(await readFile(path), original);
});

test("successful empty status lists return an empty list", async (t) => {
  const path = await sessionFile(t);
  const requests = server(t);
  assert.deepEqual(await readHomeworks(path, courseId), []);
  assert.equal(requests.length, 4);
});

test("an optional excellent-homework failure does not discard ordinary homework", async (t) => {
  const path = await sessionFile(t);
  server(t, {}, (endpoint) => endpoint === "yxzylist"
    ? new Response(null, { status: 403 })
    : Response.json(listResponse(endpoint === "zyListWj" ? [homework("hw_1")] : [])));
  assert.equal((await readHomeworks(path, courseId))[0].baseId, "hw_1");
});

test("the entry emits exactly one JSON list on success", async (t) => {
  const path = await sessionFile(t);
  server(t, { zyListWj: [homework("hw_1")] });
  const { output, errors } = captureOutput(t);
  assert.equal(await main([path, courseId]), 0);
  assert.equal(output.length, 1);
  assert.deepEqual(JSON.parse(output[0]), [
    { baseId: "hw_1", title: "代数 & 几何", deadline: "2026-12-08T23:59:00+08:00" },
  ]);
  assert.deepEqual(errors, []);
});

for (const failedEndpoint of statuses) {
  test(`a truncated ${failedEndpoint} returns no partial result or session-file changes`, async (t) => {
    const path = await sessionFile(t);
    const original = await readFile(path);
    const requests = server(t, {}, (endpoint) => {
      const data = listResponse([homework("hw_1")]);
      if (endpoint === failedEndpoint) data.object.iTotalDisplayRecords = "2";
      return Response.json(data);
    });
    const { output, errors } = captureOutput(t);
    assert.equal(await main([path, courseId]), 1);
    assert.deepEqual(output, []);
    assert.deepEqual(errors, ["ERROR: A required homework list is missing, invalid or incomplete; no result was returned."]);
    assert.deepEqual(await readFile(path), original);
    assert.equal(requests.length, 4, "must not retry or guess pagination parameters");
  });

  test(`missing required ${failedEndpoint} data fails instead of becoming an empty or partial list`, async (t) => {
    const path = await sessionFile(t);
    server(t, {}, (endpoint) => Response.json(endpoint === failedEndpoint
      ? { result: "success", diagnostic: "fake-private-body" }
      : listResponse([homework("hw_1")])));
    const { output, errors } = captureOutput(t);
    assert.equal(await main([path, courseId]), 1);
    assert.deepEqual(output, []);
    assert.deepEqual(errors, ["ERROR: A required homework list is missing, invalid or incomplete; no result was returned."]);
  });

  test(`failure of required ${failedEndpoint} emits no partial data or private diagnostic`, async (t) => {
    const path = await sessionFile(t);
    server(t, {}, (endpoint) => Response.json(endpoint === failedEndpoint
      ? { result: "failure", message: "fake-private-body _csrf=fake-private-token" }
      : listResponse([homework("hw_1")])));
    const { output, errors } = captureOutput(t);
    assert.equal(await main([path, courseId]), 1);
    assert.deepEqual(output, []);
    assert.deepEqual(errors, ["ERROR: Cannot read homeworks; check the session file and connection."]);
  });
}

test("expired requests fail without password login or automatic retry", async (t) => {
  const path = await sessionFile(t);
  const requests = server(t, {}, () => new Response(null, { status: 403 }));
  await assert.rejects(readHomeworks(path, courseId), (error) => {
    assert.equal(error.message, "Session expired; import a new session.");
    assert.equal(error.cause, undefined);
    assert.ok(!error.stack.includes("fake-private"));
    return true;
  });
  // The SDK starts four requests concurrently; expiry does not cancel already-started requests.
  assert.deepEqual(requests.toSorted(), endpoints.toSorted());
});

test("a configured request timeout aborts stalled mock requests", async (t) => {
  const path = await sessionFile(t);
  const pending = [];
  server(t, {}, (endpoint, init) => {
    const request = new Promise((resolve, reject) => {
      init.signal.addEventListener("abort", () => reject(init.signal.reason), { once: true });
    });
    pending.push(request);
    return request;
  });
  await assert.rejects(readHomeworks(path, courseId, { requestTimeout: 5 }), {
    message: "Homework request timed out.",
  });
  await Promise.allSettled(pending);
  assert.equal(pending.length, 4);
});

test("a malformed required response fails without exposing its contents", async (t) => {
  const path = await sessionFile(t);
  server(t, {}, () => new Response("fake-private-invalid-json _csrf=fake-private-token"));
  await assert.rejects(readHomeworks(path, courseId), (error) => {
    assert.equal(error.message, "Cannot read homeworks; check the session file and connection.");
    assert.equal(error.cause, undefined);
    assert.ok(!error.stack.includes("fake-private"));
    return true;
  });
});

test("duplicate base IDs are preserved for Python's existing identity check", async (t) => {
  const path = await sessionFile(t);
  server(t, { zyListWj: [homework("hw_1")], zyListYjwg: [homework("hw_1")] });
  assert.deepEqual((await readHomeworks(path, courseId)).map((item) => item.baseId), ["hw_1", "hw_1"]);
});

test("invalid course IDs stop before loading the session or making requests", async (t) => {
  let requests = 0;
  t.mock.method(globalThis, "fetch", async () => { requests += 1; throw new Error("Unexpected request"); });
  for (const id of [undefined, null, 1, "", " \t"]) {
    await assert.rejects(readHomeworks("unused-session-file", id), {
      name: "TypeError", message: "Course ID must be a non-empty string.",
    });
  }
  assert.equal(requests, 0);
});

test("the real Node entry handles invalid arguments and missing files with no stdout", async (t) => {
  const path = await sessionFile(t);
  const entry = fileURLToPath(new URL("./read-homeworks.mjs", import.meta.url));
  for (const [args, code, message] of [
    [[], 2, "Usage:"],
    [[path], 2, "Usage:"],
    [[path, courseId, "extra"], 2, "Usage:"],
    [[path, " "], 2, "Usage:"],
    [[`${path}.missing`, courseId], 1, "Cannot read homeworks"],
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
