# Free tools sign-up: one-time setup (about 5 minutes)

The page evolifeval.com/free unlocks the three PDFs the moment someone enters
an email. This script saves each sign-up to a **private Google Sheet** that
only you can see, emails the visitor the download links, and emails you when a
Head / Director / VP signs up.

1. Open sheets.google.com, signed in as your personal Gmail.
   Create a blank sheet named **EvoLV free tools sign-ups**.
2. In the sheet: **Extensions > Apps Script**. Delete what is there, paste all
   of `signup-collector.gs`, and press Save.
3. In the function list at the top choose **testSetup** and press **Run**.
   Google asks you to approve: choose your account, then Advanced > Go to
   project > Allow. (It needs the Sheet and "send email as you".)
   You should get a test row in the "Signups" tab and two test emails.
4. **Deploy > New deployment**. Gear icon > **Web app**.
   - Execute as: **Me**
   - Who has access: **Anyone**
   Press Deploy and copy the **Web app URL** (ends in `/exec`).
5. Send that URL to Claude. It goes into `SHEET_URL` in
   `website/free/index.html`, then the site is pushed.

"Anyone" lets the website post into the script. It does not open the Sheet:
the Sheet stays private to you.

## When sreejith@evolifeval.com mail works

The copy email goes out from your Gmail. Once the evolifeval.com MX record
is fixed, set `REPLY_TO = 'sreejith@evolifeval.com'` in the script, Save,
then Deploy > Manage deployments > edit (pencil) > Version: New version >
Deploy. The web app URL stays the same.

## Knowing which video sent them

Link to the page with a source tag, for example
`evolifeval.com/free?src=fda-video`. It lands in the "Source" column.

## Moving the list to a newsletter later

File > Download > CSV from the Sheet, then import into Kit, Beehiiv,
Mailchimp or LinkedIn. Everyone on it agreed to the weekly note on the form.

## Limits

A personal Gmail account can send about 100 emails a day from a script. Past that the row is still saved, only
the copy email is skipped that day.
