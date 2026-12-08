# ExamLock Lite — Single EXE Build (Hindi)

## EXE kya karega?

`ExamLock.exe` double-click karne par bundled Python/Flask app ko local PC par start karega, default browser mein `http://127.0.0.1:<port>` kholega aur console window open rakhega. Console mein Enter dabane ya Ctrl+C se local server band hoga. Browser mein admin setup/dashboard khulega.

## Build karne ke steps (Windows par)

1. Project ko Windows PC par extract/clone karein.
2. Python 3.10+ install hona chahiye aur Python Launcher (`py`) PATH mein available ho.
3. Project root mein `build_exe.bat` par double-click karein.
4. Script alag `.venv-build` environment banayegi, `requirements.txt` aur PyInstaller install karegi, phir one-file EXE banayegi.
5. Build complete hone par file yahan milegi:

```text
dist\ExamLock.exe
```

6. `dist\ExamLock.exe` ko double-click karein. Default browser automatically khulega. Console window ko open rakhein; stop karne ke liye console mein Enter dabayein.

## Data save kahan hota hai?

One-file PyInstaller build app assets ko temporary extraction folder mein run karta hai. Isliye application database/secret ko temporary folder mein save nahi karti. Frozen EXE ke liye persistent data yahan rakha gaya hai:

```text
%LOCALAPPDATA%\ExamLock\examlock.db
%LOCALAPPDATA%\ExamLock\secret_key
```

Agar `%LOCALAPPDATA%\ExamLock\.env` file banate hain to app use optional environment configuration ke roop mein read karegi.

## EXE ki important baatein

- PyInstaller build Windows par hi karein; Linux/macOS par bana EXE native Windows binary nahi hota.
- EXE local Flask server chalata hai. Ye automatically Railway par upload/deploy nahi karta.
- Local EXE ka SQLite data cloud Railway database se alag hota hai.
- Public exam ke liye Railway domain share karein. Students ko EXE dene ki zaroorat nahi.
- EXE default browser use karta hai; browser PC par installed hona chahiye.
- PyInstaller one-file EXE first launch par thoda late open ho sakta hai kyunki packaged files temporary directory mein extract hoti hain.
- Unsigned EXE par Windows SmartScreen/antivirus warning aa sakti hai. Code-signing certificate ho to production distribution se pehle sign karein.
- Single EXE ka matlab single downloadable app file; Windows par browser aur internet ki availability phir bhi chahiye.
