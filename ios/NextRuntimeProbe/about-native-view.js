// SPDX-License-Identifier: 0BSD
// This view is staged only into the pinned iOS frontend. Desktop is unchanged.
const __nextIOSAboutData = En.data;
En.data = function () {
    return {...__nextIOSAboutData.call(this), nativeAboutLoading: true, nativeAboutError: ""};
};
En.mounted = function () { void this.loadNativeAbout(); };
En.beforeUnmount = function () {};
En.methods.loadNativeAbout = async function () {
    this.nativeAboutLoading = true;
    this.nativeAboutError = "";
    try {
        const response = await window.api.get("/api/v1/app/info");
        const info = response?.data?.app_info;
        if (!info || info.managed_by !== "ios") throw new Error("Unavailable app information");
        this.appInfo = info;
    } catch (_) {
        this.nativeAboutError = "App information could not be loaded. Tap Retry to try again.";
    } finally { this.nativeAboutLoading = false; }
};
En.render = function () {
    const h = z;
    const info = this.appInfo;
    const button = (label, action, disabled=false) => h("button", {type:"button", class:"secondary-chip px-3 py-2", onClick:action, disabled}, label);
    const details = info ? [
        ["Version", info.version || "Unavailable"],
        ["Build", info.build || "Unavailable"],
        ["Reticulum", info.rns_version || "Unavailable"],
        ["LXMF", info.lxmf_version || "Unavailable"],
        ["LXST", info.lxst_version || "Unavailable"],
        ["Python", info.python_version],
        ["Message database", this.formatBytes(info.database_file_size)],
    ] : [];
    return h("div", {class:"flex flex-col flex-1 min-w-0 overflow-y-auto bg-sem-canvas text-sem-fg", style:{padding:"1rem"}}, [
        h("section", {class:"about-section m-3 sm:m-5 space-y-5", "aria-busy":this.nativeAboutLoading}, [
            h("h1", {class:"text-2xl font-bold"}, "About Meshchat neXt"),
            h("p", {class:"text-sm text-sem-fg-muted"}, "iPhone and iPad"),
            this.nativeAboutLoading ? h("p", {role:"status"}, "Loading app information…") : null,
            this.nativeAboutError ? h("p", {role:"alert"}, this.nativeAboutError) : null,
            info ? h("dl", {class:"grid grid-cols-2 gap-3 text-sm"}, details.flatMap(([name,value]) => [
                h("dt", {class:"font-semibold"}, name), h("dd", {class:"break-all"}, String(value)),
            ])) : null,
            h("div", {class:"flex flex-wrap gap-2"}, [
                button("Tutorial", () => this.showTutorial()),
                button("Changelog", () => this.showChangelog()),
                h("a", {href:"#/licenses", class:"secondary-chip px-3 py-2"}, "Third-party licenses"),
                button(this.nativeAboutError ? "Retry" : "Refresh", () => this.loadNativeAbout(), this.nativeAboutLoading),
            ]),
            h("p", {class:"text-sm text-sem-fg-muted"}, "To save or restore your full setup, open the bell and choose Private app backup."),
            h("p", {class:"text-sm text-sem-fg-muted"}, "Desktop process monitoring and database repair panels are not available in this iOS build."),
        ]),
    ]);
};
