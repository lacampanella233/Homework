// AI-assisted tests: real installed SDK, fake credentials, mocked fetch, disposable files.
import assert from "node:assert/strict";
import { mkdtemp, mkdir, readFile, readdir, rm, symlink, writeFile } from "node:fs/promises";
import { join } from "node:path";
import { tmpdir } from "node:os";
import test from "node:test";
import { CookieJar } from "@robertying/thu-learn-lib/cookies";
import { createLearnClient } from "./session.mjs";
import { savedClient } from "./saved-reader.mjs";
import { readHomeworkAttachments, downloadAttachment } from "./homework-attachments.mjs";
import { fakeSession, pdfBytes, attachment, fakeAttachmentFetch, homeworkPage } from "../tests/fixtures/mock_attachment.mjs";

async function temporaryDir(t) {
  const directory = await mkdtemp(join(tmpdir(), "homework-attachments-"));
  t.after(() => rm(directory, { recursive: true, force: true }));
  return directory;
}

function server(t, options) {
  return t.mock.method(globalThis, "fetch", fakeAttachmentFetch(options));
}

function safeError(error) {
  assert.equal(error.cause, undefined);
  assert.ok(!String(error.stack).includes("fake-private"));
  assert.ok(!JSON.stringify(error).includes("fake-private"));
  return true;
}

test("selects by baseId, loads only its detail, and returns only the teacher attachment", async (t) => {
  const fetch = server(t, { rows: [
    { zyid: "other", xszyid: "other_student", wlkcid: "course_1", bt: "Other", jzsj: "" },
    { zyid: "hw_1", xszyid: "student_1", wlkcid: "course_1", bt: "Selected", jzsj: "" },
  ] });
  assert.deepEqual(await readHomeworkAttachments(createLearnClient(fakeSession), "course_1", "hw_1"), [attachment]);
  const requests = fetch.mock.calls.map(({ arguments: [url, init] }) => [new URL(url), init]);
  const pages = requests.filter(([url]) => url.pathname.endsWith("/viewCj"));
  assert.equal(pages.length, 1);
  assert.equal(pages[0][0].searchParams.get("xszyid"), "student_1");
  const details = requests.filter(([url]) => url.pathname.endsWith("/detail"));
  assert.equal(details.length, 1);
  assert.equal(details[0][1].body.get("id"), "hw_1");
  assert.ok(!requests.some(([url]) => url.pathname.endsWith("/downloadFile")));
});

test("a homework with no teacher attachment does not return its answer or submission", async (t) => {
  server(t, { page: homeworkPage({ teacher: false }) });
  assert.deepEqual(await readHomeworkAttachments(createLearnClient(fakeSession), "course_1", "hw_1"), []);
});

for (const kind of ["missing", "duplicate"]) {
  test(`${kind} assignment identity stops before reading any detail`, async (t) => {
    const row = { zyid: "hw_1", xszyid: "student_1", wlkcid: "course_1", bt: "Homework", jzsj: "" };
    const fetch = server(t, { rows: kind === "missing" ? [] : [row, { ...row, xszyid: "student_2" }] });
    await assert.rejects(readHomeworkAttachments(createLearnClient(fakeSession), "course_1", "hw_1"), /exactly one/);
    assert.equal(fetch.mock.calls.length, 4);
  });
}

test("detail failures suppress private SDK diagnostics", async (t) => {
  const base = fakeAttachmentFetch();
  t.mock.method(globalThis, "fetch", async (url, init) => new URL(url).pathname.endsWith("/detail")
    ? Response.json({ result: "failure", msg: "fake-private-body" }) : base(url, init));
  await assert.rejects(readHomeworkAttachments(createLearnClient(fakeSession), "course_1", "hw_1"), safeError);
});

test("download uses SDK cookies and CSRF, preserves the original name and returns safe metadata", async (t) => {
  const directory = await temporaryDir(t);
  server(t, { download: (url, init) => {
    assert.equal(url.searchParams.get("_csrf"), fakeSession.csrf_token);
    assert.equal(new Headers(init.headers).get("cookie"), fakeSession.cookie_header);
    assert.equal(init.redirect, "manual");
    return new Response(pdfBytes, { headers: { "content-type": "application/pdf" } });
  } });
  const result = await downloadAttachment(createLearnClient(fakeSession), attachment, directory);
  assert.deepEqual(result, { attachment_id: "teacher_file", filename: "7.pdf", path: join(directory, "7.pdf"), size: pdfBytes.length });
  assert.deepEqual(await readFile(result.path), pdfBytes);
  assert.ok(!JSON.stringify(result).includes("fake-private"));
  assert.ok(!JSON.stringify(result).includes("downloadUrl"));
});

test("the saved-session client also supplies current jar cookies to the transport", async (t) => {
  const directory = await temporaryDir(t);
  const jar = new CookieJar();
  jar.setCookieSync(fakeSession.cookie_header + "; Path=/; Secure", "https://learn.tsinghua.edu.cn");
  const { helper } = savedClient({
    credential: { username: "fake-user", password: "fake-password", fingerPrint: "fake-fingerprint" },
    session: { cookie_jar: jar.toJSON(), csrf_token: fakeSession.csrf_token },
  });
  server(t, { download: (url, init) => {
    assert.equal(new Headers(init.headers).get("cookie"), fakeSession.cookie_header);
    return new Response(pdfBytes);
  } });
  assert.equal((await downloadAttachment(helper, attachment, directory)).size, pdfBytes.length);
});

test("existing staging files are preserved and no download request is sent", async (t) => {
  const directory = await temporaryDir(t);
  const path = join(directory, "7.pdf");
  await writeFile(path, "keep this file");
  const fetch = server(t);
  await assert.rejects(downloadAttachment(createLearnClient(fakeSession), attachment, directory), safeError);
  assert.equal(await readFile(path, "utf8"), "keep this file");
  assert.equal(fetch.mock.calls.length, 0);
});

test("unsafe filenames and external URLs fail before requesting or writing", async (t) => {
  const directory = await temporaryDir(t);
  const fetch = server(t);
  for (const fields of [
    { name: "../escape.pdf" }, { name: "..\\escape.pdf" }, { name: "/absolute.pdf" },
    { name: "bad\nname.pdf" }, { name: ".." }, { name: "" },
    { downloadUrl: "https://example.com/file?_csrf=fake-private-token" },
  ]) {
    await assert.rejects(downloadAttachment(createLearnClient(fakeSession), { ...attachment, ...fields }, directory));
  }
  assert.equal(fetch.mock.calls.length, 0);
  assert.deepEqual(await readdir(directory), []);
});

test("HTTP errors, redirects and partial responses leave no staging file", async (t) => {
  const directory = await temporaryDir(t);
  for (const status of [206, 302, 403, 500]) {
    const fetch = server(t, { download: () => new Response(pdfBytes, { status }) });
    await assert.rejects(downloadAttachment(createLearnClient(fakeSession), attachment, directory), safeError);
    assert.deepEqual(await readdir(directory), []);
    fetch.mock.restore();
  }
});

test("empty, HTML, non-PDF and truncated bodies are rejected and removed", async (t) => {
  const directory = await temporaryDir(t);
  for (const [body, headers] of [
    ["", {}], ["<html>" + "fake-private-body".repeat(300) + "</html>", { "content-type": "text/html" }],
    ["fake-private-body", { "content-type": "application/pdf" }],
    [pdfBytes, { "content-length": String(pdfBytes.length + 1) }],
    [pdfBytes, { "content-range": `bytes 0-${pdfBytes.length - 1}/999` }],
  ]) {
    const fetch = server(t, { download: () => new Response(body, { headers }) });
    await assert.rejects(downloadAttachment(createLearnClient(fakeSession), attachment, directory), safeError);
    assert.deepEqual(await readdir(directory), []);
    fetch.mock.restore();
  }
});

test("network failure and a broken response stream clean up partial files", async (t) => {
  const directory = await temporaryDir(t);
  for (const download of [
    () => { throw new Error("fake-private-network-diagnostic"); },
    () => new Response(new ReadableStream({ start(controller) {
      controller.enqueue(pdfBytes.subarray(0, 10));
      controller.error(new Error("fake-private-stream-diagnostic"));
    } })),
  ]) {
    const fetch = server(t, { download });
    await assert.rejects(downloadAttachment(createLearnClient(fakeSession), attachment, directory), safeError);
    assert.deepEqual(await readdir(directory), []);
    fetch.mock.restore();
  }
});

test("download timeout aborts the transport and removes its temporary file", async (t) => {
  const directory = await temporaryDir(t);
  const keepAlive = setTimeout(() => {}, 1000);
  t.after(() => clearTimeout(keepAlive));
  server(t, { download: (url, init) => new Promise((resolve, reject) => {
    init.signal.addEventListener("abort", () => reject(init.signal.reason), { once: true });
  }) });
  await assert.rejects(downloadAttachment(createLearnClient(fakeSession), attachment, directory, { requestTimeout: 5 }), safeError);
  assert.deepEqual(await readdir(directory), []);
});

test("non-PDF bytes are supported and encoded HTTP lengths are not mistaken for decoded lengths", async (t) => {
  const directory = await temporaryDir(t);
  const bytes = Buffer.from([137, 80, 78, 71, 0, 1, 2]);
  server(t, { download: () => new Response(bytes, {
    headers: { "content-type": "image/png", "content-encoding": "gzip", "content-length": "99" },
  }) });
  const result = await downloadAttachment(createLearnClient(fakeSession), { ...attachment, name: "figure.png" }, directory);
  assert.deepEqual(await readFile(result.path), bytes);
});

test("missing, file and symbolic-link temporary directories are not accepted", async (t) => {
  const directory = await temporaryDir(t);
  await mkdir(join(directory, "real"));
  await symlink(join(directory, "real"), join(directory, "link"));
  await writeFile(join(directory, "file"), "keep");
  const fetch = server(t);
  for (const name of ["missing", "link", "file"]) {
    await assert.rejects(downloadAttachment(createLearnClient(fakeSession), attachment, join(directory, name)));
  }
  assert.equal(fetch.mock.calls.length, 0);
  assert.equal(await readFile(join(directory, "file"), "utf8"), "keep");
  assert.deepEqual(await readdir(join(directory, "real")), []);
});
