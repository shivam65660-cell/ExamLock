# ExamLock Lite — GitHub aur Railway Deployment (Hindi)

## A. GitHub par Git Bash se upload

1. `ExamLock_Deploy_Exe_Ready.zip` extract karein.
2. Extracted `ExamLock_Deploy_Exe_Ready` folder kholein.
3. Folder ke andar right-click karke **Git Bash Here** kholein.
4. Pehle check karein ki `.env`, `instance/examlock.db`, `instance/secret_key`, `.venv`, `dist` ya `build` Git mein add na hon:

```bash
git status --short
```

5. Local repository initialize aur first commit karein:

```bash
git init
git add .
git status
git commit -m "Initial ExamLock Lite project"
git branch -M main
```

6. GitHub.com par sign in karke **New repository** banayein. Repository name `ExamLock-Lite` rakh sakte hain. Project ko **Private** rakhna recommended hai. GitHub par banate waqt README, .gitignore ya license initialize na karein, kyunki ye files local project mein pehle se hain.
7. GitHub ke Quick Setup page se HTTPS repository URL copy karein. Example `https://github.com/YOUR-USERNAME/ExamLock-Lite.git`.
8. Git Bash mein apna URL lagakar commands chalayein:

```bash
git remote add origin https://github.com/YOUR-USERNAME/ExamLock-Lite.git
git remote -v
git push -u origin main
```

GitHub authentication browser/Git Credential Manager se ho sakta hai. GitHub account password ko Git prompt mein password ki tarah use na karein; prompt aaye to supported browser login ya Personal Access Token/Git Credential Manager use karein.

**Security check:** `.env`, SQLite database, `instance/secret_key`, student records, logs ya credentials GitHub par upload na karein. `.gitignore` in local files ko exclude karta hai. Push se pehle `git status` check karein.

### Future code update push karna

```bash
git add .
git commit -m "Update ExamLock"
git push
```

## B. Railway par deploy (recommended for current SQLite project)

1. Railway account mein sign in karein.
2. Dashboard → **New Project** → **Deploy from GitHub repo**.
3. GitHub connect karein aur `ExamLock-Lite` repository select karein.
4. Service ke deploy logs check karein. Root `Procfile` command `python serve.py` chalata hai. Public deployment ke liye `HOST=0.0.0.0` environment variable set karein; bina explicit setting ke server localhost (`127.0.0.1`) par bind hota hai.
5. Service ke settings/volumes mein ek persistent Volume attach karein aur mount path `/data` set karein.
6. Service ke Variables mein ye values add karein:

```text
HOST=0.0.0.0
COOKIE_SECURE=1
DATABASE_PATH=/data/examlock.db
SECRET_KEY=<generate-a-long-random-secret>
LOG_LEVEL=INFO
WAITRESS_THREADS=8
```

`SECRET_KEY` ko GitHub mein commit na karein. Apne computer par random key banane ke liye:

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Jo output aaye use Railway ke `SECRET_KEY` variable mein paste karein. `PORT` manually set na karein; Railway service ka provided port `serve.py` read karega.

7. Volume mount `/data` aur `DATABASE_PATH=/data/examlock.db` ek doosre se match hone chahiye. Isse SQLite file container ke temporary filesystem ke badle persistent volume mein rahegi.
8. Variables/volume save karne ke baad service redeploy karein.
9. Railway service ke Networking settings se **Generate Domain** karein.
10. Generated HTTPS domain open karein. First visit par admin setup page aayega; strong admin username/password banayein.
11. Admin dashboard se Google Forms ka responder URL (`/viewform`) use karke exam create karein, `/edit` URL nahi.
12. Student ko Railway ka public exam link share karein. Student ko APK/EXE install nahi karna hai.

## C. Railway par future updates

Local project mein change ke baad:

```bash
git add .
git commit -m "Fix or add feature"
git push
```

GitHub-linked Railway service configured ho to new commit se deployment trigger hota hai. Deployment logs check karein.

## D. Vercel note

Current ExamLock implementation SQLite database mein admin accounts, exams, sessions aur audit events likhti hai. Vercel Functions ka filesystem read-only hota hai, `/tmp` writable scratch space hai; SQLite file ko `/tmp` mein rakhna durable shared database nahi banata. Isliye current unchanged SQLite project ke liye Railway + persistent Volume use karein.

Vercel par deploy karna ho to SQLite layer ko managed external database (for example PostgreSQL) se replace karna hoga aur Vercel serverless deployment config banana hoga. Sirf repository import karke current SQLite build ko production exam records ke liye use na karein.

## E. Local run versus public deployment

- Local `run_windows.bat` / `ExamLock.exe`: PC par local server aur local database chalata hai (`127.0.0.1`).
- Railway: public HTTPS server aur persistent cloud database chalata hai. Remote students isi public domain se exam denge.
- Local EXE ka database Railway database ke saath automatically sync nahi hota. Public exams/admin dashboard ke liye Railway domain use karein.
