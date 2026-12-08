# ExamLock Lite – Escape Key Update

## Kya badla?
- Fullscreen activate hote hi supported browsers mein `navigator.keyboard.lock(['Escape'])` call hota hai.
- Permission milne par status bar `MONITORING + ESC LOCK` dikhata hai.
- Normal short `Esc` press capture hota hai; browser emergency exit ke liye long-press allow kar sakta hai.
- Browser support/permission na mile to fullscreen exit `fullscreen_exit` event ke roop mein log hota hai.

## Kaise update karein?
1. Purana Flask server `Ctrl+C` se stop karein.
2. Updated ZIP extract karein.
3. Apne purane project ke `.env` aur `instance/examlock.db` ka backup rakhein.
4. Updated project files se purane code ko replace karein. Existing `.env` aur database ko preserve karein.
5. Server restart karein.
6. Latest Chrome/Edge desktop mein student link HTTPS ya localhost se kholen.
7. Exam start karein. Browser Keyboard Lock permission maange to allow karein.
8. Status bar mein `MONITORING + ESC LOCK` verify karein. Ab ek normal short `Esc` press test karein. Long-press emergency exit phir bhi browser allow kar sakta hai.

## Important
Ye browser API feature hai, complete kiosk/OS lock nahi. Browser/platform support aur permission par depend karta hai. Windows ke OS-level restrictions ke liye managed Windows Assigned Access kiosk configuration chahiye.
