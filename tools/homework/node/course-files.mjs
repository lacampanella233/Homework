// AI-assisted adapter for student course files.
import { downloadAttachment, safeAttachmentName } from "./homework-attachments.mjs";

export const COURSE_FILE_CHANGED = "COURSE_FILE_CHANGED";

/** Return display metadata and both IDs, keeping download URLs inside the SDK. */
export async function readCourseFiles(helper, courseId) {
  if (typeof courseId !== "string" || !courseId.trim()) {
    throw new TypeError("Course ID must be a non-empty string.");
  }
  // Both client factories check the raw list before the SDK's empty-list fallback.
  const files = await helper.getFileList(courseId);
  const entries = new Set();
  return files.map(({ id, fileId, title, uploadTime, rawSize, fileType, category }) => {
    if (![id, fileId, title].every(value => typeof value === "string" && value.trim()) ||
        !Number.isSafeInteger(rawSize) || rawSize < 0) {
      throw new Error("Invalid course file metadata.");
    }
    if (entries.has(id)) throw new Error("Duplicate course file entry ID.");
    entries.add(id);
    return {
      entry_id: id, file_id: fileId, title, category: category?.title || null,
      uploaded_at: uploadTime, size_bytes: rawSize, file_type: fileType,
    };
  });
}

function responseFilename(headers) {
  const disposition = headers.get("content-disposition") ?? "";
  const utf8 = /;\s*filename\*\s*=\s*UTF-8'[^']*'([^;]+)/iu.exec(disposition);
  if (utf8) {
    try {
      const name = decodeURIComponent(utf8[1].trim());
      if (safeAttachmentName(name)) return name;
    } catch {
      // Fall back to the ordinary filename or the platform title.
    }
  }
  const plain = /;\s*filename\s*=\s*(?:"([^"]*)"|([^;]+))/iu.exec(disposition);
  return (plain?.[1] ?? plain?.[2])?.trim();
}

/** Recheck the confirmed entry and stored file before staging the original. */
export async function downloadCourseFile(helper, courseId, entryId, fileId, temporaryDir) {
  const files = await helper.getFileList(courseId);
  const matches = files.filter(file => file.id === entryId);
  if (matches.length !== 1 || matches[0].fileId !== fileId) {
    const error = new Error("The selected course file changed.");
    error.reason = COURSE_FILE_CHANGED;
    throw error;
  }
  const { title, fileType, remoteFile } = matches[0];
  const suffix = (fileType ?? "").toLowerCase().match(/^\.?([a-z0-9]{1,10})$/u)?.[1];
  let name = title.replace(/[<>:"/\\|?*\u0000-\u001f\u007f]/gu, "_").trim().replace(/[. ]+$/u, "");
  if (!safeAttachmentName(name)) name = "course-file";
  if (suffix && !name.toLowerCase().endsWith("." + suffix)) name += "." + suffix;
  return [await downloadAttachment(helper, { ...remoteFile, name }, temporaryDir, {
    responseName: responseFilename,
  })];
}
