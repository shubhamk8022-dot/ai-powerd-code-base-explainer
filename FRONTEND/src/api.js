import { zipSync, strToU8 } from "fflate";

export const apiRoot =
  (import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8097") + "/api/v1";
export async function api(path, method = "GET", data) {
  const response = await fetch(apiRoot + path, {
    method,
    headers: data ? { "Content-Type": "application/json" } : {},
    body: data && JSON.stringify(data),
  }).catch(() => {
    throw Error(
      "Could not reach the local API. Check that the backend is running.",
    );
  });
  if (!response.ok)
    throw Error(
      (await response.json().catch(() => null))?.detail ||
        "Request failed. Please retry.",
    );
  if (response.status !== 204) return response.json();
}

export function upload(id, file, progress) {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", apiRoot + "/projects/" + id + "/upload");
    xhr.responseType = "json";
    xhr.upload.onprogress = (e) => {
      if (e.lengthComputable) progress(Math.round((e.loaded / e.total) * 100));
    };
    xhr.onload = () =>
      xhr.status === 202
        ? resolve(xhr.response)
        : reject(Error(xhr.response?.detail || "Upload failed."));
    xhr.onerror = () => reject(Error("Lost connection to the API."));
    const data = new FormData();
    data.append("file", file);
    xhr.send(data);
  });
}

const sample = import.meta.glob("../../sample/parcel-tracker/*.py", {
  query: "?raw",
  import: "default",
  eager: true,
});
export function example() {
  const files = Object.fromEntries(
    Object.entries(sample).map(([path, code]) => [
      path.split("/").pop(),
      strToU8(code),
    ]),
  );
  return new File([zipSync(files)], "parcel-tracker.zip");
}

export async function pack(files) {
  if (!files.length) throw Error("Choose a folder containing source files.");
  const contents = Object.create(null);
  let size = 0;
  for (const f of files) {
    const path = f.webkitRelativePath.split("/").slice(1).join("/");
    if (
      !path ||
      /(^|\/)(\.|node_modules\/|venv\/|env\/|build\/|dist\/|target\/|vendor\/|storage\/|__pycache__\/)|secret|credential|private.key|\.min\.(js|css)$|-lock\.json$/i.test(
        path,
      )
    )
      continue;
    if (
      !/\.(py|[cm]?jsx?|tsx?|go|java|rb|rs|php|cs|cpp|c|h|hpp|kt|swift|md|html|css|scss|vue|sql|ya?ml|toml|json|sh)$/i.test(
        path,
      )
    )
      continue;
    if ((size += f.size) > 32 * 1024 ** 2)
      throw Error("Choose a folder with under 32 MiB of source files.");
    contents[path] = new Uint8Array(await f.arrayBuffer());
  }
  if (!Object.keys(contents).length)
    throw Error("No supported code found in this folder.");
  return new File(
    [zipSync(contents, { level: 0 })],
    files[0].webkitRelativePath.split("/")[0] + ".zip",
  );
}

export function when(value) {
  if (!value) return "Not indexed";
  return new Date(value + "Z").toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
  });
}
