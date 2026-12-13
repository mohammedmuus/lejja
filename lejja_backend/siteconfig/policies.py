"""
The standard wording of the policy pages. Admins can replace it in Admin
settings in management. A line starting with "## " is a heading and a blank
line starts a new paragraph. {site_name}, {email}, {phone} and {address} are
filled in from Site settings when the page is shown.
"""
import html

from django.utils.safestring import mark_safe

PRIVACY = (
    "{site_name} keeps the books of retail and wholesale shops: sales, stock, expenses, credit customers and the daily cash count. This page explains what we keep, why, who else handles it and the choices you have. It follows the Personal Data Protection Act of Tanzania.\n"
    "\n"
    "## What we keep\n"
    "\n"
    "About you. Your name and the phone number or email you sign in with, the shop you open, its area and the language you choose. Shop owners and staff sign in with a one-time code, so we keep no password for them.\n"
    "\n"
    "About your shop. Products, prices, stock, sales, expenses and receipt photos, credit customers with their phone numbers and what they owe, staff and what each may do, and the daily cash count. This is your shop's data. We keep it so the shop can use it and we do not sell it.\n"
    "\n"
    "About your devices. The type of phone, the app version, your IP address and the times you sign in. We use these to keep accounts safe and to end sessions you do not recognise.\n"
    "\n"
    "## Who else handles it\n"
    "\n"
    "SMS codes and reminders go through our SMS provider. Plan payments by mobile money go through AzamPay, and we never see your PIN. Email goes through our email provider. Each receives only what it needs for that one message or payment.\n"
    "\n"
    "## How long we keep it\n"
    "\n"
    "Shop records stay while the shop uses {site_name}, so the books stay whole. Staff cannot delete what a shop records; a cancelled record stays with its reason. Backups are kept for 30 days.\n"
    "\n"
    "## Deleting your account\n"
    "\n"
    "Open Settings in the app or on the computer, then Your account, then Delete my account. Every sign in ends and the shops you own close straight away. For 30 days you can change your mind by signing in again, and everything comes back as it was. After 30 days we erase your account, the shops you own and everything recorded in them: products, stock, sales, expenses, customers, staff and receipt photos. Backups that hold them are gone within a further 30 days. We keep only the payments you made for your {site_name} plan, without your phone number, because tax law asks us to. A staff member who deletes their account loses access to the shops they worked in; the shop's records stay with the shop. You can also ask us to delete your account by writing to {email}.\n"
    "\n"
    "## Your choices\n"
    "\n"
    "You can download your shop's records from Reports at any time, ask us to correct something, or delete your account as described above. Write to {email} or call {phone}.\n"
    "\n"
    "## Keeping it safe\n"
    "\n"
    "Connections are encrypted, sign in codes work once for a few minutes, the phone app can be locked with a PIN or fingerprint, and the {site_name} team cannot see your sales or money figures in our management tools.\n"
    "\n"
    "## Contact\n"
    "\n"
    "{site_name}, {address}. Email {email}."
)

TERMS = (
    "These terms apply to everyone who uses {site_name} on a phone or computer.\n"
    "\n"
    "## The service\n"
    "\n"
    "{site_name} helps a shop record sales, stock, expenses and credit, close the day and read reports. It is a tool for keeping books. It does not give tax, legal or financial advice, and the shop owner remains responsible for the shop's records and tax returns.\n"
    "\n"
    "## Plan and payment\n"
    "\n"
    "A new shop starts with a trial. After it, each shop pays the monthly price shown on the website. If a plan is not paid by its end date, the shop keeps working for a few grace days and then becomes read only: records stay and can be read and downloaded, and new sales can be recorded again once the plan is paid.\n"
    "\n"
    "## Your account\n"
    "\n"
    "Keep your phone and the codes we send you to yourself. The shop owner decides who works in the shop and what each person may do. Only the owner can cancel a sale, an expense or a stock change, and every cancelled record keeps its reason. You can delete your account in Settings; the privacy page explains what happens to the data.\n"
    "\n"
    "## Fair use\n"
    "\n"
    "Do not use {site_name} to break the law, to record goods you may not sell, or to try to reach other shops' records. We may pause an account that does.\n"
    "\n"
    "## Availability\n"
    "\n"
    "The app keeps working without internet and sends records when the connection returns. We work to keep the service running and backed up every night, but we cannot promise it will never stop.\n"
    "\n"
    "## Changes and contact\n"
    "\n"
    "We may update these terms and will show the new version here. Questions: {email} or {phone}."
)


def render(text, site):
    """Paragraphs and headings as HTML, with the site's details filled in. Everything typed is escaped first."""
    values = {"site_name": site.site_name, "email": site.email, "phone": site.phone or site.support_whatsapp or "", "address": site.address}
    filled = html.escape(text)
    for key, value in values.items():
        filled = filled.replace("{" + key + "}", html.escape(value))
    out = []
    for block in filled.split("\n\n"):
        block = block.strip()
        if not block:
            continue
        if block.startswith("## "):
            out.append(f"<h2>{block[3:]}</h2>")
        else:
            out.append("<p>" + block.replace("\n", "<br>") + "</p>")
    return mark_safe("".join(out))
