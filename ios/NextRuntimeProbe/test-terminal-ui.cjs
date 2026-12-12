// SPDX-License-Identifier: 0BSD
// Actual released RNX/RNSh controls with private, stopped sessions and RF off.
const fs = require("node:fs");
const path = require("node:path");
const assert = require("node:assert/strict");
const folder = process.argv[2];
const {chromium, expect} = require(process.argv[3]);
const runtime = JSON.parse(fs.readFileSync(path.join(folder, "next-runtime-info.json")));
const origin = runtime.origin;
assert.equal(new URL(origin).hostname, "127.0.0.1");
(async () => {
    const browser = await chromium.launch();
    const proofs = [];
    try {
        const context = await browser.newContext({viewport:{width:810,height:1080}});
        let blockedExternal = 0;
        await context.route("**/*", async route => {
            if (new URL(route.request().url()).origin !== origin) {
                ++blockedExternal; return route.abort();
            }
            return route.continue({headers:{...route.request().headers(),"X-neXt-Session":runtime.capability}});
        });
        await context.routeWebSocket("**/*", route => {
            if (new URL(route.url()).origin === origin.replace(/^http:/,"ws:")) route.connectToServer();
            else { ++blockedExternal; route.close(); }
        });
        const headers = {"X-neXt-Session":runtime.capability};
        const csrf = await (await context.request.get(origin+"/api/v1/auth/csrf",{headers})).json();
        const post = async (suffix,data) => {
            const response = await context.request.post(origin+"/api/v1/"+suffix,
                {headers:{...headers,"X-CSRF-Token":csrf.csrf_token,Origin:origin},data});
            assert(response.ok(),await response.text()); return response.json();
        };
        const page = await context.newPage();
        const errors = [];
        page.on("pageerror", error=>errors.push(error.message));
        for (const tool of ["rnx","rnsh"]) {
            await post(tool+"/sessions",{mode:tool==="rnx"?"execute":"connect",name:"Private toolbar "+tool,
                destination:"a1".repeat(16),remote_command:"/bin/echo private-layout-only",autostart:false});
            await page.goto(origin+"/#/"+tool,{waitUntil:"domcontentloaded"});
            const start = page.getByRole("button",{name:"Start",exact:true});
            await expect(start).toBeVisible({timeout:30000});
            const header = start.locator("..").locator("..");
            const terminal = header.locator("..");
            for (const width of [554,320,240,554]) {
                await terminal.evaluate((element,width)=>{
                    element.style.width=width+"px";
                    element.style.maxWidth=width+"px";
                    element.style.minWidth=width+"px";
                },width);
                const buttons = header.getByRole("button");
                await expect.poll(async()=>buttons.evaluateAll(elements=>elements.every(element=>{
                    const r=element.getBoundingClientRect();
                    const hit=document.elementFromPoint(r.x+r.width/2,r.y+r.height/2);
                    return hit===element||element.contains(hit);
                })),{timeout:5000,message:tool+" "+width+": all controls must be reachable"}).toBe(true);
                const geometry = await buttons.evaluateAll(elements=>elements.map(element=>{
                    const r=element.getBoundingClientRect();
                    const hit=document.elementFromPoint(r.x+r.width/2,r.y+r.height/2);
                    return {label:element.getAttribute("aria-label"),x:r.x,y:r.y,width:r.width,height:r.height,
                        hit:hit===element||element.contains(hit)};
                }));
                assert.equal(geometry.length,6,"All terminal controls must remain present");
                for (let i=0;i<geometry.length;i++) {
                    const a=geometry[i];
                    assert(a.hit,`${tool} ${width}: ${a.label} is obscured`);
                    for (const b of geometry.slice(i+1)) {
                        const overlapX=Math.min(a.x+a.width,b.x+b.width)-Math.max(a.x,b.x);
                        const overlapY=Math.min(a.y+a.height,b.y+b.height)-Math.max(a.y,b.y);
                        assert(overlapX<=0.5||overlapY<=0.5,`${tool} ${width}: ${a.label} overlaps ${b.label}`);
                    }
                }
                await expect(start).toBeEnabled();
                proofs.push({tool,width,geometry});
                await page.screenshot({path:path.join(folder,tool+"-"+width+".png")});
            }
            // Click only the sessions toggle. Start is never pressed; no command is sent.
            const toggle = header.getByRole("button").first();
            const drawer = page.locator("aside").filter({has:page.getByRole("button",{name:new RegExp("Private toolbar "+tool)})});
            await expect(drawer).toBeHidden();
            await toggle.click();
            await expect(drawer).toBeVisible();
            // Selecting the saved stopped session closes the compact drawer.
            await drawer.getByRole("button",{name:new RegExp("Private toolbar "+tool)}).click();
            await expect(drawer).toBeHidden();
            await expect(start).toBeVisible();
            const saved = await (await context.request.get(origin+"/api/v1/"+tool+"/sessions",{headers})).json();
            assert.equal(saved.sessions.length,1);
            assert.equal(saved.sessions[0].status,"stopped");
        }
        assert.deepEqual(errors,[]);
        fs.writeFileSync(path.join(folder,"proof.json"),JSON.stringify({browserOnly:true,RFOff:true,
            commandsSent:0,sessionsToggleClicked:true,blockedExternal,proofs},null,2)+"\n");
        console.log(JSON.stringify({ok:true,widths:proofs.map(row=>[row.tool,row.width])}));
    } catch (error) {
        for (const context of browser.contexts()) for (const page of context.pages()) {
            await page.screenshot({path:path.join(folder,"failure.png")}).catch(()=>{});
            fs.writeFileSync(path.join(folder,"failure-body.txt"),await page.locator("body").innerText().catch(()=>""));
        }
        throw error;
    } finally { await browser.close(); }
})().catch(error=>{console.error(error);process.exitCode=1;});
