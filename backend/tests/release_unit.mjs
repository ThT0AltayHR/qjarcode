// Unit test for release fallback parsing (GitHub releases + PyPI) with mocked fetch/KV/cache.
// Run: npx esbuild src/release.ts --bundle --format=esm --platform=neutral --outfile=/tmp/release.mjs && node tests/release_unit.mjs
import assert from "node:assert";
globalThis.caches = { default: { match: async () => undefined, put: async () => {} } };
globalThis.fetch = async (url) => {
  if (String(url).includes("api.github.com")) return new Response(JSON.stringify([
    { tag_name: "brain-3.7", draft: false, body: "", assets: [{ name: "x.zip", size: 1, browser_download_url: "z" }] },
    { tag_name: "v1.2.0+5", draft: false, body: "## TR\nYeni güncelleme ekranı\n## EN\nNew update screen\nmin_supported_apk_code: 3\nmin_supported_cli: 1.0.0",
      assets: [{ name: "QJarCode.apk", size: 52428800, digest: "sha256:" + "ab".repeat(32), browser_download_url: "https://github.com/x/releases/download/v1.2.0+5/QJarCode.apk" }] },
  ]), { status: 200 });
  if (String(url).includes("pypi.org")) return new Response(JSON.stringify({ info: { version: "1.3.1" } }), { status: 200 });
  return new Response("", { status: 404 });
};
const { releaseInfo, releaseCheck, cmpVersion } = await import("/tmp/release.mjs");
let kvVal = null;
const env = { KV: { get: async () => kvVal }, CLI_VERSION: "1.0.0", APK_VERSION: "1.0.0", APK_VERSION_CODE: "1", APK_URL: "d", PYPI_URL: "p", GITHUB_URL: "https://github.com/ThT0AltayHR/qjarcode" };
const r = await releaseInfo(env);
assert.equal(r.cli_version, "1.3.1"); assert.equal(r.apk_version, "1.2.0"); assert.equal(r.apk_version_code, 5);
assert.equal(r.apk_size, 52428800); assert.equal(r.apk_sha256, "ab".repeat(32)); assert.equal(r.min_supported_apk_code, 3);
assert.equal(r.changelog_tr, "Yeni güncelleme ekranı"); assert.ok(r.changelog_en.startsWith("New update screen"));
let c = await releaseCheck(env, new URL("https://x/?platform=android&version=2"));
assert.equal(c.update_available, true); assert.equal(c.mandatory, true);
c = await releaseCheck(env, new URL("https://x/?platform=android&version=1.1.0%2B4"));
assert.equal(c.update_available, true); assert.equal(c.mandatory, false);
c = await releaseCheck(env, new URL("https://x/?platform=cli&version=1.3.1"));
assert.equal(c.update_available, false);
kvVal = { cli_version: "2.0.0", min_supported_cli: "1.5.0" };
c = await releaseCheck(env, new URL("https://x/?platform=cli&version=1.3.1"));
assert.equal(c.update_available, true); assert.equal(c.mandatory, true); assert.equal(c.latest, "2.0.0");
assert.equal(cmpVersion("1.10.0", "1.9.9"), 1); assert.equal(cmpVersion("v1.0", "1.0.0"), 0);
console.log("release unit tests: all passed");
