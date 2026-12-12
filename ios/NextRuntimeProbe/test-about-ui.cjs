// SPDX-License-Identifier: 0BSD
// Actual pinned iOS About view against the private authenticated backend.
const fs = require("node:fs"), path = require("node:path"), assert = require("node:assert/strict");
const folder=process.argv[2], {chromium,expect}=require(process.argv[3]);
const runtime=JSON.parse(fs.readFileSync(path.join(folder,"next-runtime-info.json")));
assert.equal(new URL(runtime.origin).hostname,"127.0.0.1");
(async()=>{
    const browser=await chromium.launch();
    const proofs=[];
    try {
        for(const width of [390,810]) {
            const context=await browser.newContext({viewport:{width,height:1080}});
            await context.route("**/*",route=>new URL(route.request().url()).origin===runtime.origin
                ? route.continue({headers:{...route.request().headers(),"X-neXt-Session":runtime.capability}}) : route.abort());
            await context.routeWebSocket("**/*",route=>new URL(route.url()).origin===runtime.origin.replace(/^http:/,"ws:")
                ? route.connectToServer():route.close());
            const page=await context.newPage(),errors=[],failedReads=[];
            page.on("pageerror",error=>errors.push(error.message));
            page.on("response",response=>{if(response.url().includes("/api/v1/")&&response.status()>=400)failedReads.push(response.url().split("/api/v1/")[1]);});
            await page.goto(runtime.origin+"/#/about",{waitUntil:"domcontentloaded"});
            const later = page.getByRole("button",{name:"Set up later",exact:true});
            if (width < 640) {
                await expect(later).toBeVisible({timeout:15000});
                await later.click();
                await expect(later).toBeHidden();
            }
            if (width === 810) {
                const close = page.getByRole("button",{name:"Close",exact:true}).last();
                await expect(close).toBeVisible({timeout:15000});
                await close.click();
                await expect(close).toBeHidden();
            }
            await expect(page.getByRole("heading",{name:"About Meshchat neXt",exact:true})).toBeVisible({timeout:30000});
            const response=await context.request.get(runtime.origin+"/api/v1/app/info",{headers:{"X-neXt-Session":runtime.capability}});
            assert.equal(response.status(),200);
            const info=(await response.json()).app_info;
            await expect(page.locator("dl")).toContainText(info.rns_version);
            await expect(page.locator("dl")).toContainText(info.lxmf_version);
            await expect(page.locator("dl")).toContainText(info.python_version);
            await expect(page.getByText("Private app backup",{exact:false})).toBeVisible();
            await expect(page.getByRole("button",{name:"Refresh",exact:true})).toBeVisible();
            await Promise.all([
                page.waitForResponse(response=>response.url().endsWith("/api/v1/app/info")&&response.status()===200),
                page.getByRole("button",{name:"Refresh",exact:true}).click(),
            ]);
            await expect(page.getByText("Loading app information…",{exact:true})).toHaveCount(0);
            const body=await page.locator("body").innerText();
            assert(!body.includes("No integrity violations")&&!body.includes("Secured"));
            const aboutReads=failedReads.filter(value=>/^(app\/(info|sessions|changelog|tutorial)(?:\/|\?|$)|database\/)/.test(value));
            assert.deepEqual(aboutReads,[],"About must not request unavailable desktop services");
            assert.deepEqual(errors,[]);
            await page.screenshot({path:path.join(folder,"about-"+width+".png")});
            proofs.push({width,metadataRead:true,noPageErrors:true,noFailedAboutAPIs:true,noInventedSecurityResult:true,
                unavailableDisabledFixtureServices:failedReads});
            await context.close();
        }
        fs.writeFileSync(path.join(folder,"proof.json"),JSON.stringify({browserOnly:true,RFOff:true,proofs},null,2)+"\n");
        console.log(JSON.stringify({ok:true,proofs}));
    } catch(error) {
        for(const context of browser.contexts())for(const page of context.pages()) {
            await page.screenshot({path:path.join(folder,"failure.png")}).catch(()=>{});
            fs.writeFileSync(path.join(folder,"failure-body.txt"),await page.locator("body").innerText().catch(()=>""));
        }
        throw error;
    } finally { await browser.close(); }
})().catch(error=>{console.error(error);process.exitCode=1;});
