"""Playwright research adapter for explicitly authorized synthetic HTML only."""
from novel_gateway import Blocked, redact
class FixtureAdapter:
    isolated=True
    def __init__(self,page,scope):
        self.page=page; self.scope=scope
    async def locate(self,target):
        if self.page.url!="about:blank": raise Blocked("navigation_changed")
        loc=self.page.get_by_role(target["role"],name=target["name"],exact=True)
        if await loc.count()!=1: raise Blocked("missing_or_ambiguous_target")
        return loc
    async def condition(self,c):
        loc=self.page.get_by_role(c["target"]["role"],name=c["target"]["name"],exact=True)
        n=await loc.count()
        if n>1: raise Blocked("ambiguous_condition")
        state=c["state"]
        if n==0: return state=="hidden"
        if state in ("visible","hidden"): return (await loc.is_visible())==(state=="visible")
        return (await loc.is_checked())==(state=="checked")
    async def act(self,step,slots):
        loc=await self.locate(step["target"])
        fail=not await loc.is_visible() or not await loc.is_enabled()
        if fail: raise Blocked("target_unavailable")
        op=step["action"]
        if op=="click": await loc.click(timeout=1500)
        elif op=="fill": await loc.fill(str(slots[step["parameter"]]),timeout=1500)
        elif op=="select": await loc.select_option(label=str(slots[step["parameter"]]),timeout=1500)
        elif op=="press": await loc.press(step["key"],timeout=1500)
        else: raise Blocked("unsupported_action")
        if self.page.url!="about:blank": raise Blocked("navigation_changed")
    async def observe(self):
        # Observable UI only; caller gates before use. Never print/retain this.
        return await self.page.locator("body").aria_snapshot(timeout=1500)

async def isolated_page(browser,html):
    context=await browser.new_context(accept_downloads=False,service_workers="block")
    await context.route("**/*",lambda route:route.abort())
    page=await context.new_page()
    await page.set_content(html)
    return context,page
