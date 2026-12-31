import { api } from "./index";

// Share in-flight requests with navigation and reuse recent first pages.
function firstPage<T>(fetchData: () => Promise<T>) {
  let data: T | undefined;
  let expires = 0;
  let pending: Promise<T> | undefined;

  function load(refresh = false) {
    if (!refresh && data !== undefined && Date.now() < expires) return Promise.resolve(data);
    pending ??= fetchData().then(result => {
      data = result;
      expires = Date.now() + 30_000;
      return result;
    }).finally(() => { pending = undefined; });
    return pending;
  }

  return { read: () => data, load };
}

export const toolsPage = firstPage(api.getTools);
export const MEDIA_PAGE_SIZE = 20;
export const mediaPage = firstPage(() => api.getMedia(undefined, 1, MEDIA_PAGE_SIZE));
