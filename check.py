import json
import os
import smtplib
from email.message import EmailMessage
from playwright.sync_api import sync_playwright

PAGES = {
    "Hoạt động": {"url": "https://ctsv.hust.edu.vn/hoat-dong", "keyword": "/hoat-dong"},
    "Đặt vé": {"url": "https://ctsv.hust.edu.vn/dat-ve", "keyword": "/dat-ve"},
}
STATE_FILE = "state.json"


def load_state():
    try:
        with open(STATE_FILE, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return None


def read_items(page, cfg):
    page.goto(cfg["url"], wait_until="networkidle", timeout=60000)
    page.wait_for_timeout(3000)
    links = page.eval_on_selector_all(
        "a[href]",
        "els => els.map(e => [e.href, (e.innerText || '').trim()])",
    )
    items = {}
    for href, text in links:
        if cfg["keyword"] in href and href.rstrip("/") != cfg["url"] and text:
            items[href] = text[:200]
    return items


def send_email(subject, body):
    user = os.environ["GMAIL_USER"]
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = user
    msg["To"] = user
    msg.set_content(body)
    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as s:
        s.login(user, os.environ["GMAIL_APP_PASSWORD"])
        s.send_message(msg)


def main():
    old_state = load_state()
    first_run = old_state is None
    state = old_state or {}
    alerts = []

    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        for name, cfg in PAGES.items():
            items = read_items(page, cfg)
            if not items:
                print(f"{name}: không đọc được link nào, giữ trạng thái cũ")
                continue
            if name in state:
                old = set(state[name])
                for url, title in items.items():
                    if url not in old:
                        alerts.append(f"[{name}] {title}\n{url}")
            state[name] = list(items)
        browser.close()

    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=1)

    if first_run:
        send_email(
            "Đã bật theo dõi CTSV HUST",
            "Hệ thống bắt đầu theo dõi 2 trang. Bạn sẽ nhận email khi có hoạt động hoặc vé mới.",
        )
    elif alerts:
        send_email("CTSV HUST: có cập nhật mới", "\n\n".join(alerts))

    print("Hoàn tất.")


if __name__ == "__main__":
    main()
