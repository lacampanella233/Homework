// AI-assisted read-only course entry; test with fake sessions until Python integration is ready.
import { pathToFileURL } from "node:url";
import { FailReason } from "@robertying/thu-learn-lib";
import { loadLearnClient } from "./session.mjs";

export const COURSE_REQUEST_TIMEOUT_MS = 10_000;

/** Read the current semester and its student courses using an existing session. */
export async function readCourses(sessionFile, { requestTimeout = COURSE_REQUEST_TIMEOUT_MS } = {}) {
  try {
    const helper = await loadLearnClient(sessionFile, { requestTimeout });
    const semester = await helper.getCurrentSemester();
    if (typeof semester.id !== "string" || !semester.id.trim()) {
      throw new Error("Missing semester identity.");
    }
    const courses = await helper.getCourseList(semester.id);
    return {
      semester_id: semester.id,
      courses: courses.map((course) => ({
        course_id: course.id,
        english_name: course.englishName,
      })),
    };
  } catch (error) {
    // SDK diagnostics can contain response bodies, tokens or request URLs.
    if (error?.reason === FailReason.NOT_LOGGED_IN) {
      throw new Error("Session expired; import a new session.");
    }
    if (error?.reason === FailReason.REQUEST_TIMEOUT) {
      throw new Error("Course request timed out.");
    }
    throw new Error("Cannot read courses; check the session file and connection.");
  }
}

/** Write one JSON result or a short diagnostic, returning the process exit code. */
export async function main(args = process.argv.slice(2)) {
  if (args.length !== 1) {
    console.error("Usage: node read-courses.mjs <session-file>");
    return 2;
  }
  try {
    const result = await readCourses(args[0]);
    console.log(JSON.stringify(result));
    return 0;
  } catch (error) {
    console.error(`ERROR: ${error.message}`);
    return 1;
  }
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  process.exitCode = await main();
}
