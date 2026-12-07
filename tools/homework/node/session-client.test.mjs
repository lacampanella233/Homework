// AI-assisted adapter tests; every session value and fetch response is fake.
import assert from "node:assert/strict";
import { mkdtemp, readFile, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import test from "node:test";
import { FailReason, Learn2018Helper } from "@robertying/thu-learn-lib";
import { createLearnClient, loadLearnClient } from "./session.mjs";

const fakeSession = Object.freeze({
  cookie_header: "JSESSIONID=fake-private-session; preference=dark; token=part=two==; empty=",
  csrf_token: "fake-private-csrf",
});

test("creating a client preserves input and sends no requests", (t) => {
  let calls = 0;
  t.mock.method(globalThis, "fetch", () => {
    calls += 1;
    throw new Error("Client construction must not send requests");
  });
  const input = Object.freeze({
    cookie_header: `  ${fakeSession.cookie_header}  `,
    csrf_token: `  ${fakeSession.csrf_token}  `,
  });
  const helper = createLearnClient(input);

  assert.ok(helper instanceof Learn2018Helper);
  assert.equal(helper.getCSRFToken(), fakeSession.csrf_token);
  assert.equal(input.cookie_header, `  ${fakeSession.cookie_header}  `);
  assert.equal(input.csrf_token, `  ${fakeSession.csrf_token}  `);
  assert.equal(calls, 0);
});

test("the session probe receives all cookies, empty values and embedded equals", async (t) => {
  let calls = 0;
  t.mock.method(globalThis, "fetch", async (input, init) => {
    calls += 1;
    const url = new URL(input);
    assert.equal(url.origin, "https://learn.tsinghua.edu.cn");
    assert.equal(url.searchParams.get("_csrf"), fakeSession.csrf_token);
    const pairs = new Headers(init.headers).get("cookie").split("; ").sort();
    assert.deepEqual(pairs, fakeSession.cookie_header.split("; ").sort());
    return Response.json({ message: "success" });
  });

  await createLearnClient(fakeSession).ensureSession();

  assert.equal(calls, 1);
});

test("invalid session fields fail without requests or exposed values", (t) => {
  let calls = 0;
  t.mock.method(globalThis, "fetch", () => {
    calls += 1;
    throw new Error("Invalid data must not send requests");
  });
  for (const input of [
    null, undefined, false, 12, "fake-private-input", [], {},
    { ...fakeSession, cookie_header: undefined },
    { ...fakeSession, cookie_header: 12 },
    { ...fakeSession, cookie_header: " \t " },
    { ...fakeSession, csrf_token: undefined },
    { ...fakeSession, csrf_token: false },
    { ...fakeSession, csrf_token: " \t " },
    { ...fakeSession, csrf_token: "fake-private\ncsrf" },
  ]) {
    assert.throws(() => createLearnClient(input), (error) => {
      assert.ok(error instanceof TypeError);
      assert.equal(error.cause, undefined);
      assert.ok(!error.stack.includes("fake-private"));
      return true;
    });
  }
  assert.equal(calls, 0);
});

test("malformed or ambiguous cookie headers fail without exposing values", (t) => {
  let calls = 0;
  t.mock.method(globalThis, "fetch", () => {
    calls += 1;
    throw new Error("Invalid cookies must not send requests");
  });
  for (const header of [
    "fake-private-without-equals", "=fake-private", "Cookie: JSESSIONID=fake-private",
    "JSESSIONID=fake-private; Secure", "JSESSIONID=fake-private;; other=value",
    "JSESSIONID=fake-private; JSESSIONID=other-private", "bad name=fake-private",
    "JSESSIONID=fake-private\r\nother=value", "JSESSIONID=fake-private\0truncated",
  ]) {
    assert.throws(() => createLearnClient({ ...fakeSession, cookie_header: header }), (error) => {
      assert.ok(error instanceof TypeError);
      assert.equal(error.cause, undefined);
      assert.ok(!error.stack.includes("fake-private"));
      assert.ok(!error.stack.includes("other-private"));
      return true;
    });
  }
  assert.equal(calls, 0);
});

test("redirects to a subdomain do not receive imported host-only cookies", async (t) => {
  const origins = [];
  t.mock.method(globalThis, "fetch", async (input, init) => {
    const url = new URL(input);
    origins.push(url.origin);
    if (url.origin === "https://learn.tsinghua.edu.cn") {
      assert.ok(new Headers(init.headers).get("cookie"));
      const response = new Response(null, {
        status: 302,
        headers: { Location: "https://sub.learn.tsinghua.edu.cn/probe" },
      });
      Object.defineProperty(response, "url", { value: url.href });
      return response;
    }
    assert.equal(url.origin, "https://sub.learn.tsinghua.edu.cn");
    assert.equal(new Headers(init.headers).get("cookie"), null);
    return Response.json({ message: "success" });
  });

  await createLearnClient(fakeSession).ensureSession();

  assert.deepEqual(origins, ["https://learn.tsinghua.edu.cn", "https://sub.learn.tsinghua.edu.cn"]);
});

test("imported cookies are withheld from HTTP after a redirect", async (t) => {
  const origins = [];
  t.mock.method(globalThis, "fetch", async (input, init) => {
    const url = new URL(input);
    origins.push(url.origin);
    if (url.protocol === "https:") {
      const response = new Response(null, {
        status: 302,
        headers: { Location: "http://learn.tsinghua.edu.cn/probe" },
      });
      Object.defineProperty(response, "url", { value: url.href });
      return response;
    }
    assert.equal(new Headers(init.headers).get("cookie"), null);
    return Response.json({ message: "success" });
  });

  await createLearnClient(fakeSession).ensureSession();

  assert.deepEqual(origins, ["https://learn.tsinghua.edu.cn", "http://learn.tsinghua.edu.cn"]);
});

test("a server rejection stops without password login or request retry", async (t) => {
  let calls = 0;
  t.mock.method(globalThis, "fetch", async () => {
    calls += 1;
    return new Response(null, { status: 403 });
  });

  await assert.rejects(
    () => createLearnClient(fakeSession).ensureSession(),
    (error) => error.reason === FailReason.NOT_LOGGED_IN,
  );
  assert.equal(calls, 1);
});

async function temporarySessionFile(t, content) {
  const directory = await mkdtemp(join(tmpdir(), "homework-session-test-"));
  t.after(() => rm(directory, { recursive: true, force: true }));
  const path = join(directory, "会话 session.json");
  await writeFile(path, content, { mode: 0o600 });
  return path;
}

test("loading a Unicode and space path preserves its file and defers requests", async (t) => {
  const content = JSON.stringify(fakeSession, null, 2);
  const path = await temporarySessionFile(t, content);
  let calls = 0;
  t.mock.method(globalThis, "fetch", async (input, init) => {
    calls += 1;
    assert.equal(new URL(input).searchParams.get("_csrf"), fakeSession.csrf_token);
    assert.deepEqual(
      new Headers(init.headers).get("cookie").split("; ").sort(),
      fakeSession.cookie_header.split("; ").sort(),
    );
    return Response.json({ message: "success" });
  });

  const pending = loadLearnClient(path);
  assert.ok(pending instanceof Promise);
  const helper = await pending;
  assert.ok(helper instanceof Learn2018Helper);
  assert.equal(helper.getCSRFToken(), fakeSession.csrf_token);
  assert.equal(calls, 0);
  await helper.ensureSession();
  assert.equal(calls, 1);
  assert.equal(await readFile(path, "utf8"), content);
});

test("a missing session file fails without requests or a raw filesystem cause", async (t) => {
  const path = await temporarySessionFile(t, JSON.stringify(fakeSession));
  let calls = 0;
  t.mock.method(globalThis, "fetch", () => { calls += 1; });

  await assert.rejects(loadLearnClient(`${path}.missing`), (error) => {
    assert.equal(error.message, "Cannot read session file.");
    assert.equal(error.cause, undefined);
    return true;
  });
  assert.equal(calls, 0);
  assert.deepEqual(JSON.parse(await readFile(path, "utf8")), fakeSession);
});

test("a directory cannot be loaded as a session file", async (t) => {
  const path = await temporarySessionFile(t, JSON.stringify(fakeSession));
  let calls = 0;
  t.mock.method(globalThis, "fetch", () => { calls += 1; });

  await assert.rejects(loadLearnClient(dirname(path)), { message: "Cannot read session file." });
  assert.equal(calls, 0);
  assert.deepEqual(JSON.parse(await readFile(path, "utf8")), fakeSession);
});

test("JSON syntax errors never expose file contents and leave the file unchanged", async (t) => {
  const path = await temporarySessionFile(t, "");
  let calls = 0;
  t.mock.method(globalThis, "fetch", () => { calls += 1; });
  for (const content of [
    "",
    '{"cookie_header":"fake-private-cookie", "csrf_token":fake-private-token}',
    '{"cookie_header":"fake-private-cookie", "csrf_token":"fake-private-token"',
  ]) {
    await writeFile(path, content);
    await assert.rejects(loadLearnClient(path), (error) => {
      assert.ok(error instanceof SyntaxError);
      assert.equal(error.message, "Session file must contain valid JSON.");
      assert.equal(error.cause, undefined);
      assert.ok(!error.stack.includes("fake-private"));
      return true;
    });
    assert.equal(await readFile(path, "utf8"), content);
  }
  assert.equal(calls, 0);
});

test("valid JSON with invalid session data reuses conversion errors without requests", async (t) => {
  const path = await temporarySessionFile(t, "{}");
  let calls = 0;
  t.mock.method(globalThis, "fetch", () => { calls += 1; });
  for (const input of [
    null, [], {},
    { ...fakeSession, csrf_token: 12 },
    { ...fakeSession, cookie_header: "fake-private-without-equals" },
  ]) {
    const content = JSON.stringify(input);
    await writeFile(path, content);
    await assert.rejects(loadLearnClient(path), (error) => {
      assert.ok(error instanceof TypeError);
      assert.equal(error.cause, undefined);
      assert.ok(!error.stack.includes("fake-private"));
      return true;
    });
    assert.equal(await readFile(path, "utf8"), content);
  }
  assert.equal(calls, 0);
});
