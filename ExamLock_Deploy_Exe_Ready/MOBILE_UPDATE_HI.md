# ExamLock Lite — Mobile No-Install Update

## Kya add hua?

- Student exam page ke layout ko mobile phone/tablet ke liye responsive banaya gaya.
- Student ko ab bhi sirf ExamLock URL chahiye; APK, EXE, extension ya app install nahi karna.
- Android browser par Page Visibility API `document.hidden` report kare to `mobile_background` event server par bheja jata hai.
- Browser exam page par wapas aaye to `mobile_resume` informational audit event store hota hai.
- `mobile_resume` violation counter nahi badhata; `mobile_background` violation count badhata hai.
- Timer page foreground mein lautne par server-issued absolute deadline se dobara calculate hota hai.
- Mobile event policy ko `tools/event_policy.py` mein alag rakha gaya aur unit tests add kiye gaye.

## Mobile par test kaise karein?

1. Project ko HTTPS hosting par deploy karein. `localhost` sirf usi device par local testing ke liye hai; admin PC ka `127.0.0.1` phone par nahi khulega.
2. Android phone par Chrome mein ExamLock student URL open karein.
3. Candidate name enter karke **Start Exam** tap karein.
4. Google Form iframe load hone dein.
5. Home/Recent Apps se koi doosra app kholkar wapas Chrome mein aayein.
6. Admin dashboard ke exam detail page par **Recent audit events** check karein.
7. `mobile_background` aur `mobile_resume` entries milni chahiye. CSV export mein bhi ye event types rahenge.

## Lock policy

- **Lock after threshold:** Admin ke set kiye gaye number of violation events ke baad ExamLock page lock hota hai. Background/resume pair mein sirf background event violation count karta hai.
- **Lock on first recorded event (Immediate):** Server ko pehla `mobile_background` event milne par ExamLock session terminate ho sakta hai.

## Limitations — zaroor padhein

- Browser app ko forcibly close nahi kar sakta aur Android Home/Recent Apps navigation ko block nahi karta.
- Page Visibility API aam taur par doosri app par switch, browser background, tab hidden ya screen lock par page ko hidden report karti hai. Notification shade, split-screen, picture-in-picture, OEM-specific behaviour, browser suspension aur network failure ki wajah se har action report hona guaranteed nahi hai.
- Event delivery best-effort hai. Browser process kill ho jaye ya network na ho to event server tak na pahunch sake.
- Mobile fullscreen browser support par depend karta hai; website Android OS ko kiosk mode mein nahi daal sakti.
- Strict device lockdown ke liye organization-managed Android device aur Android Lock Task Mode / MDM policy chahiye.
- Google Forms iframe cross-origin hai; ExamLock uske andar copy/paste ko reliably block ya Google Form ke internal state ko verify nahi kar sakta.

## Tests

Project root mein:

```bash
python -m unittest discover -s tests -v
```

Current update ke 9 unit tests pass hue. Actual phone/browser behaviour ko target Android phone aur deployed HTTPS URL par manually test karna abhi bhi zaroori hai.
