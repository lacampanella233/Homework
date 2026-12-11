// AI-assisted protocol tests; no real account, credentials or network.
import assert from "node:assert/strict";
import { mkdtemp, mkdir, readFile, readdir, rm, writeFile } from "node:fs/promises";
import { join } from "node:path";
import { tmpdir } from "node:os";
import test from "node:test";
import { CookieJar } from "@robertying/thu-learn-lib/cookies";
import { main as manualMain } from "./download-attachments.mjs";
import { main as savedMain } from "./saved-reader.mjs";
import { fakeAttachmentFetch, fakeSession, pdfBytes } from "../tests/fixtures/mock_attachment.mjs";

async function environment(t, options) {
  const directory = await mkdtemp(join(tmpdir(), "homework-download-protocol-"));
  t.after(() => rm(directory, { recursive: true, force: true }));
  const stage = join(directory, "stage");
  await mkdir(stage);
  const session = join(directory, "session.json");
  await writeFile(session, JSON.stringify(fakeSession));
  t.mock.method(globalThis, "fetch", fakeAttachmentFetch(options));
  const output = [], errors = [];
  t.mock.method(console, "log", (message) => output.push(JSON.parse(message)));
  t.mock.method(console, "error", (message) => errors.push(message));
  const jar = new CookieJar();
  jar.setCookieSync(fakeSession.cookie_header + "; Path=/; Secure", "https://learn.tsinghua.edu.cn");
  const auth = {
    credential: { username: "fake-user", password: "fake-private-password", fingerPrint: "fake-fingerprint" },
    session: { cookie_jar: jar.toJSON(), csrf_token: fakeSession.csrf_token },
  };
  return { stage, session, output, errors, auth };
}

test("manual entry returns a metadata list without a session or secret values", async (t) => {
  const { stage, session, output, errors } = await environment(t);
  assert.equal(await manualMain([session, "course_1", "hw_1", stage]), 0);
  assert.equal(output.length, 1);
  assert.deepEqual(await readFile(output[0][0].path), pdfBytes);
  assert.ok(!JSON.stringify(output).includes("fake-private"));
  assert.deepEqual(errors, []);
});

test("saved entry returns validated-download metadata and the refreshed private session", async (t) => {
  const { stage, output, auth } = await environment(t);
  assert.equal(await savedMain(["attachments", "course_1", "hw_1", stage], () => JSON.stringify(auth)), 0);
  assert.equal(output.length, 1);
  assert.equal(output[0].data[0].filename, "7.pdf");
  assert.equal(output[0].session.csrf_token, fakeSession.csrf_token);
  assert.equal(output[0].credential, undefined);
  assert.deepEqual(await readFile(output[0].data[0].path), pdfBytes);
});

for (const mode of ["manual", "saved"]) {
  test(`${mode} invalid response exposes no raw body or file metadata`, async (t) => {
    const { stage, session, output, errors, auth } = await environment(t, {
      download: () => new Response("fake-private-html", { headers: { "content-type": "text/html" } }),
    });
    const code = mode === "manual" ? await manualMain([session, "course_1", "hw_1", stage])
      : await savedMain(["attachments", "course_1", "hw_1", stage], () => JSON.stringify(auth));
    assert.equal(code, 1);
    assert.deepEqual(await readdir(stage), []);
    assert.ok(!JSON.stringify({ output, errors }).includes("fake-private"));
    if (mode === "manual") assert.deepEqual(output, []);
    else {
      assert.equal(output[0].data, undefined);
      assert.equal(output[0].session, undefined);
    }
  });
}

test("invalid attachment protocol arguments make no requests", async (t) => {
  const { output } = await environment(t);
  const fetch = t.mock.method(globalThis, "fetch", () => assert.fail("No request expected"));
  assert.equal(await manualMain([]), 2);
  assert.equal(await savedMain(["attachments", "course_1"], () => assert.fail("No input expected")), 2);
  assert.equal(output.length, 1);
  assert.equal(fetch.mock.calls.length, 0);
});
