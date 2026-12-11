// AI-assisted fake SDK server and process fixture; never sends network requests.
import { pathToFileURL } from "node:url";
import { createLearnClient } from "../../node/session.mjs";
import { readHomeworkAttachments, downloadAttachment } from "../../node/homework-attachments.mjs";

export const fakeSession = { cookie_header: "JSESSIONID=fake-private-cookie", csrf_token: "fake-private-token" };
export const pdfBytes = Buffer.from("%PDF-1.7\nfake original attachment\n%%EOF\n");
export const downloadUrl = "https://learn.tsinghua.edu.cn/b/wlxt/kczy/zy/student/downloadFile?fileId=teacher_file";
export const attachment = { id: "teacher_file", name: "7.pdf", downloadUrl };

export function homeworkPage({ teacher = true } = {}) {
  return ["teacher_file", "answer_file", "submitted_file", "grade_file"].map((id, index) =>
    `<div class="list fujian clearfix"><div class="ftitle">${index === 0 && !teacher ? "" :
      `<a href="/b/wlxt/kczy/zy/student/downloadFile?fileId=${id}">${index === 0 ? "7.pdf" : id + ".pdf"}</a>`
    }</div></div>`).join("");
}

export function fakeAttachmentFetch({ rows, page = homeworkPage(), download } = {}) {
  return async (input, init) => {
    const url = new URL(typeof input === "string" ? input : input.url);
    if (url.origin !== "https://learn.tsinghua.edu.cn") throw new Error("Unexpected fake origin.");
    const endpoint = url.pathname.split("/").at(-1);
    if (["zyListWj", "zyListYjwg", "zyListYpg", "yxzylist"].includes(endpoint)) {
      const aaData = endpoint === "zyListWj" ? rows ?? [{
        zyid: "hw_1", xszyid: "student_1", wlkcid: "course_1", bt: "Homework", jzsj: "",
      }] : [];
      return Response.json({ result: "success", object: { aaData, iTotalDisplayRecords: String(aaData.length) } });
    }
    if (endpoint === "viewCj") return new Response(page, { headers: { "content-type": "text/html" } });
    if (endpoint === "detail") return Response.json({ result: "success", msg: "Fake problem description" });
    if (endpoint === "downloadFile" && url.searchParams.get("fileId") === "teacher_file") {
      return download ? download(url, init) : new Response(pdfBytes, {
        headers: { "content-type": "application/pdf", "content-length": String(pdfBytes.length) },
      });
    }
    throw new Error("Unexpected fake endpoint.");
  };
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  globalThis.fetch = fakeAttachmentFetch(process.argv[3] === "invalid" ? {
    download: () => new Response("<html>Not an attachment</html>", { headers: { "content-type": "text/html" } }),
  } : {});
  try {
    const helper = createLearnClient(fakeSession);
    const [file] = await readHomeworkAttachments(helper, "course_1", "hw_1");
    console.log(JSON.stringify(await downloadAttachment(helper, file, process.argv[2])));
  } catch (error) {
    console.error(error.message);
    process.exitCode = 1;
  }
}
