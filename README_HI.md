# ExamLock Lite — Google Forms Browser Monitoring (Python Flask)

**Project type:** Scripting for Cyber Security  
**Stack:** Python 3, Flask, SQLite, HTML, CSS, JavaScript  
**Student installation:** None — students open a shareable web link in a browser.

ExamLock Lite is a lightweight web wrapper for a published Google Forms quiz. The administrator creates an exam in the Flask dashboard, pastes the Google Forms **responder link**, and shares the generated ExamLock URL. The Google Form remains the quiz engine: questions, answers and responses continue to be managed by Google Forms.

> **Important security boundary:** this is browser-level monitoring, not a true kiosk/lockdown browser. A website cannot block Windows/macOS/Linux system shortcuts, prevent task switching, control other applications, or guarantee clipboard restrictions inside a cross-origin Google Forms iframe. Use Windows Assigned Access / Android Lock Task Mode / managed-device policies for strict device lockdown.

---

## 1. Features

### Admin
- First-run administrator setup with password hashing.
- Public About page describing the project, workflow and browser-monitoring limits.
- Create an exam using a published Google Forms responder URL.
- Configure title, description, duration, violation threshold and policy.
- Generate a random public student link.
- Pause or reactivate an exam link.
- View candidate sessions and browser event history.
- Export a per-exam CSV audit report.

### Student
- No EXE, APK, extension or software installation.
- Candidate name and optional roll number capture.
- Request fullscreen when the student starts the exam.
- Show the original Google Form in an embedded frame.
- Countdown timer.
- Responsive student exam interface for phone, tablet and desktop screens.
- Best-effort detection of page visibility changes, browser-window focus loss and fullscreen exit.
- Android/iOS no-install monitoring: switching to another app, putting the browser in the background, or locking the screen may trigger a `mobile_background` event when the browser reports the page as hidden.
- A `mobile_resume` audit event is stored when the student returns; it is informational and does not increase the violation count.
- Best-effort wrapper-page handling for right-click, copy, cut, paste and selected keyboard shortcuts.
- Configurable lock screen after the selected event policy is reached.

### Python cyber-security scripting elements
- `validate_google_form_url()` — allowlists HTTPS Google Forms responder URLs and rejects `/edit` links.
- `secrets.token_urlsafe()` — creates unpredictable public exam/session tokens.
- `hashlib.sha256()` — stores only a hash of the temporary exam session key.
- `werkzeug.security` — salted password hashing and verification for administrators.
- CSRF validation on state-changing requests.
- Persistent failed-login throttling by client IP and account/IP pair.
- Parameterized SQLite queries to reduce SQL injection risk.
- Security response headers and secure cookie options.
- Server-enforced exam deadlines and paused-exam session termination.
- Spreadsheet-formula neutralization in exported CSV audit fields.
- Server-side event audit logging.
- Supporting scripts for link validation, database backup and audit summaries.

---

## 2. Requirements

- Python 3.10 or newer
- Windows 10/11, Linux or macOS for the Flask server
- Modern student browser (Chrome recommended on Android; current Safari/Chrome/Edge on other devices)
- Published Google Form responder link

---

## 3. Run on Windows

1. Install Python 3.10+ and make sure `py` is available in Command Prompt.
2. Extract the project folder.
3. Double-click `run_windows.bat`.
4. Open `http://127.0.0.1:5000` in your browser.
5. On first run, create the administrator account. Use a strong password of at least 12 characters.
6. Sign in and create an exam.

Manual setup (PowerShell):

```powershell
cd ExamLock
py -3 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python app.py
```

For Linux/macOS, run `./run_local.sh`.

---

## 4. Create a Google Forms exam

1. Open your form in Google Forms as its owner.
2. Publish the form / configure who can respond.
3. Copy the **responder link** using Publish or Send / Copy responder link.
4. Confirm that it is a `https://docs.google.com/forms/.../viewform` URL.
5. Do **not** paste the owner/editor URL ending in `/edit`.
6. In ExamLock, select **Create Exam**, enter the title, duration and violation policy, and paste the responder link.
7. Save the exam and copy the generated student link.
8. Open that link in a separate browser profile/device to test before distributing it.

The application appends `embedded=true` to the Google Forms responder URL for the embedded form view. Responses are submitted to Google Forms under the form owner's Google account. ExamLock does not store quiz answers.

**Google Forms settings still apply.** The form may require a Google sign-in, be restricted to an organization, allow only one response, or reject embedding based on its owner settings. Test the exact student responder link while signed out / as a student account before the assessment.

---

## 5. Understanding the monitoring limits

| Signal / control | What this project does | Limitation |
|---|---|---|
| Fullscreen | Requests fullscreen after a button click; records fullscreen exit | Student/browser can exit fullscreen |
| Tab/page switch | Uses the Page Visibility API | Detects hidden-page events; on Android, switching to another app or locking the screen often hides the page, but it cannot stop switching |
| Mobile background / return | Logs `mobile_background` and informational `mobile_resume` events | Browser/OS may suspend the page; delivery is best-effort and some overlays or split-screen states may not cause a hidden event |
| Window focus | Records a browser blur event | Can be triggered by notifications or other normal actions |
| Copy / paste / cut | Handles events in the ExamLock wrapper page | **Cannot reliably intercept events inside the cross-origin Google Forms iframe** |
| Right click / shortcuts | Handles some events in the wrapper page | Does not control browser chrome, OS shortcuts or iframe internals |
| Other applications | No OS-level monitoring | Cannot see or block other apps |
| External display | Not detected | Browser page has no dependable general display-disconnect control |
| Exam termination | Covers the exam page after a policy threshold | Does not guarantee Google Forms auto-submits an unfinished response |

A recorded browser event is only a signal. Do not treat a blur or visibility event as conclusive proof of cheating. OS notifications, accessibility tools, browser UI and accidental clicks can produce events. Configure a sensible threshold and provide an appeal/review process.

---

## 6. Python security scripts

Run these from the project folder with the virtual environment activated.

### Validate a responder URL

```powershell
python tools\validate_form_url.py "https://docs.google.com/forms/d/e/FORM_ID/viewform"
```

### Back up the database

```powershell
python tools\backup_db.py
```

### Print an audit summary

```powershell
python tools\audit_report.py --exam-id 1
```

The CSV export is also available from each exam detail page. Run the unit tests with `python -m unittest discover -s tests -v`.

---

## 7. Deploy so students can open the link remotely

`python app.py` binds to `127.0.0.1` by default. This is local-only. Students on other devices cannot open a `127.0.0.1` link from your admin PC.

`serve.py` binds to `127.0.0.1` by default. For a classroom LAN demo, explicitly set `HOST=0.0.0.0` and allow the chosen port through the local firewall, then share the server PC's LAN address. Do this only on a trusted network.

For internet deployment:
- Deploy to a Python host/VM and run `python serve.py` (Waitress).
- Put the app behind a reverse proxy with valid HTTPS/TLS.
- Keep `COOKIE_SECURE=1` (the default) and set a long random `SECRET_KEY` in the environment.
- Use a persistent, backed-up database path.
- Restrict admin access; consider VPN, IP allowlisting, rate limiting and multi-factor authentication.
- Do not use Flask's development server for a public exam deployment.
- Review Google Forms organization, sign-in and response settings.

Example `.env` values for HTTPS deployment:

```dotenv
SECRET_KEY=replace-with-a-long-random-secret
HOST=127.0.0.1
PORT=5000
COOKIE_SECURE=1
FLASK_DEBUG=0
DATABASE_PATH=/var/lib/examlock/examlock.db
```

Generate a strong secret with:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

---

## 8. Project structure

```text
ExamLock/
├── app.py                    # Flask routes, database, auth, exam APIs
├── serve.py                  # Waitress runner for deployment
├── requirements.txt
├── .env.example
├── run_windows.bat
├── run_local.sh
├── README_HI.md
├── templates/                # Admin, student and error pages
├── static/
│   ├── css/app.css            # Animated cyber / terminal UI
│   └── js/                    # Matrix animation, admin and exam monitoring
├── tools/
│   ├── validate_form_url.py
│   ├── event_policy.py        # Violation count / informational mobile resume logic
│   ├── backup_db.py
│   └── audit_report.py
├── tests/
│   ├── test_url_validation.py
│   └── test_event_policy.py
└── instance/                  # Auto-created DB and generated secret key
```

---

## 9. Academic project summary

**Title:** ExamLock Lite: A Python Flask-Based Browser Monitoring Layer for Google Forms Assessments

**Objective:** To develop a lightweight, web-based assessment wrapper that allows administrators to distribute published Google Forms quizzes through a single link while recording selected browser-side events for audit and review.

**Cyber-security concepts demonstrated:** input validation, URL allowlisting, password hashing, CSRF protection, session tokens, secure HTTP headers, parameterized database access, event logging, data backup, and security limitation analysis.

**Ethical note:** Monitoring is disclosed to candidates before the exam begins. The app does not capture keystrokes generally, take screenshots, access cameras/microphones, inspect other applications, or collect quiz answers. It records only the listed browser-side event types.

## Fullscreen aur Esc key (updated)

Exam start karte waqt project supported desktop browsers mein **Keyboard Lock API** use karke short `Esc` press capture karne ki koshish karta hai. Chrome 130+ mein keyboard capture ke liye browser permission prompt aa sakta hai. Permission allow karne par normal short `Esc` fullscreen exit nahi karega. Browser emergency exit ke liye `Esc` ko long-press karne de sakta hai; is exit ko ExamLock `fullscreen_exit` violation ke roop mein log karta hai (configured policy ke mutabik session lock ho sakta hai).

Keyboard Lock API har browser/platform par available nahi hai aur HTTPS ya localhost jaise secure context ki zaroorat hoti hai. Isliye ise full operating-system kiosk lock na samjhein. Student device par actual OS-level lockdown ke liye managed Windows Assigned Access / kiosk configuration zaroori hai.



## Android / mobile no-install monitoring

The student exam page is responsive and can be opened directly from the ExamLock link in a mobile browser. No APK, EXE, extension or app installation is required. On Android, the browser Page Visibility API can report that the ExamLock page became hidden when the student switches to another app, backgrounds the browser, or turns the screen off. ExamLock sends this as `mobile_background`; when the page becomes visible again it records an informational `mobile_resume` event and refreshes the timer from the server-issued deadline. The resume event is logged but does not add another violation.

Mobile event delivery is best-effort: the browser can suspend network requests or terminate a page, so no web-only system can guarantee that every background action is reported. Some notification shade, picture-in-picture, split-screen, accessibility or OEM-specific states may not hide the page. ExamLock cannot close WhatsApp/other apps, block Android navigation, prevent the user from leaving the browser, or force Android fullscreen. A threshold or immediate violation policy controls whether a reported background event causes the ExamLock page to show its locked screen. This is not equivalent to Android Lock Task Mode or a managed-device kiosk.

For a phone test, deploy ExamLock over HTTPS, open the student link in Chrome on Android, start the exam, then switch to another app and return. Check the admin event history/CSV for `mobile_background` and `mobile_resume`. Test notification and screen-lock cases separately because behavior varies by browser and device manufacturer.


## Google Forms iframe focus false-positive fix

Google Forms iframe par student ke click/typing karne se parent ExamLock window ka `blur` event fire ho sakta hai. Isliye `window_blur` ab audit stream mein record hota hai, lekin violation counter increment nahi karta aur immediate policy se session terminate nahi karta. Isse Google Forms ke radio buttons, checkboxes aur text inputs par normal interaction continue rehta hai.

Actual tab/page hide (`visibility_hidden`), Android background (`mobile_background`), fullscreen exit, restricted shortcuts, wrapper context-menu restriction, page exit aur timer policy pehle ki tarah enabled hain. Context menu ab bhi wrapper page par block hota hai; uska event configured violation policy ke mutabik count hota hai.

---

## GitHub, Railway aur Single EXE

- Git Bash se GitHub upload ke liye `DEPLOY_GITHUB_RAILWAY_HI.md` dekhein.
- Railway deployment ke liye root `Procfile` already configured hai (`python serve.py`). SQLite ko persistent rakhne ke liye Railway Volume `/data` par mount karein aur `DATABASE_PATH=/data/examlock.db` set karein.
- Windows par one-file local executable banane ke liye `build_exe.bat` run karein. Output `dist/ExamLock.exe` hoga.
- EXE local database use karta hai; Railway cloud database ke saath automatic sync nahi hota. Online students ke liye Railway public HTTPS link share karein.
