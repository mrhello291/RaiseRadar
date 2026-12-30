# Extras: application tracker and outreach bot

Two features that are **frozen**: they work and get fixes, but no new features. RaiseRadar is about knowing who raised money and who is really hiring; these are conveniences around it. Nothing here runs until you use it. Back to the [README](../README.md).

## Track your applications

![My applications panel and the status menu on each role](screenshot-tracker.png)

Mark roles as **saved, applied, interviewing, offer, rejected or not interested**, add a note, and see the lot in a **My applications** panel at the top of the page. The panel shows when you applied, flags an application with **no news for 14 days** (`follow_up_days`), and warns when the role you applied for is **no longer listed**. Roles you mark _not interested_ disappear from the list (an Undo appears; the _My roles_ filter brings them back).

Two ways to use it:

1. **In the page** (when it is served by `raiseradar serve` or the Docker image): each role has a _My status_ menu, and the expanded role has a note box. Changes are saved at once.
2. **From a terminal**, anywhere, including with a page you open as a file:

```bash
raiseradar track set applied lumenfield perception          # words from the company and title; a unique match is enough
raiseradar track set interviewing "#3" --note "phone screen Monday"
raiseradar track set ignored 3fa9c1d2                        # the 8-character code is shown in the expanded role
raiseradar track add --company Acme --title "Data Engineer" --date 2026-09-01   # found somewhere else (referral, another board)
raiseradar track list            # --status applied, --all to include "not interested"
raiseradar track show "#3"       # details and history;  note --text "..." <words>;  rm "#3"
```

If a search matches several roles, nothing changes and the matches are listed so you can repeat the command with one code.

**Where it lives and what it protects:**

- Your applications are in their own file, **`data/applications.db`**, separate from the job database. The job database is a cache that gets rebuilt and cleaned; this file is the only data in the project that cannot be fetched again, so **back it up** (copy the file; with Docker it is in the `raiseradar-data` volume). Each entry keeps its own copy of the company, title and link, so it still reads fine after the role closes.
- Applications are **never** written to `data.json`, the CSV files or `digest.md`, and a **public report never contains them** (`--public`, `[report] public`, the GitHub Pages build). They are only inside your private `index.html`; set `[tracker] embed_in_report = false` to keep them out of that file too (then only the served page and `track list` show them).
- **Saving from the page is only offered where it is safe:** when the server listens on this computer only (the default), never for a public page, and not when you serve to other machines (`--host 0.0.0.0`) unless you say so with `--tracker` (or `RAISERADAR_TRACKER=1`, which `compose.yaml` sets because its port is limited to `127.0.0.1`). A web page on another site cannot save anything for you: saving needs a token that only this page is given, requests with an unexpected `Host` or `Origin` are refused, and the server sends no cross-site (CORS) permission. There is still **no login**: anyone who can reach the port can read the page, including your applications, so keep it on `127.0.0.1` or behind a password.

## Cold outreach to founders (you approve from your phone)

For roles that fit your portfolio, the bot drafts a short email to the company, asks you on your phone, and sends **only what you approve**.

```
raiseradar me init                 # creates data/me.toml: fill in name, skills, roles wanted, projects (private, git-ignored)
raiseradar me check                # says what is still missing
raiseradar outreach setup          # makes private approval topics + a secret in .env; explains the phone and Gmail steps
raiseradar outreach check          # tests the mail login (sends nothing), the phone notification, your profile
raiseradar outreach run --dry-run  # prints the drafts it would make; stores, asks and sends nothing
raiseradar outreach schedule       # runs `outreach run` every 30 minutes by itself (add --refresh to keep the job data fresh too)
```

When you are happy with the dry run, set `[outreach] enabled = true` in `config.toml`. Each run: reads your taps, checks what you did in Gmail, drafts up to `max_drafts_per_run` new emails, notifies your phone, and sends approved ones.

- **Running it by itself:** `raiseradar outreach schedule [--every MIN] [--refresh]` installs a systemd user timer (Linux). A run missed while the laptop slept happens on wake-up. `--refresh` adds the full run twice a day and a jobs refresh every 4 hours, so new roles keep turning up. `--print` shows the units without installing them, `--off` removes them, and `journalctl --user -u raiseradar-outreach` shows the runs. Timers stop when you log out unless you run `loginctl enable-linger $USER` once. Without systemd (macOS) the command prints cron lines instead. A tap is acted on at the next run, so with the default schedule an approved email goes out within 30 minutes.

- **Phone approval** uses [ntfy](https://ntfy.sh) (free app, no account). The notification shows the recipient, why the role fits (your skills it asks for, the project the email leads with, the years it asks for, where the address was found), the email itself, and the requirements part of the job post, so you can check what the email claims. **Tapping the notification opens the job post.** Buttons: **Send**, **Edit in Gmail** and **Skip**. A tap posts a signed message to a private reply topic; the next run reads it. Nothing listens on your computer. The signature covers the recipient and the exact text, so a forged tap, a replayed tap, or a tap on a draft you later edited does nothing. Approvals not read within about 12 hours may be dropped by the public server: keep the run frequent, or self-host ntfy (`ntfy_server`). **The draft text passes through the ntfy server**, so keep the topic names secret.
- **Who gets mail:** only role addresses (careers@, jobs@, founders@, hello@, ...) published on the company's own site, found through pages `robots.txt` allows, or addresses you add with `outreach contact add <domain> <email>`. Named people's addresses are never scraped or guessed. Only companies whose website is verified (or added by hand) are used, so a namesake is never emailed.
- **No public email? Apply-directly leads.** Most funded startups publish only a contact form. For those, the bot keeps a *lead*: the role, the apply link, a LinkedIn note of at most 300 characters and a short message to paste into an application (no "reply no" footer). One phone notification lists the companies and links; the texts stay on your computer: `raiseradar outreach leads`, `leads --show ID`, `leads --done ID`. If you later add an address (`outreach contact add`), the lead is replaced by a normal email draft. Contact lookups are capped per run (`max_lookups_per_run`) and remembered for 14 days, so a long list is worked through over several runs.
- **What it says:** the drafting model sees only `data/me.toml` and the role. A draft is rejected if it has placeholders, a link that is not in your profile, no signature, or no mention of the company or role; then a plain template is used. Every email ends with a line saying a reply of "no" ends it.
- **Limits:** one email per company, ever, and no automatic follow-ups; companies you applied to are skipped; `daily_cap` (8 per rolling 24 hours); a randomised gap between sends; unanswered drafts expire after `approval_ttl_hours`. `raiseradar outreach block <domain|address>` stops everything for that company.
- **Terminal instead of phone:** `outreach review` (send / skip / block each draft), or `outreach approve ID` / `skip ID`. `outreach status` lists everything.
- **Gmail:** put `OUTREACH_SMTP_USER` and `OUTREACH_SMTP_PASSWORD` (an [app password](https://myaccount.google.com/apppasswords), not your normal one) in `.env`. A sent email is also recorded in your application tracker, so the report reminds you to follow up.
- **Editing a draft:** an ntfy notification cannot hold a text box, so with the mail login set (and IMAP on in Gmail settings, the default) each draft is also put in your **Gmail Drafts**. **Edit in Gmail** opens them: change the email there and send it from Gmail. The bot only reads Drafts and Sent for that one address. Before it sends anything it checks Sent. If you already sent it yourself, the draft becomes `sent_by_you` (and goes in the tracker). If you edited it but have not sent it, the bot does not send its own version and reminds you to send yours (`in_gmail`). If you had emailed that address before, it skips the draft. The bot's copy is moved to Trash after Send, Skip or expiry, but only if you did not change it. If Gmail cannot be reached, a draft with a Gmail copy waits instead of going out. `[outreach] gmail_drafts = false` turns all of this off. `outreach check` tests the IMAP login too.
- **Your responsibility:** you are sending email as yourself. Keep it relevant and honest, answer replies, and respect the laws that apply to you and the recipient (for example CAN-SPAM, or GDPR/PECR for EU companies; role addresses help, but they do not make unwanted mail fine). Replies are not read by the bot: if someone says no, run `outreach block`.
- Drafts, approvals and blocks are in `data/outreach.db`, apart from the job cache. Back it up with `data/applications.db`.
