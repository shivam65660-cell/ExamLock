# परियोजना रिपोर्ट: ExamLock Lite

## 1. परियोजना का शीर्षक
**ExamLock Lite: Python Flask आधारित Google Forms परीक्षा निगरानी प्रणाली**

## 2. परिचय
ऑनलाइन परीक्षाओं में केवल Google Forms लिंक साझा करने से परीक्षक को यह जानकारी नहीं मिलती कि विद्यार्थी ने परीक्षा के दौरान परीक्षा पेज को छिपाया, ब्राउज़र विंडो से focus हटाया या fullscreen mode छोड़ा। ExamLock Lite एक हल्का वेब-आधारित wrapper है। इसमें प्रशासक Google Forms का published responder URL जोड़ता है और प्रणाली एक अलग छात्र लिंक बनाती है। विद्यार्थी को कोई EXE, APK या extension install नहीं करना पड़ता। मूल प्रश्न और उत्तर Google Forms में ही रहते हैं।

## 3. उद्देश्य
- Google Forms quiz के लिए एक अलग परीक्षा प्रवेश लिंक उपलब्ध कराना।
- Python Flask के माध्यम से admin console और exam-session APIs बनाना।
- चुने हुए browser-side events का audit record तैयार करना।
- Python scripting के माध्यम से URL validation, token generation, password hashing, reporting और backup प्रदर्शित करना।
- वेबसाइट-आधारित monitoring और वास्तविक operating-system kiosk lockdown के बीच अंतर स्पष्ट करना।

## 4. प्रयुक्त तकनीक
| तकनीक | उपयोग |
|---|---|
| Python 3 | Backend scripting और security utilities |
| Flask | HTTP routes, sessions, admin panel, APIs |
| SQLite | Admin, exam, session और event metadata |
| HTML5 | Admin और student interfaces |
| CSS3 | Responsive cyber-themed UI और animation; mobile viewport और safe-area styling |
| JavaScript | Fullscreen request, timer, visibility/focus event monitoring और mobile background/resume signals |
| Google Forms | प्रश्न, quiz और वास्तविक responses का storage |

## 5. कार्यप्रणाली
1. पहली बार चलाने पर admin अपना username/password बनाता है।
2. Admin Google Forms से published responder link कॉपी करता है।
3. Flask backend URL को HTTPS और Google Forms host/path allowlist के विरुद्ध validate करता है।
4. Valid URL के लिए random exam token generate होता है।
5. विद्यार्थी exam token वाले URL को खोलकर अपना नाम दर्ज करता है।
6. Start action पर browser fullscreen request किया जाता है और backend में exam session बनाया जाता है।
7. Google Forms responder page iframe में load होता है।
8. Desktop पर browser visibility/focus/fullscreen signals और mobile पर app-background/screen-lock से जुड़े visibility signals server पर दर्ज होते हैं।
9. Mobile page foreground में लौटने पर informational resume event दर्ज होता है; यह अलग violation नहीं गिना जाता। Timer absolute server-issued deadline से फिर update होता है।
10. Configured threshold पूरा होने पर ExamLock page पर locked state दिखाता है।
11. Admin dashboard candidate sessions और CSV audit report देख सकता है।

## 6. Cyber Security Scripting
- **Input validation:** केवल HTTPS `docs.google.com/forms/.../viewform` responder links स्वीकार किए जाते हैं। `/edit` और अनजान hosts reject होते हैं।
- **Password security:** Admin passwords Werkzeug के सुरक्षित password-hashing helper द्वारा one-way hash के रूप में संग्रहित होते हैं।
- **Token security:** `secrets` module से unpredictable exam/session tokens बनाए जाते हैं।
- **Session-key handling:** Temporary key का SHA-256 hash database में रखा जाता है; raw key database में नहीं रखी जाती।
- **CSRF protection:** State-changing HTTP requests पर session-bound token validate होता है।
- **SQL injection mitigation:** Database operations parameterized SQL queries से होते हैं।
- **Security headers:** MIME sniffing, framing, referrer और browser permissions पर सीमाएँ लगाई जाती हैं।
- **Audit trail:** Candidate session और browser event timestamps server-side SQLite में दर्ज होते हैं।
- **Backup/reporting scripts:** Python scripts SQLite backup और audit summary तैयार करते हैं।

## 7. मुख्य सीमाएँ और नैतिक उपयोग
यह प्रोजेक्ट browser-level monitoring demonstration है, पूर्ण kiosk browser नहीं। Android पर Page Visibility API से app switch, browser background या screen lock के बाद पेज hidden होने का signal मिल सकता है; लौटने पर `mobile_resume` audit event दर्ज होता है। यह व्यवहार browser और device पर निर्भर करता है तथा network delivery best-effort है। Notification shade, split-screen, picture-in-picture या कुछ OEM व्यवहार में hidden event न भी मिले। Browser JavaScript operating-system shortcuts को block नहीं कर सकती, दूसरी applications को बंद/नियंत्रित नहीं कर सकती और cross-origin Google Forms iframe के भीतर clipboard या keyboard events को भरोसेमंद तरीके से inspect नहीं कर सकती। Fullscreen request को विद्यार्थी/browser exit कर सकता है। Browser blur/visibility event notifications या सामान्य actions से भी आ सकता है; इसलिए इसे cheating का निर्णायक प्रमाण नहीं मानना चाहिए। Strict lockdown के लिए institution-managed devices पर Windows Assigned Access या Android Lock Task Mode जैसी OS-level policy चाहिए।

प्रणाली camera, microphone, screenshots, general keystroke logging या अन्य applications की जासूसी नहीं करती। विद्यार्थी को exam शुरू करने से पहले monitoring के बारे में बताया जाता है।

## 8. परीक्षण योजना
| परीक्षण | अपेक्षित परिणाम |
|---|---|
| Valid published responder URL | Accept |
| URL ending in `/edit` | Reject |
| Non-Google HTTPS host | Reject |
| HTTP (non-HTTPS) URL | Reject |
| Incorrect admin password | Access denied |
| Missing CSRF token | Request rejected |
| Student exam start | Session record created |
| Browser visibility event | Audit event created |
| Android app background / screen lock | `mobile_background` audit event created when the page becomes hidden |
| Android browser foreground return | `mobile_resume` audit event created without increasing violation count |
| Violation threshold reached | ExamLock student page locked |
| CSV export | Candidate/session/event rows downloaded |

Standalone URL validation tests चलाने के लिए:

```bash
python -m unittest discover -s tests -v
```

## 9. निष्कर्ष
ExamLock Lite यह प्रदर्शित करता है कि Python Flask और browser scripting के माध्यम से Google Forms पर एक हल्की examination monitoring layer बनाई जा सकती है। इसमें secure coding के कई बुनियादी सिद्धांत उपयोग किए गए हैं। साथ ही इसकी सीमाएँ स्पष्ट रखी गई हैं, ताकि web-based detection को वास्तविक operating-system lockdown या cheating-proof system समझने की गलती न हो।

## 10. भविष्य में सुधार
- Institution-managed Windows PCs के लिए Assigned Access deployment guide।
- Candidate login / one-time access codes और enrollment integration।
- Server-side rate limiting तथा multi-factor admin authentication।
- Managed-device inventory और central log retention।
- Proctor review workflow और false-positive appeal mechanism।

## Fullscreen Escape-Key Handling (Progressive Enhancement)

The student exam page uses the browser Keyboard Lock API, when supported, to capture a short Escape key press while JavaScript-initiated fullscreen mode is active. This improves exam continuity in compatible desktop browsers. The browser may require user permission, and it retains an emergency exit mechanism (such as a long Escape press). Unsupported browsers fall back to fullscreen-exit event logging and the configured violation policy. This is not an operating-system lockdown mechanism.



## 11. मोबाइल फोन पर बिना APK monitoring

Student page को responsive बनाया गया है, ताकि वही ExamLock URL मोबाइल Chrome/browser में खुल सके। Android पर कोई APK install करने की आवश्यकता नहीं है। JavaScript में Page Visibility API का उपयोग कर `document.hidden` होने पर `mobile_background` event server को भेजा जाता है। विद्यार्थी ExamLock page पर लौटता है तो `mobile_resume` informational event दर्ज होता है और timer absolute deadline से पुनः calculate होता है। `mobile_resume` violation counter नहीं बढ़ाता।

यह सुविधा दूसरे app को forcibly close नहीं करती और Android Home/Recent Apps navigation को block नहीं करती। यदि admin ने Immediate policy चुनी है, तो server को प्राप्त `mobile_background` event पहली violation पर ExamLock session terminate कर सकता है। Threshold policy में निर्धारित संख्या तक events दर्ज होने के बाद lock screen दिखाई जाती है। मोबाइल browser background में suspend हो सकता है, इसलिए event delivery guaranteed नहीं है।

Mobile event policy के लिए `tools/event_policy.py` अलग pure Python module है। इसके unit tests `tests/test_event_policy.py` में दिए गए हैं।


## Google Forms iframe focus se hone wala false-positive fix

Testing mein dekha gaya ki Google Forms ke cross-origin iframe ke controls par click karne se parent ExamLock page ka `window.blur` event fire ho sakta hai. Purani policy is event ko violation maankar `immediate` mode mein session terminate kar deti thi. Updated implementation mein `window_blur` ko audit-only event banaya gaya hai. Iska event log preserve rahega, lekin violation counter nahi badhega. Actual page visibility change, Android backgrounding, fullscreen exit, restricted shortcuts aur context-menu restrictions ki policy preserve ki gayi hai.
