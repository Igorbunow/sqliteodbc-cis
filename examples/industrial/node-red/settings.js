// Local training instance only. Verification pending on Windows and macOS.
module.exports = {
    uiHost: "127.0.0.1",
    uiPort: 18881,
    httpAdminRoot: false,
    flowFile: "flows.json",
    functionExternalModules: false,
    contextStorage: { default: { module: "memory" } }
};
