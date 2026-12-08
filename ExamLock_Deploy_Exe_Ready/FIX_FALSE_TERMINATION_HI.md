# ExamLock Lite – False Termination Fix (Hindi)

## Samasya ka karan

Google Forms ExamLock page ke andar cross-origin `iframe` mein load hota hai. Jab student Google Form ke radio button, checkbox, text field ya doosre control par click karta hai, browser focus embedded iframe ko de sakta hai. Is process mein parent ExamLock page par `window.blur` event fire ho sakta hai. Purane event policy mein `window_blur` ko violation maana gaya tha; `immediate` policy mein isliye valid form interaction par bhi session terminate ho raha tha.

## Is update mein kya badla

1. `window_blur` ab audit log mein record hota hai, lekin violation count nahi badhata. Isse Google Forms iframe ke normal clicks se session terminate nahi hoga.
2. `context_menu` event wrapper page par pehle ki tarah block hota hai aur configured policy ke mutabik violation count karta hai.
3. Actual tab/page hidden event (`visibility_hidden`) pehle ki tarah violation hai.
4. Android background event (`mobile_background`), fullscreen exit, restricted shortcuts, page exit aur timer expiry ki policy same rakhi gayi hai.
5. Existing UI, Google Forms embed, timer, mobile monitoring, admin dashboard aur CSV reporting ko remove nahi kiya gaya.

## Update karne ka tareeqa

1. Flask server stop karein (`Ctrl+C`).
2. Existing `instance/examlock.db`, `.env` aur `instance/secret_key` ka backup rakhein.
3. Updated ZIP extract karein.
4. Updated source files ko existing project par replace karein. Apna `.env`, database aur secret key preserve karein.
5. Server restart karein.
6. Exam ko nayi session se start karke Google Form ke radio/checkbox/text input, Submit aur normal page clicks test karein.

## Expected test

- Google Forms option click: session active rahe.
- Google Forms text field mein typing: session active rahe.
- ExamLock wrapper par right-click/context menu: browser context menu blocked ho aur violation policy pehle ki tarah apply ho.
- Window focus change: audit-only event; session active rahe, kyunki embedded Google Forms focus bhi `window_blur` trigger kar sakta hai.
- Browser tab ko hide/switch karna: `visibility_hidden` violation policy ke hisaab se count hoga.
- Android browser background: `mobile_background` policy ke hisaab se count hoga.

## Note

Google Forms iframe cross-origin hai. ExamLock wrapper uske internal click, context-menu, copy/paste events ko reliably inspect ya control nahi kar sakta. `window_blur` ko violation banana technically unreliable tha, isliye usko informational audit event banaya gaya hai. Genuine tab hiding ko alag `visibility_hidden` event se monitor kiya jaata hai.
