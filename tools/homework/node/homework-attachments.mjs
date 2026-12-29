// AI-assisted SDK attachment adapter; no CLI, credential storage or assignment writes.
import { open, readFile, lstat, rename } from "node:fs/promises";
import { unlinkSync } from "node:fs";
import { join } from "node:path";
import { FailReason } from "@robertying/thu-learn-lib";
import { INCOMPLETE_HOMEWORK_LIST } from "./homework-response.mjs";

function failure(message, error) {
  const result = new Error(message);
  // Never retain raw SDK diagnostics, URLs, response bodies or exception causes.
  if (Object.values(FailReason).includes(error?.reason) || error?.reason === INCOMPLETE_HOMEWORK_LIST) {
    result.reason = error.reason;
  }
  return result;
}

export function safeAttachmentName(name) {
  return typeof name === "string" && Boolean(name.trim()) && name !== "." && name !== ".." &&
    !/[<>:"/\\|?*\u0000-\u001f\u007f]/u.test(name) && !/[. ]$/u.test(name);
}

function validateAttachment(attachment) {
  const { id, name, downloadUrl } = attachment ?? {};
  if (typeof id !== "string" || !safeAttachmentName(name)) {
    throw new Error("Attachment must have a string ID and a safe, non-empty filename.");
  }
  if (typeof downloadUrl !== "string" || !downloadUrl.startsWith("https://learn.tsinghua.edu.cn/")) {
    throw new Error("Attachment download URL must belong to Web Learning.");
  }
}

/** Find the selected homework's teacher attachment, excluding answers and submissions. */
export async function readHomeworkAttachments(helper, courseId, assignmentId) {
  if (typeof courseId !== "string" || !courseId.trim() ||
      typeof assignmentId !== "string" || !assignmentId.trim()) {
    throw new Error("Course ID and assignment ID must be non-empty strings.");
  }
  let homeworks;
  try {
    homeworks = await helper.getHomeworkList(courseId, { details: "none" });
  } catch (error) {
    throw failure("Cannot read the homework list for attachments.", error);
  }
  const matches = homeworks.filter((homework) => homework.baseId === assignmentId);
  if (matches.length !== 1) throw new Error("Expected exactly one matching homework in the course.");
  let detail;
  try {
    detail = await helper.getHomeworkDetail(matches[0]);
  } catch (error) {
    throw failure("Cannot read the selected homework's attachment.", error);
  }
  if (detail.attachment === undefined) return [];
  validateAttachment(detail.attachment);
  const { id, name, downloadUrl } = detail.attachment;
  // downloadUrl is transient: keep it inside Node, never log or persist it.
  return [{ id, name, downloadUrl }];
}

/** Stage the selected homework's teacher attachments for the Python caller. */
export async function downloadHomeworkAttachments(helper, courseId, assignmentId, temporaryDir) {
  const files = await readHomeworkAttachments(helper, courseId, assignmentId);
  const result = [];
  for (const file of files) result.push(await downloadAttachment(helper, file, temporaryDir));
  return result;
}

/** Download one attachment into an existing private temporary directory without overwriting. */
export async function downloadAttachment(helper, attachment, temporaryDir, { requestTimeout = 10_000, responseName } = {}) {
  validateAttachment(attachment);
  if (!Number.isInteger(requestTimeout) || requestTimeout <= 0) throw new Error("Invalid download timeout.");
  const directory = await lstat(temporaryDir);
  if (!directory.isDirectory() || directory.isSymbolicLink()) throw new Error("Temporary directory must be a real directory.");
  let path = join(temporaryDir, attachment.name);
  let owned = false;
  const discard = () => {
    if (owned) {
      unlinkSync(path);
      owned = false;
    }
  };
  try {
    const result = await helper.download(attachment.downloadUrl, async ({ url, headers }) => {
      const file = await open(path, "wx", 0o600);
      owned = true;
      try {
        // SDK supplies the current Cookie/CSRF; never forward them to redirects.
        const response = await fetch(url, { headers, redirect: "manual", signal: AbortSignal.timeout(requestTimeout) });
        if (response.body) await file.writeFile(response.body);
        return {
          path, status: response.status, url: response.url || url,
          size: (await file.stat()).size, headers: response.headers,
          text: () => readFile(path, "utf8"), discard,
        };
      } finally {
        await file.close();
      }
    });
    if (result.status !== 200 || result.size === 0 || result.headers.has("content-range")) {
      throw new Error("Empty or partial attachment response.");
    }
    const length = result.headers.get("content-length");
    const encoding = result.headers.get("content-encoding");
    if ((!encoding || encoding === "identity") && length !== null &&
        (!/^\d+$/u.test(length) || Number(length) !== result.size)) {
      throw new Error("Attachment response length mismatch.");
    }
    const file = await open(path, "r");
    const prefix = Buffer.alloc(1024);
    let bytesRead;
    try {
      ({ bytesRead } = await file.read(prefix, 0, prefix.length, 0));
    } finally {
      await file.close();
    }
    const head = prefix.subarray(0, bytesRead);
    const html = /html/iu.test(result.headers.get("content-type") ?? "") ||
      /^\s*(?:<!doctype\s+html|<html\b)/iu.test(head.toString("utf8"));
    const suggested = responseName?.(result.headers);
    const filename = safeAttachmentName(suggested) ? suggested : attachment.name;
    if ((!/\.html?$/iu.test(attachment.name) && !/\.html?$/iu.test(filename) && html) ||
        ([attachment.name, filename].some(name => /\.pdf$/iu.test(name)) && !head.includes(Buffer.from("%PDF-")))) {
      throw new Error("Attachment response is not the expected file.");
    }
    if (filename !== attachment.name) {
      // Course file downloads have one file and an exclusive staging directory.
      const destination = join(temporaryDir, filename);
      await rename(path, destination);
      path = destination;
    }
    return { attachment_id: attachment.id, filename, path, size: result.size };
  } catch (error) {
    discard();
    throw failure("Cannot download a complete attachment; no file was kept.", error);
  }
}
