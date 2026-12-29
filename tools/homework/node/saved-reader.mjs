// AI-assisted private pipe protocol. Never print credentials or raw SDK diagnostics.
import { readFileSync } from "node:fs";
import { pathToFileURL } from "node:url";
import { Learn2018Helper, FailReason } from "@robertying/thu-learn-lib";
import { CookieJar, cookieJarConfig } from "@robertying/thu-learn-lib/cookies";
import { checkedHomeworkFetch, INCOMPLETE_HOMEWORK_LIST } from "./homework-response.mjs";
import { COURSE_FILE_CHANGED, downloadCourseFile, readCourseFiles } from "./course-files.mjs";
import { downloadHomeworkAttachments } from "./homework-attachments.mjs";

/** Construct a saved-session client whose provider can renew an expired session. */
export function savedClient(auth) {
  const credential = auth?.credential;
  for (const field of ["username", "password", "fingerPrint"]) {
    if (typeof credential?.[field] !== "string" || !credential[field]) {
      throw new Error("Invalid saved credential.");
    }
  }
  const jar = auth.session?.cookie_jar ? CookieJar.fromJSON(auth.session.cookie_jar) : new CookieJar();
  const config = cookieJarConfig(jar);
  const checkedFetch = checkedHomeworkFetch(config.fetch);
  const helper = new Learn2018Helper({
    ...config, requestTimeout: 10_000,
    cookieHeader: (url) => jar.getCookieString(url),
    fetch: async (input, init) => {
      const response = await checkedFetch(input, init);
      const url = new URL(typeof input === "string" ? input : input.url ?? input.href);
      if (url.origin === "https://learn.tsinghua.edu.cn" &&
          url.pathname === "/f/j_spring_security_thauth_roaming_entry" && !response.ok) {
        // The SDK rejects this response but loses its status; retain only the number.
        response.body?.cancel().catch(() => {});
        const error = new Error("Could not establish the learning-platform session.");
        error.reason = FailReason.ERROR_ROAMING;
        error.http_status = response.status;
        throw error;
      }
      return response;
    },
    provider: () => ({ ...credential }),
  });
  if (auth.session?.csrf_token) helper.setCSRFToken(auth.session.csrf_token);
  return { helper, jar };
}

/** Perform one operation and return its data together with the updated private session. */
export async function readSaved(operation, auth, courseId, ...selection) {
  const { helper, jar } = savedClient(auth);
  let data;
  if (operation === "login") {
    await helper.login();
    await helper.ensureSession();
    data = true;
  } else if (operation === "courses") {
    const semester = await helper.getCurrentSemester();
    if (typeof semester.id !== "string" || !semester.id.trim()) throw new Error("Missing semester ID.");
    const courses = await helper.getCourseList(semester.id);
    data = { semester_id: semester.id, courses: courses.map((c) => ({ course_id: c.id, english_name: c.englishName })) };
  } else if (operation === "course-files") {
    data = await readCourseFiles(helper, courseId);
  } else if (operation === "download-course-file") {
    data = await downloadCourseFile(helper, courseId, ...selection);
  } else if (operation === "homeworks" && typeof courseId === "string" && courseId.trim()) {
    data = (await helper.getHomeworkList(courseId, { details: "none" }))
      .map(({ baseId, title, deadline }) => ({ baseId, title, deadline }));
  } else if (operation === "attachments" && courseId?.trim() && selection.length === 2 &&
             selection.every(value => value?.trim())) {
    data = await downloadHomeworkAttachments(helper, courseId, ...selection);
  } else {
    throw new Error("Invalid operation.");
  }
  return { data, session: { cookie_jar: jar.toJSON(), csrf_token: helper.getCSRFToken() } };
}

/** Run the private stdin/stdout protocol, returning only allowlisted failure reasons. */
export async function main(args = process.argv.slice(2), readInput = () => readFileSync(0, "utf8")) {
  const [operation, courseId, ...selection] = args;
  if (!(["login", "courses"].includes(operation) && args.length === 1) &&
      !(["homeworks", "course-files"].includes(operation) && args.length === 2 && courseId.trim()) &&
      !(operation === "download-course-file" && args.length === 5 && args.slice(1).every(value => value.trim())) &&
      !(operation === "attachments" && args.length === 4 && args.slice(1).every((value) => value.trim()))) {
    console.log(JSON.stringify({ error: "Invalid arguments." }));
    return 2;
  }
  try {
    const result = await readSaved(operation, JSON.parse(readInput()), courseId, ...selection);
    console.log(JSON.stringify(result));
    return 0;
  } catch (error) {
    const allowed = ["BAD_CREDENTIAL", "DEVICE_NOT_TRUSTED", "REQUEST_TIMEOUT", "NETWORK_ERROR",
      "NOT_LOGGED_IN", "ERROR_FETCH_FROM_ID", "ERROR_ROAMING", "INVALID_RESPONSE", "UNEXPECTED_STATUS"];
    const reason = error?.reason === COURSE_FILE_CHANGED ? COURSE_FILE_CHANGED
      : error?.reason === "INVALID_COURSE_FILE_LIST" ? "INVALID_COURSE_FILE_LIST"
      : error?.reason === INCOMPLETE_HOMEWORK_LIST ? INCOMPLETE_HOMEWORK_LIST
      : allowed.find((name) => FailReason[name] === error?.reason) ?? "LOGIN_FAILED";
    const failure = { error: "Saved-login request failed.", reason };
    if (reason === "ERROR_ROAMING" && Number.isInteger(error.http_status) &&
        error.http_status >= 100 && error.http_status <= 599) {
      failure.http_status = error.http_status;
    }
    if (reason === INCOMPLETE_HOMEWORK_LIST &&
        ["zyListWj", "zyListYjwg", "zyListYpg"].includes(error.homework_list) &&
        ["aaData", "iTotalDisplayRecords", "aaData.length"].includes(error.check)) {
      failure.homework_list = error.homework_list;
      failure.check = error.check;
    }
    console.log(JSON.stringify(failure));
    return 1;
  }
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  process.exitCode = await main();
}
