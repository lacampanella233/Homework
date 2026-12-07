// AI-assisted check of required homework-list responses before the SDK's empty-list fallback.
export const INCOMPLETE_HOMEWORK_LIST = "INCOMPLETE_HOMEWORK_LIST";
const requiredPaths = new Set(["zyListWj", "zyListYjwg", "zyListYpg"]
  .map((name) => `/b/wlxt/kczy/zy/student/${name}`));

function nonnegativeInteger(value) {
  if (typeof value === "string" && /^\d+$/.test(value)) value = Number(value);
  return Number.isSafeInteger(value) && value >= 0 ? value : null;
}

/** Check successful ordinary homework lists without consuming the SDK's response body. */
export function checkedHomeworkFetch(fetch) {
  return async (input, init) => {
    const response = await fetch(input, init);
    const url = new URL(typeof input === "string" ? input : input.url ?? input.href);
    if (url.origin !== "https://learn.tsinghua.edu.cn" || !requiredPaths.has(url.pathname) || response.status !== 200) {
      return response;
    }
    let data;
    try {
      data = await response.clone().json();
    } catch {
      // Let the SDK classify login HTML, malformed JSON and transport/body failures.
      return response;
    }
    if (data?.result === "success") {
      const list = data.object;
      // DataTables' filtered total, not its unfiltered iTotalRecords or page size.
      const total = nonnegativeInteger(list?.iTotalDisplayRecords);
      // iDisplayStart/iDisplayLength are request parameters, not required response fields.
      const check = !Array.isArray(list?.aaData) ? "aaData"
        : total === null ? "iTotalDisplayRecords"
        : list.aaData.length !== total ? "aaData.length" : null;
      if (check) {
        const error = new Error("A required homework list is missing, invalid or incomplete.");
        // The SDK preserves errors with a reason rather than calling them network failures.
        error.reason = INCOMPLETE_HOMEWORK_LIST;
        // Only fixed endpoint/field names, never response values or the token-bearing URL.
        error.homework_list = url.pathname.split("/").at(-1);
        error.check = check;
        throw error;
      }
    }
    return response;
  };
}
