import asyncio
from playwright.async_api import Page, async_playwright
from playwright_stealth import Stealth

from .config import *
# from .session_managerimport update_session
from .captcha_solver import captcha_solver
from .exceptions import *



async def _has_toast(page: Page, text: str, timeout_ms: int = 1500) -> bool:
    try:
        return await page.locator("span.toast-title", has_text=text).first.is_visible(
            timeout=timeout_ms
        )
    except Exception:
        return False


async def get_authenticated_session(keep_browser: bool = False) -> dict:
    """
    Returns:
        {
            "cookies": dict,
            "xsrf_token": str,
            "cookie_header": str,
            ...
        }
    Browser is closed automatically after login unless keep_browser=True.
    """
    host_session_id_container = [None]
    session_ready = False

    def extract_host_session_id(request):
        """Playwright request handler to check headers for the target ID."""
        if "tmsapi" in request.url:
            headers = request.headers
            if "host-session-id" in headers and host_session_id_container[0] is None:
                host_session_id_container[0] = headers["host-session-id"]
                print(f"✅ Host Session ID Captured: {host_session_id_container[0]}")

    playwright = await async_playwright().start()
    browser = None

    try:
        user_agent = (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        )

        if ENVIRONMENT == "live":
            browser = await playwright.chromium.launch(headless=True)
            context = await browser.new_context(
                user_agent=user_agent,
                viewport={"width": 1920, "height": 1080},
            )
            page = await context.new_page()
            stealth = Stealth()
            await stealth.apply_stealth_async(page)
        else:
            browser = await playwright.chromium.launch(headless=False)
            context = await browser.new_context(user_agent=user_agent)
            page = await context.new_page()

        # Register once outside the retry loop
        page.on("request", extract_host_session_id)

        await page.goto(f"{BASE_URL}/login")

        for attempt in range(1, MAX_CAPTCHA_ATTEMPTS + 1):
            await page.wait_for_load_state("networkidle")

            await page.get_by_role("textbox", name="Client Code/ User Name").fill(CLIENT_CODE)
            await page.get_by_role("textbox", name="Password").fill(PASSWORD)

            captcha_img_locator = page.locator("img[alt='Captcha']")
            await captcha_img_locator.wait_for(state="visible", timeout=30000)

            print("solving captcha")
            captcha_text = await captcha_solver(
                captcha_locator=captcha_img_locator, save_for_debug=True
            )
            print(f"Solved CAPTCHA: {captcha_text}")

            await page.locator("#captchaEnter").fill(captcha_text)
            await page.get_by_role("button", name="Login").click()

            await asyncio.sleep(2)

            if page.url.startswith(f"{BASE_URL}/tms/client/dashboard"):
                break

            if page.url.rstrip("/").endswith("/tms/changepassword") or "/changepassword" in page.url:
                print("⚠️ TMS password expired — redirected to change password page.")
                # TODO: trigger Discord alert here or automate password change flow
                raise PasswordExpiredError("TMS password expired; redirect to /tms/changepassword.")

            wrong_creds, wrong_captcha = await asyncio.gather(
                _has_toast(page, "Please enter a correct username and password"),
                _has_toast(page, "Wrong Captcha!"),
            )

            if wrong_creds:
                print("❌ Invalid username/password or wrong broker TMS URL.")
                # TODO: trigger Discord alert here
                raise InvalidCredentialsError()

            if wrong_captcha:
                print(f"❌ Wrong CAPTCHA (attempt {attempt}/{MAX_CAPTCHA_ATTEMPTS}) — retrying...")
                continue

            print(f"⚠️ Unknown login failure (attempt {attempt}/{MAX_CAPTCHA_ATTEMPTS}) — retrying...")
            await page.reload()
        else:
            # TODO: trigger Discord alert here
            raise MaxCaptchaRetriesExceeded(MAX_CAPTCHA_ATTEMPTS)

        await page.wait_for_url("**/tms/client/**", timeout=30_000)

        cookies = await context.cookies()
        cookies_dict = {c["name"]: c["value"] for c in cookies}
        xsrf = cookies_dict.get("XSRF-TOKEN", "")
        cookie_header = "; ".join(f"{k}={v}" for k, v in cookies_dict.items())

        print("Login successful — session captured")

        host_session_id = (
            host_session_id_container[0]
            if host_session_id_container[0] is not None
            else "NOT_FOUND"
        )
        print(
            f"cookie : {cookies_dict}, \n xsrf_token : {xsrf}, "
            f"\n cookie_header: {cookie_header} \n host_session_id: {host_session_id}"
        )

        result = {
            "cookies": cookies_dict,
            "xsrf_token": xsrf,
            "cookie_header": cookie_header,
            "context": context,
            "browser": browser,
            "playwright": playwright,
            "host_session_id": host_session_id,
            "original_cookies": cookies.copy(),
        }
        session_ready = True

        # await update_session(result)
        return result

    finally:
        if not (keep_browser and session_ready):
            if browser is not None:
                await browser.close()
            await playwright.stop()


# ────── ONLY FOR QUICK TESTING ──────
if __name__ == "__main__":
    asyncio.run(get_authenticated_session())