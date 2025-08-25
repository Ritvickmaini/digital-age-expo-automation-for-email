import time
import gspread
from oauth2client.service_account import ServiceAccountCredentials
from gspread.utils import rowcol_to_a1
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options

# =============================
# CONFIG
# =============================
EMAIL = "support@digitalageexpo.com"
PASSWORD = "G33c@n0404"
SPREADSHEET_NAME = "B2B GH Expo Exhibitors"
SHEET_TAB = "DAE 2025"
BATCH_SIZE = 350
WAIT_TIME = 3600  # seconds

# =============================
# GOOGLE SHEETS SETUP
# =============================
scope = ["https://spreadsheets.google.com/feeds", "https://www.googleapis.com/auth/drive"]
creds = ServiceAccountCredentials.from_json_keyfile_name("credentials.json", scope)
client = gspread.authorize(creds)
sheet = client.open(SPREADSHEET_NAME).worksheet(SHEET_TAB)
headers = sheet.row_values(1)
status_col_index = headers.index("Email-Status") + 1

# =============================
# SELENIUM SETUP
# =============================
chrome_options = Options()
chrome_options.add_argument("--headless=new")
chrome_options.add_argument("--disable-gpu")
chrome_options.add_argument("--window-size=1920,1080")
chrome_options.add_argument("--no-sandbox")
chrome_options.add_argument("--disable-dev-shm-usage")

driver = webdriver.Chrome(options=chrome_options)
wait = WebDriverWait(driver, 20)

# =============================
# LOGIN
# =============================
driver.get("https://server193.geeconglobal.com:2096/")
wait.until(EC.presence_of_element_located((By.ID, "user"))).send_keys(EMAIL)
wait.until(EC.presence_of_element_located((By.NAME, "pass"))).send_keys(PASSWORD + Keys.ENTER)
wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, "a.compose")))

# save cookies for reuse in all tabs
cookies = driver.get_cookies()

# =============================
# MULTIPLE TABS SETUP
# =============================
def setup_tabs(num_tabs=5):
    tabs = [driver.current_window_handle]

    for _ in range(num_tabs - 1):
        driver.execute_script("window.open('about:blank');")
        driver.switch_to.window(driver.window_handles[-1])

        driver.get("https://server193.geeconglobal.com:2096/")

        # Login in this tab
        try:
            wait.until(EC.presence_of_element_located((By.ID, "user"))).send_keys(EMAIL)
            wait.until(EC.presence_of_element_located((By.NAME, "pass"))).send_keys(PASSWORD + Keys.ENTER)

            # Wait until inbox page is fully loaded
            wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, "a.compose")))
            print(f"✅ Logged in tab {_+2}")

        except Exception as e:
            print(f"❌ Login failed in tab {_+2}: {e}")

        tabs.append(driver.current_window_handle)

    driver.switch_to.window(driver.window_handles[0])
    return tabs

# =============================
# SEND EMAIL FUNCTION
# =============================
def send_email_in_tab(tab, name, to_email, stand_url, login_id, password):
    driver.switch_to.window(tab)

    subject = "Manage Your Booth & Get a Glimpse of DAE 2025"
    body = f"""

Dear Exhibitor,

We’re excited to have you on board for the upcoming Digital Age Expo 2025!

To help you make the most of your participation, you can now manage your own booth using the link below:                                       
https://www.youtube.com/watch?v=715P63SF5yw&list=PLYcm1xRrK6dFaTDIsPSDL4kZd-fRKbhsM

In addition, here’s a quick glimpse of what to expect at DAE 2025 — the energy, networking, and opportunities that make this event truly unique:
https://youtu.be/uh-5DAtzueE?si=7mkEQ71TaTXind69

We encourage you to take a moment to update your booth details and explore the preview so you’re fully prepared to showcase your brand at its best.

If you have any questions or need assistance, please don’t hesitate to reach out —our team is here to support you every step of the way.

Looking forward to seeing your brand shine at DAE 2025!

Best regards,
Digital Age Expo Team
"""
    # Compose
    compose_btn = WebDriverWait(driver, 15).until(
        EC.element_to_be_clickable((By.CSS_SELECTOR, "a.compose"))
    )
    compose_btn.click()

    # Recipient
    to_input = WebDriverWait(driver, 15).until(
        EC.presence_of_element_located((By.CSS_SELECTOR, "ul.recipient-input input[type='text']"))
    )
    to_input.send_keys(to_email)
    to_input.send_keys(Keys.TAB)

    # Subject
    subject_field = WebDriverWait(driver, 15).until(
        EC.presence_of_element_located((By.ID, "compose-subject"))
    )
    subject_field.clear()
    subject_field.send_keys(subject)

    # Body
    try:
        iframe = WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, "iframe#compose-body_ifr"))
        )
        driver.switch_to.frame(iframe)
        body_field = WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.ID, "tinymce"))
        )
        driver.execute_script("arguments[0].innerHTML = arguments[1];", body_field, body.replace("\n", "<br>"))
        driver.switch_to.default_content()
    except:
        body_field = WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.ID, "composebody"))
        )
        body_field.clear()
        body_field.send_keys(body)

    # Send
    send_btn = WebDriverWait(driver, 15).until(
        EC.element_to_be_clickable((By.XPATH, "//button[contains(@class,'send')]"))
    )
    driver.execute_script("arguments[0].click();", send_btn)
    print(f"✅ Sent email to {to_email} in tab {tab[-1]}")
    time.sleep(2)

# =============================
# MAIN LOOP
# =============================
def process_emails():
    tabs = setup_tabs(5)
    tab_index = 0

    while True:
        data = sheet.get_all_records()
        batch_updates = []
        total_sent = 0

        for i, row in enumerate(data, start=2):
            name = row.get("Name")
            to_email = row.get("email")
            password = row.get("Password")
            stand_url = row.get("Stand")
            login_id = row.get("Email")
            status = row.get("Email-Status")

            if not stand_url or (not login_id and not password):
                continue
            if not to_email:
                continue
            if status == "Email Sent":
                continue

            try:
                send_email_in_tab(tabs[tab_index], name, to_email, stand_url, login_id, password)
                batch_updates.append({
                    "range": rowcol_to_a1(i, status_col_index),
                    "values": [["Email Sent"]]
                })
                total_sent += 1

            except Exception as e:
                print(f"❌ Failed to send to {to_email}: {e}")
                batch_updates.append({
                    "range": rowcol_to_a1(i, status_col_index),
                    "values": [[f"Failed: {e}"]]
                })

            tab_index = (tab_index + 1) % len(tabs)

            if total_sent >= BATCH_SIZE:
                break

        if batch_updates:
            sheet.batch_update([{"range": u["range"], "values": u["values"]} for u in batch_updates])

        if total_sent == 0:
            print("🎉 All pending emails have been sent.")
            break
        else:
            print(f"⏸️ Sent {total_sent} emails. Waiting {WAIT_TIME//60} minutes...")
            time.sleep(WAIT_TIME)

# =============================
# RUN
# =============================
if __name__ == "__main__":
    process_emails()
    driver.quit()
